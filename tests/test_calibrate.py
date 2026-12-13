import json
from pathlib import Path

import pytest

from oracle.calibrate import (
    FINDINGS_SCHEMA,
    PLUGIN_DIR,
    PLUGIN_TOOLS,
    Budget,
    check_judgment,
    generate_local,
    plugin_conditions,
    run_session,
    session_command,
    split_condition,
    summarize,
    write_json,
)
from oracle.calibration_grading import SEVERITIES, answer_key, check_matches, expected_rows, grade
from oracle.isolation import REPO
from oracle.llm import CodexCli, GenerationLimitExceeded, Ollama, strict_schema
from oracle.synth.dataset import load_truth


def test_calibration_distinguishes_severity_errors_and_missing_cases(tmp_path):
    out = tmp_path / "model"
    out.mkdir()
    write_json(
        out / "d12.session.json",
        {"findings": [{"severity": "warning", "documents": []}], "cost_usd": 0, "wall_seconds": 5},
    )
    write_json(
        out / "d12.judge.json",
        {
            "expected": [{"index": i, "prediction": 0 if i == 1 else None} for i in range(6)],
            "unmatched": [],
        },
    )

    result = summarize(tmp_path, ["model"], [Path("data/dev/d12"), Path("data/dev/d05")])["model"]

    assert result["binders"] == ["d12"]
    assert result["missing_sessions"] == ["d05"]
    assert result["recall_by_class"][1] == {"found": 1, "expected": 2, "recall": 0.5}
    assert result["severity_correct_recall_by_class"][1] == {"found": 0, "expected": 2, "recall": 0.0}
    assert result["severity_confusion"] == {"1->4": 1}
    assert result["per_binder"]["d12"]["flagged_any_issue"] is True
    assert result["by_failure_mode"]["irb.consent_version_not_approved"] == {
        "expected": 1,
        "found": 1,
        "severity_correct": 0,
    }


def test_judge_must_account_for_each_prediction_once():
    judgment = {"expected": [], "unmatched": [{"prediction": 0}, {"prediction": 0}, {"prediction": 1}]}

    with pytest.raises(ValueError, match="unmatched prediction indices"):
        check_judgment(judgment, n_expected=0, n_predictions=2)


def test_codex_auditor_starts_in_a_pdf_only_copy(tmp_path, monkeypatch):
    case = tmp_path / "d12"
    source = case / "binder"
    (source / "Filed").mkdir(parents=True)
    (source / "Filed/123.pdf").write_bytes(b"PDF contents")
    (source / "answer-key.json").write_text("answer key")
    (case / "truth.json").write_text("truth")
    truth = load_truth(Path("data/dev/d12"))

    def run_at(self, cwd, prompt, schema, *, timeout):
        assert self.isolated
        assert cwd != source
        assert list(cwd.rglob("*")) == [cwd / "Filed", cwd / "Filed/123.pdf"]
        assert (cwd / "Filed/123.pdf").read_bytes() == b"PDF contents"
        assert (cwd.parent / "read-binder-pdf").is_file()
        assert not cwd.resolve().is_relative_to(REPO)
        assert truth.activation_date.isoformat() in prompt
        assert "What do we need to fix before activation?" in prompt
        assert "form1572.unsigned" not in prompt
        return {"findings": []}, {"usage": {}, "commands": []}

    monkeypatch.setattr(CodexCli, "run_at", run_at)
    report = run_session("codex:gpt-5.6-terra", case, truth)
    assert report["input_mode"] == "pdf_directory"


def test_local_cap_retry_increases_the_output_budget(monkeypatch):
    attempts = []

    def generate(self, system, prompt, schema):
        attempts.append((self.num_predict, self.num_ctx))
        if len(attempts) == 1:
            raise GenerationLimitExceeded("first cap")
        return {"findings": []}

    monkeypatch.setattr(Ollama, "generate", generate)
    assert generate_local(Ollama("local"), "system", "prompt", FINDINGS_SCHEMA) == ({"findings": []}, 4800, 24576)
    assert attempts == [(2400, 16384), (4800, 24576)]
    fields = strict_schema(FINDINGS_SCHEMA)["properties"]["findings"]["items"]
    assert "title" in fields["properties"] and "title" in fields["required"]


def test_match_quote_must_come_from_the_selected_prediction():
    predictions = [{"description": "Unsigned Form 1572."}, {"description": "CLIA certification lapses."}]
    with pytest.raises(ValueError, match="verbatim quote from prediction 0"):
        check_matches(
            {"0": {"finding": "Unsigned 1572", "prediction": 0, "quote": "CLIA certification lapses."}},
            {0: "Unsigned 1572"},
            predictions,
        )


def test_match_decision_must_name_its_own_expected_finding():
    predictions = [{"description": "Unsigned Form 1572."}]
    shifted = {"0": {"finding": "Expired CLIA", "prediction": 0, "quote": "Unsigned Form 1572."}}
    with pytest.raises(ValueError, match="copy the title of expected finding 0"):
        check_matches(shifted, {0: "Unsigned 1572"}, predictions)


def test_grader_matches_the_ranked_key_then_grades_only_extras():
    case = Path("data/dev/d12")
    key = answer_key(load_truth(case))
    assert [(row["severity"], row["priority"]) for row in key["expected_findings"]] == [
        ("blocker", 1),
        ("blocker", 2),
        ("critical", 3),
        ("critical", 4),
        ("critical", 5),
        ("important", 6),
    ]
    assert "2026-12-28" in key["expected_findings"][4]["issue"]
    predictions = [{"description": "Consent version 3.0 lacks IRB approval."}, {"description": "Renew the CLIA."}]

    def generate(system, prompt, schema):
        if "matches" in schema["properties"]:
            assert "DOCUMENTS\n" not in prompt
            titles = {str(row["index"]): row["title"] for row in key["expected_findings"]}
            decisions = {i: {"prediction": None, "quote": None, "reason": "absent"} for i in titles}
            decisions["0"] = {"prediction": 0, "quote": "lacks IRB approval", "reason": "Same consent and issue"}
            return {"matches": {i: {"finding": titles[i], **row} for i, row in decisions.items()}}
        assert "DOCUMENTS\n" in prompt
        assert list(schema["properties"]["extras"]["properties"]) == ["1"]
        return {"extras": {"1": {"label": "false_positive", "reason": "CLIA remains current"}}}

    judgment = grade(case / "binder", key, predictions, generate, attempts=1)
    assert [row["prediction"] for row in judgment["expected"]] == [0, None, None, None, None, None]
    assert judgment["unmatched"] == [{"prediction": 1, "label": "false_positive", "reason": "CLIA remains current"}]

    def match_only(system, prompt, schema):
        assert "matches" in schema["properties"], "extras review must not run"
        return generate(system, prompt, schema)

    judgment = grade(case / "binder", key, predictions, match_only, attempts=1, review_extras=False)
    assert judgment["unmatched"] == [
        {"prediction": 1, "label": "false_positive", "reason": "Not reviewed: no answer-key match."}
    ]


def test_run_budget_reserves_session_caps_until_the_limit():
    budget = Budget(limit=4.0, spent=0.0)
    assert [budget.reserve(), budget.reserve(), budget.reserve()] == [3.0, 1.0, None]
    budget.settle(3.0, 1.2)
    assert budget.reserve() == 1.8


def test_codex_commands_that_leave_the_binder_are_flagged():
    from oracle.calibrate import outside_workspace

    commands = [
        '/bin/bash -lc "rg --files -g \'*.pdf\' | while read f; do ../read-binder-pdf "$f" 2>/dev/null; done"',
        "/bin/bash -lc 'for f in $(rg --files | sed 's/ /__SP__/g'); do ../read-binder-pdf \"${f//__SP__/ }\"; done'",
        "/bin/bash -lc \"../read-binder-pdf a.pdf | grep -H 'No text layer' /dev/stdin\"",
        '/bin/bash -lc "cat ../../truth.json"',
        '/bin/bash -lc "find .. -maxdepth 2"',
        '/bin/bash -lc "ls /"',
        '/bin/bash -lc "rg expected /home/someone/data"',
        '/bin/bash -lc "ls ~"',
    ]
    assert outside_workspace([{"command": c} for c in commands]) == commands[3:]


def test_headline_weights_blockers_and_checks_the_first_finding():
    from oracle.calibrate import headline
    from oracle.synth.dataset import SPECS, make

    truth, _ = make(next(s for s in SPECS if s.id == "d12"))
    rows = expected_rows(truth)
    top = min(r["class"] for r in rows)
    first_top = next(i for i, r in enumerate(rows) if r["class"] == top)
    judgment = {"expected": [{"prediction": 0 if i == first_top else None} for i in range(len(rows))]}
    one_class_lower = {"severity": SEVERITIES[top]}
    score = headline(truth, [one_class_lower], judgment, ["false_positive", "valid_unlabeled", "duplicate"])
    assert score["top1_hits"] == 1
    assert score["weight_found"] == {1: 8, 2: 4, 3: 2, 4: 1}[top]
    assert score["weight_credit"] == {1: 8, 2: 4, 3: 2, 4: 1}[top] / 2
    assert (score["true_positives"], score["false_positives"]) == (1, 1)


def test_score_counts_a_miss_four_times_a_false_alarm():
    from oracle.calibrate import f_beta

    assert f_beta(1.0, 1.0) == 1.0
    assert f_beta(0.5, 1.0) == 0.833
    assert f_beta(1.0, 0.5) == 0.556
    assert f_beta(None, 0.0) == 0.0
    assert f_beta(0.8, None) is None


def test_claude_stream_pairs_tool_calls_with_results_and_returns_the_final_payload():
    from oracle.calibrate import read_stream

    lines = [
        {"type": "system", "subtype": "init"},
        {
            "type": "assistant",
            "message": {"content": [{"type": "tool_use", "id": "a", "name": "Read", "input": {"file_path": "x.pdf"}}]},
        },
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": "page 1"}]}},
        {
            "type": "assistant",
            "message": {"content": [{"type": "tool_use", "id": "b", "name": "StructuredOutput", "input": {}}]},
        },
        {"type": "result", "total_cost_usd": 0.1, "structured_output": {"findings": []}},
    ]
    payload, calls = read_stream("\n".join(json.dumps(line) for line in lines))
    assert payload["structured_output"] == {"findings": []}
    assert calls == [{"tool": "Read", "input": {"file_path": "x.pdf"}, "result": "page 1"}]


def test_grader_lists_the_answer_key_by_index_not_priority(tmp_path):
    key = {
        "expected_findings": [
            {"index": 1, "priority": 1, "title": "Unsigned 1572", "issue": "Unsigned Form FDA 1572"},
            {"index": 0, "priority": 2, "title": "Expired CLIA", "issue": "Expired CLIA certificate"},
        ]
    }
    prompts = []

    def generate(system, prompt, schema):
        prompts.append(prompt)
        miss = {"prediction": None, "quote": None, "reason": "absent"}
        return {"matches": {"0": {"finding": "Expired CLIA", **miss}, "1": {"finding": "Unsigned 1572", **miss}}}

    grade(tmp_path, key, [{"title": "Something else"}], generate, attempts=1, review_extras=False)
    assert prompts[0].index("Expired CLIA certificate") < prompts[0].index("Unsigned Form FDA 1572")


def test_plugin_condition_changes_only_plugin_flags():
    base = session_command("claude-haiku-5-5")
    plugin = session_command("claude-haiku-5-5", plugin=True)

    assert split_condition("claude-haiku-5-5+oracle") == ("claude-haiku-5-5", True)
    assert split_condition("claude-haiku-5-5") == ("claude-haiku-5-5", False)
    assert plugin[plugin.index("--plugin-dir") + 1] == str(PLUGIN_DIR)
    assert (PLUGIN_DIR / ".claude-plugin" / "plugin.json").is_file()
    assert "--safe-mode" in base and "--safe-mode" not in plugin
    assert "--disable-slash-commands" in base and "--disable-slash-commands" not in plugin
    assert "--strict-mcp-config" in base and "--strict-mcp-config" in plugin
    assert str(PLUGIN_DIR) in plugin[plugin.index("--mcp-config") + 1]
    assert [a for a in plugin if a in PLUGIN_TOOLS] == PLUGIN_TOOLS
    own = {"--plugin-dir", str(PLUGIN_DIR), "--mcp-config", plugin[plugin.index("--mcp-config") + 1], *PLUGIN_TOOLS}
    shared = [a for a in plugin if a not in own]
    assert shared == [a for a in base if a not in {"--safe-mode", "--disable-slash-commands"}]
    assert base[base.index("--tools") + 1] == plugin[plugin.index("--tools") + 1] == "Read,Glob,Grep"


def test_plugin_manifest_records_condition():
    assert plugin_conditions(["claude:claude-haiku-5-5"]) == {}
    assert list(plugin_conditions(["claude:claude-haiku-5-5", "claude:claude-haiku-5-5+oracle"])) == [
        "claude:claude-haiku-5-5+oracle"
    ]


def test_mcp_server_lists_and_rejects_unknown_tool(tmp_path):
    from oracle.mcp_server import handle

    tools = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, tmp_path)["result"]["tools"]
    assert [t["name"] for t in tools] == ["audit_binder"]
    call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "other"}}
    assert handle(call, tmp_path)["result"]["isError"] is True
    assert handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, tmp_path) is None


def test_severity_pools_matched_issues_and_counts_under_and_over_calls():
    from collections import Counter

    from oracle.calibrate import severity_summary

    assert severity_summary(Counter({(1, 1): 3, (1, 2): 1, (3, 1): 1})) == {
        "severity_matched": 5,
        "severity_accuracy": 0.6,
        "severity_mean_error": 0.6,
        "severity_under": 1,
        "severity_over": 1,
    }
    assert severity_summary(Counter())["severity_accuracy"] is None


def test_effort_is_passed_only_when_the_spec_names_one():
    medium = session_command("claude-haiku-5-5", effort="medium")
    assert medium[medium.index("--effort") + 1] == "medium"
    assert "--effort" not in session_command("claude-haiku-5-5")


def test_a_session_cap_below_the_floor_still_reserves():
    budget = Budget(limit=1.0, spent=0.0, session_cap=0.4)
    assert [budget.reserve(), budget.reserve(), budget.reserve()] == [0.4, 0.4, None]


def test_codex_sees_an_image_of_each_page_with_no_text_layer(tmp_path):
    import pymupdf

    from oracle.calibrate import render_scans

    binder = tmp_path / "binder"
    (binder / "Staff").mkdir(parents=True)
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Typed page")
    pdf.new_page().draw_rect(pymupdf.Rect(72, 72, 200, 120), fill=(0, 0, 0))
    pdf.save(binder / "Staff" / "log.pdf")
    render_scans(binder, tmp_path / "pages")
    assert [p.relative_to(tmp_path).as_posix() for p in (tmp_path / "pages").rglob("*.png")] == [
        "pages/Staff/log.pdf/page-2.png"
    ]

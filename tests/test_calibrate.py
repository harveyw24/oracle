from pathlib import Path

import pytest

from oracle.calibrate import FINDINGS_SCHEMA, check_judgment, generate_local, run_session, summarize, write_json
from oracle.calibration_grading import answer_key, check_matches, grade
from oracle.llm import CodexCli, GenerationLimitExceeded, Ollama, strict_schema
from oracle.synth.dataset import load_truth


def test_calibration_distinguishes_severity_errors_and_missing_cases(tmp_path):
    out = tmp_path / "model"
    out.mkdir()
    write_json(
        out / "dev-04.session.json",
        {"findings": [{"severity": "blocker", "documents": []}], "cost_usd": 0, "wall_seconds": 5},
    )
    write_json(
        out / "dev-04.judge.json",
        {
            "expected": [{"index": 0, "prediction": None}, {"index": 1, "prediction": 0}],
            "unmatched": [],
        },
    )

    result = summarize(tmp_path, ["model"], [Path("data/dev/dev-04"), Path("data/dev/dev-05")])["model"]

    assert result["binders"] == ["dev-04"]
    assert result["missing_sessions"] == ["dev-05"]
    assert result["recall_by_class"][2] == {"found": 1, "expected": 1, "recall": 1.0}
    assert result["severity_correct_recall_by_class"][2] == {"found": 0, "expected": 1, "recall": 0.0}
    assert result["severity_confusion"] == {"2->1": 1}
    assert result["per_binder"]["dev-04"]["flagged_any_issue"] is True
    assert result["by_failure_mode"]["lab.certificate_expired"] == {"expected": 1, "found": 1, "severity_correct": 0}


def test_judge_must_account_for_each_prediction_once():
    judgment = {"expected": [], "unmatched": [{"prediction": 0}, {"prediction": 0}, {"prediction": 1}]}

    with pytest.raises(ValueError, match="unmatched prediction indices"):
        check_judgment(judgment, n_expected=0, n_predictions=2)


def test_codex_auditor_starts_in_a_pdf_only_copy(tmp_path, monkeypatch):
    case = tmp_path / "dev-04"
    source = case / "binder"
    (source / "Filed").mkdir(parents=True)
    (source / "Filed/123.pdf").write_bytes(b"PDF contents")
    (source / "answer-key.json").write_text("answer key")
    (case / "truth.json").write_text("truth")
    truth = load_truth(Path("data/dev/dev-04"))

    def run_at(self, cwd, prompt, schema, *, timeout):
        assert self.isolated
        assert cwd != source
        assert list(cwd.rglob("*")) == [cwd / "Filed", cwd / "Filed/123.pdf"]
        assert (cwd / "Filed/123.pdf").read_bytes() == b"PDF contents"
        assert (cwd.parent / "read-binder-pdf").is_file()
        assert "2027-01-05" in prompt
        assert "site's records of study approvals" in prompt
        assert "form1572.unsigned" not in prompt
        return {"findings": []}, {"usage": {}}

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
        check_matches({"0": {"prediction": 0, "quote": "CLIA certification lapses."}}, {0}, predictions)


def test_grader_matches_the_ranked_key_then_grades_only_extras():
    case = Path("data/dev/dev-04")
    key = answer_key(load_truth(case))
    assert [(row["severity"], row["priority"]) for row in key["expected_findings"]] == [("blocker", 1), ("critical", 2)]
    assert "2026-12-26" in key["expected_findings"][1]["issue"]
    predictions = [{"description": "Form FDA 1572 lacks the signature."}, {"description": "License renewal needed."}]

    def generate(system, prompt, schema):
        if "matches" in schema["properties"]:
            assert "DOCUMENTS\n" not in prompt
            return {
                "matches": {
                    "0": {"prediction": 0, "quote": "lacks the signature", "reason": "Same form and issue"},
                    "1": {"prediction": None, "quote": None, "reason": "CLIA lapse absent"},
                }
            }
        assert "DOCUMENTS\n" in prompt
        assert list(schema["properties"]["extras"]["properties"]) == ["1"]
        return {"extras": {"1": {"label": "false_positive", "reason": "License remains current"}}}

    judgment = grade(case / "binder", key, predictions, generate, attempts=1)
    assert [row["prediction"] for row in judgment["expected"]] == [0, None]
    assert judgment["unmatched"] == [{"prediction": 1, "label": "false_positive", "reason": "License remains current"}]

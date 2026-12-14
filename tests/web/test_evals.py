import json
from pathlib import Path

from oracle.web.evals import benchmark

DATA = Path(__file__).parents[2] / "data"
HOLDOUT = [f"h0{i}" for i in range(1, 7)]


def graded_run(
    root: Path, name: str, model: str, binders: list[str], score: float, cost: float, split: str = "holdout"
) -> None:
    arm = root / name / model
    arm.mkdir(parents=True)
    (root / name / "manifest.json").write_text(json.dumps({"split": split, "models": [model]}))
    head = {"score": score, "recall": 0.6, "precision": 0.8, "top_blocker_first": 0.5, "false_positives": 6}
    head["weighted_recall"] = 0.7
    head |= {"severity_accuracy": 0.9, "severity_mean_error": 0.1, "severity_matched": 10}
    (root / name / "summary.json").write_text(json.dumps({"models": {model: {"headline": head, "binders": binders}}}))
    for binder in binders:
        (arm / f"{binder}.session.json").write_text(json.dumps({"cost_usd": cost, "wall_seconds": 100}))


def test_runs_of_one_arm_average_into_one_point_and_retired_binders_are_left_out(tmp_path):
    graded_run(tmp_path, "a", "claude:claude-haiku-5-5", HOLDOUT, 0.5, 0.2)
    graded_run(tmp_path, "b", "claude:claude-haiku-5-5", HOLDOUT, 0.7, 0.4)
    graded_run(tmp_path, "old", "claude:claude-haiku-5-5", ["hard-03"], 0.9, 1.0)
    bench = benchmark(tmp_path, DATA, "holdout")
    assert (bench["binders"], bench["expected"], bench["dataset"]["name"]) == (6, 39, "v1")
    [arm] = bench["arms"]
    assert (arm["label"], len(arm["runs"]), arm["complete"]) == ("Native Claude · Haiku 5.5", 2, True)
    assert arm["metrics"] == {
        "score": 0.6,
        "weighted_recall": 0.7,
        "recall": 0.6,
        "precision": 0.8,
        "f1": None,
        "top_blocker_first": 0.5,
        "severity_accuracy": 0.9,
        "severity_mean_error": 0.1,
        "false_positives": 6.0,
        "false_positives_per_binder": 1.0,
        "usd_per_binder": 0.3,
        "seconds_per_binder": 100.0,
        "tokens_per_binder": None,
        "cache_read_tokens_per_binder": None,
    }
    first = arm["runs"][0]
    assert (first["model"], [c["binder"] for c in first["cases"]]) == ("claude:claude-haiku-5-5", HOLDOUT)
    assert first["cases"][0] | {"binder": None} == {
        "binder": None,
        "found": None,
        "expected": None,
        "false_positives": None,
        "reported": None,
        "score": None,
        "usd": 0.2,
        "seconds": 100.0,
    }
    assert bench["baseline"]["metrics"]["score"] == 0.6 and arm["severity_matched"] == 20
    assert [v["name"] for v in bench["versions"]] == [
        "v1", "v2", "v3", "v3.1", "v3.2", "v4", "v5", "v6", "v6.1", "v6.2", "v6.3", "v6.4", "v6.5", "v6.6", "v7"
    ]  # fmt: skip
    assert [v["parent"] for v in bench["versions"]] == [
        None, "v1", "v2", "v3", "v3", "v3", "v4", "v5", "v6", "v6.1", "v6.1", "v6.2", "v6.4", "v6.5", "v6.6"
    ]  # fmt: skip


def test_a_summary_without_precision_derives_it_from_the_counts(tmp_path):
    graded_run(tmp_path, "a", "codex:gpt-5.6-terra", HOLDOUT, 0.5, 0.2)
    summary = tmp_path / "a" / "summary.json"
    data = json.loads(summary.read_text())
    data["models"]["codex:gpt-5.6-terra"]["headline"] = {"score": 0.5, "found": 6, "expected": 12, "false_positives": 2}
    summary.write_text(json.dumps(data))
    [arm] = benchmark(tmp_path, DATA, "holdout")["arms"]
    assert (arm["harness"], arm["metrics"]["recall"], arm["metrics"]["precision"]) == ("Native Codex", 0.5, 0.75)


def test_missing_run_artifacts_are_visible_after_they_are_saved(tmp_path):
    root = tmp_path / "runs"
    model = "claude:claude-haiku-5-5"
    assert benchmark(root, DATA, "dev")["arms"] == []

    graded_run(root, "dev-run", model, ["d03"], 0.5, 0.2, split="dev")
    session = root / "dev-run" / model / "d03.session.json"
    payload = session.read_text()
    session.unlink()
    assert benchmark(root, DATA, "dev")["arms"] == []

    session.write_text(payload)
    [arm] = benchmark(root, DATA, "dev")["arms"]
    assert (arm["metrics"]["score"], arm["runs"][0]["cases"][0]["binder"]) == (0.5, "d03")


def test_runs_recorded_before_the_rename_resolve_to_the_new_names():
    from oracle.agents import AGENTS
    from oracle.web.runs import arm_identity

    def version(spec, name, **extra):
        recorded = {"agents": {spec: {"name": name, "backend": "claude:claude-haiku-5-5", **extra}}}
        return arm_identity(spec, recorded)["version"]

    old = {"v4.1": "v5", "v4.2": "v6", "v5": "v6.1", "v5.1": "v6.2", "v5.4": "v6.5", "v5.6": "v7", "v4": "v4"}
    for before, after in old.items():
        assert version(f"agent-{before}:claude:claude-haiku-5-5", before) == after
        assert version(f"agent-{after}:claude:claude-haiku-5-5", after, names=2) == after
    assert arm_identity("agent-v5:claude:claude-haiku-5-5", {})["version"] == "v6.1"
    assert set(old.values()) <= set(AGENTS)


def test_an_old_run_of_v3_pass_counts_as_v3_2():
    from oracle.web.runs import arm_identity

    recorded = {
        "agents": {"agent-v3-pass:claude:claude-haiku-5-5": {"name": "v3-pass", "backend": "claude:claude-haiku-5-5"}}
    }
    assert arm_identity("agent-v3-pass:claude:claude-haiku-5-5", recorded)["version"] == "v3.2"
    assert arm_identity("agent-v3-pass:claude:claude-haiku-5-5", {})["version"] == "v3.2"


def test_a_version_shows_its_lineage_prompt_context_tools_and_workflows():
    from oracle.web.agent_view import version_detail

    v1, v32 = version_detail("v1"), version_detail("v3.2")
    assert (v1["lineage"], v1["world_model"], v1["workflows"], len(v1["tools"])) == (["v1"], None, [], 7)
    assert v32["lineage"] == ["v1", "v2", "v3", "v3.2"]
    assert [s["title"] for s in v32["workflows"]][0] == "Triage the checks"
    assert v32["world_model"].startswith("WORLD MODEL.") and v32["verifier_prompt"]
    assert (v1["extraction"], version_detail("v7")["extraction"]) == ("v1", "v5.4")
    assert version_detail("v9") is None


def test_each_changed_extraction_has_exactly_one_changes_line():
    from oracle.agents import AGENTS

    for version in AGENTS.values():
        parent = AGENTS.get(version.parent)
        lines = [c for c in version.changes if c.startswith("Extraction ")]
        changed = parent is not None and version.extraction != parent.extraction
        assert len(lines) == (1 if changed else 0), version.name
        assert all(line.startswith(f"Extraction {version.extraction}:") for line in lines), version.name


def test_run_status_tells_complete_running_and_stopped_runs_apart(tmp_path):
    import os

    from oracle.web.runs import STALE_SECONDS, run_status

    run = tmp_path / "calibration-x"
    run.mkdir()
    (run / "manifest.json").write_text("{}")
    assert run_status(run, [{"graded": 6, "requested": 6}]) == "complete"
    assert run_status(run, [{"graded": 2, "requested": 6}]) == "running"
    old = (run / "manifest.json").stat().st_mtime - STALE_SECONDS - 60
    os.utime(run / "manifest.json", (old, old))
    assert run_status(run, [{"graded": 2, "requested": 6}]) == "incomplete"
    live = tmp_path / "live-20261213-dev-01"
    live.mkdir()
    assert run_status(live, [{"graded": 0, "requested": 2}]) == "live"


def test_a_regrade_replaces_its_source_run_under_the_stronger_judge():
    from oracle.web.evals import regrades_resolved

    sonnet = {"key": "haiku", "sessions": "s1", "judge": "claude:claude-sonnet-5-5", "run": "base"}
    opus = {"key": "haiku", "sessions": "s1", "judge": "claude:claude-opus-5-5", "run": "base-opus"}
    rerun = {"key": "haiku", "sessions": "s2", "judge": "claude:claude-sonnet-5-5", "run": "again"}
    assert [p["run"] for p in regrades_resolved([sonnet, opus, rerun])] == ["base-opus", "again"]


def test_agent_cost_and_latency_count_a_full_extraction_when_the_session_hit_the_cache(tmp_path, monkeypatch):
    import oracle.calibrate as calibrate
    from oracle.web.evals import session_totals

    monkeypatch.setattr(calibrate, "EXTRACTION_COSTS", tmp_path / "costs")
    model = "agent-v3:claude:claude-haiku-5-5@medium"
    record = calibrate.extraction_record("dev", "d01", "claude:claude-haiku-5-5", "v1")
    record.parent.mkdir()
    record.write_text(json.dumps({"usd": 0.06, "seconds": 40.0}))
    arm = tmp_path / model
    arm.mkdir()
    cached = {"cost_usd": 0.01, "tool_cost_usd": 0.0, "wall_seconds": 30.0, "tool_seconds": 0.5}
    (arm / "d01.session.json").write_text(json.dumps(cached))
    usd, seconds = session_totals(arm, model, {}, ["d01"], "dev")
    assert (round(usd, 3), seconds) == (0.07, 69.5)


def test_a_saved_arm_from_the_removed_ollama_provider_still_gets_an_identity_and_label():
    from oracle.web.evals import arm_key
    from oracle.web.runs import arm_identity

    for model in ("ollama:qwen3.5:9b", "agent-v6:ollama:qwen3:8b"):
        identity = arm_identity(model, {})
        key, label, harness = arm_key(model, identity)
        assert key and label and harness
    assert arm_identity("ollama:qwen3.5:9b", {})["label"] == "qwen3.5:9b (ollama)"


def build_with_run(
    tmp_path: Path, model: str = "claude:claude-haiku-5-5", dataset: dict | None = None, **change
) -> dict:
    from hashlib import sha256

    from oracle.calibration_grading import answer_key
    from oracle.synth.dataset import load_truth

    data = tmp_path / "data"
    pdf = data / "dev" / "d11" / "binder" / "a.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"page")
    keys = data / "keys" / "dev" / "d11"
    keys.mkdir(parents=True)
    truth = json.loads((DATA / "keys" / "dev" / "d11" / "truth.json").read_text())
    (keys / "truth.json").write_text(json.dumps(truth))
    saved = json.loads(json.dumps(answer_key(load_truth(data / "dev" / "d11"))))
    recorded_truth = json.dumps(truth | {"added_since": None})
    runs = tmp_path / "runs"
    graded_run(runs, "old", model, ["d11"], 0.5, 0.2, split="dev")
    files = {"binder/a.pdf": sha256(b"page").hexdigest(), "truth.json": sha256(recorded_truth.encode()).hexdigest()}
    manifest = {"split": "dev", "models": [model], "binders": {"d11": files | change.get("files", {})}}
    manifest |= {"dataset": dataset} if dataset else {}
    (runs / "old" / "manifest.json").write_text(json.dumps(manifest))
    (runs / "old" / "answer-keys").mkdir()
    (runs / "old" / "answer-keys" / "d11.json").write_text(json.dumps(saved | change.get("key", {})))
    return benchmark(runs, data, "dev")


def test_a_run_graded_on_the_same_documents_and_findings_survives_a_rewritten_truth_file(tmp_path):
    bench = build_with_run(tmp_path)
    assert (len(bench["arms"]), bench["earlier_build_runs"]) == (1, 0)


def test_a_run_graded_on_other_expected_findings_or_documents_is_hidden(tmp_path):
    other_key = build_with_run(tmp_path / "k", key={"expected_findings": [{"index": 0}]})
    other_pdf = build_with_run(tmp_path / "p", files={"binder/a.pdf": "0" * 64})
    assert [(len(b["arms"]), b["earlier_build_runs"]) for b in (other_key, other_pdf)] == [(0, 1), (0, 1)]


def test_runs_on_an_earlier_build_are_a_separate_group_under_their_current_version_names(tmp_path):
    bench = build_with_run(
        tmp_path,
        model="agent-v5.4:claude:claude-haiku-5-5",
        dataset={"name": "v4", "fingerprint": "80d222d473a1"},
        files={"binder/a.pdf": "0" * 64},
    )
    assert bench["arms"] == [] and bench["earlier_build_runs"] == 1
    [group] = bench["earlier_builds"]
    assert (group["build"], group["label"]) == ("v4.1", "Earlier build of dataset v4 (v4.1)")
    assert group["charted"] is True and "same expected issues" in group["footnote"]
    assert bench["baseline"] is None and all(arm["key"] not in bench["arms"] for arm in group["arms"])
    assert [(arm["label"], len(arm["runs"])) for arm in group["arms"]] == [("v6.5 · Haiku 5.5", 1)]
    assert [(v["name"], v["runs"], v["metrics"]["score"]) for v in group["versions"]] == [("v6.5", 1, 0.5)]
    assert next(v for v in bench["versions"] if v["name"] == "v6.5")["runs"] == 0


def test_a_current_run_has_no_earlier_group(tmp_path):
    assert build_with_run(tmp_path)["earlier_builds"] == []


def test_tokens_come_from_claude_usage_or_codex_usage_and_are_none_when_unrecorded(tmp_path):
    from oracle.web.evals import mean_tokens, session_tokens

    claude = {
        "model_usage": {
            "m": {"inputTokens": 10, "cacheCreationInputTokens": 90, "outputTokens": 400, "cacheReadInputTokens": 5000}
        }
    }
    codex = {"usage": {"input_tokens": 1000, "cached_input_tokens": 800, "output_tokens": 50}}
    assert session_tokens(claude) == (500, 5000)
    assert session_tokens(codex) == (250, 800)
    assert session_tokens({"cost_usd": 1.0}) is None
    assert mean_tokens({"a": claude, "b": codex}, ["a", "b"]) == (375, 2900)
    assert mean_tokens({"a": claude, "b": {}}, ["a", "b"]) == (None, None)


def test_runs_list_marks_agent_arms_with_a_graph_trace_and_the_production_version(tmp_path):
    from oracle.web.runs import list_runs

    model = "agent-v5.6:claude:claude-haiku-5-5@medium"
    graded_run(tmp_path, "r", model, HOLDOUT[:2], 0.5, 0.2)
    (tmp_path / "r" / model / "h01.graph.json").write_text("{}")
    [run] = list_runs(tmp_path)
    [arm] = run["models"]
    assert (arm["agent_version"], arm["production"]) == ("v7", True)
    assert [(c["id"], c["has_graph"]) for c in arm["cases"]] == [("h01", True), ("h02", False)]


def test_older_builds_get_readable_labels_and_stay_out_of_the_charts(tmp_path):
    bench = build_with_run(
        tmp_path,
        model="agent-v5.4:claude:claude-haiku-5-5",
        dataset={"name": "v4", "fingerprint": "163187a4eb56"},
        files={"binder/a.pdf": "0" * 64},
    )
    [group] = bench["earlier_builds"]
    assert (group["build"], group["charted"], group["footnote"]) == ("v4 spot test", False, None)
    assert group["label"] == "Earlier build of dataset v4 (v4 spot test)"


def test_a_workflows_prompt_and_its_catalog_world_model_are_parsed():
    from oracle.web.agent_view import version_detail

    v7 = version_detail("v7")
    assert [s["title"] for s in v7["workflows"]][:2] == ["Triage the checks", "Correct an extraction"]
    assert v7["world_model"].startswith("WORLD MODEL")
    assert "instructions" not in [s["id"] for s in v7["prompt"]]
    assert "Workflows" not in [s["title"] for s in v7["prompt"]]

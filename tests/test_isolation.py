import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from oracle import calibrate, harness
from oracle.context import AuditContext
from oracle.graph.profiles import ProfileId
from oracle.isolation import REPO, auditor_workspace
from oracle.synth.dataset import load_truth

BINDER = REPO / "data" / "dev" / "d11"
TRUTH = load_truth(BINDER)


def assert_isolated(cwd: Path) -> None:
    files = [p for p in cwd.rglob("*") if p.is_file()]
    assert files and all(p.suffix == ".pdf" for p in files)
    assert sorted(p.relative_to(cwd) for p in files) == sorted(
        p.relative_to(BINDER / "binder") for p in (BINDER / "binder").rglob("*.pdf")
    )
    assert not cwd.resolve().is_relative_to(REPO)


def completed(payload: dict) -> SimpleNamespace:
    return SimpleNamespace(stdout=json.dumps({"type": "result", **payload}), stderr="", returncode=0)


def test_workspace_holds_only_pdfs_outside_the_repo(tmp_path):
    source = tmp_path / "case" / "binder"
    (source / "Tab").mkdir(parents=True)
    (source / "Tab" / "a.pdf").write_bytes(b"%PDF")
    (source / "truth.json").write_text("{}")
    with auditor_workspace(source) as cwd:
        assert [p.relative_to(cwd).as_posix() for p in cwd.rglob("*")] == ["Tab", "Tab/a.pdf"]
        assert not cwd.is_relative_to(REPO)
    assert not cwd.exists()


def test_workspace_refuses_a_temp_folder_inside_the_repo(monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(REPO / "data"))
    with pytest.raises(RuntimeError, match="inside the repository"):
        with auditor_workspace(BINDER / "binder"):
            pass


def test_native_claude_baseline_runs_in_an_isolated_copy(monkeypatch):
    seen = []

    def run(command, **kwargs):
        assert_isolated(kwargs["cwd"])
        seen.append(kwargs["cwd"])
        return completed({"structured_output": {"findings": []}, "total_cost_usd": 0.0})

    monkeypatch.setattr(subprocess, "run", run)
    session = calibrate.run_session("claude:claude-haiku-5-5", BINDER, TRUTH, max_usd=0.5)
    assert session["findings"] == [] and len(seen) == 1


def binder() -> harness.Binder:
    return harness.Binder(
        root=BINDER / "binder",
        context=AuditContext(as_of=TRUTH.as_of, activation_date=TRUTH.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=Path("unused"),
        documents=list(TRUTH.documents),
    )


def test_agent_harness_claude_session_runs_in_an_isolated_copy(monkeypatch):
    seen = []

    def run(command, prompt, *, cwd, env, timeout):
        assert_isolated(cwd)
        root = command[command.index("--mcp-config") + 1]
        assert_isolated(Path(json.loads(root)["mcpServers"]["oracle"]["args"][4]))
        seen.append(cwd)
        result = {"type": "result", "structured_output": {"issues": []}, "total_cost_usd": 0.0}
        return [(0.0, json.dumps(result))], "", 0.0

    monkeypatch.setattr(harness, "run_streaming", run)
    given = binder()
    session = harness.run_session(given, "claude:claude-haiku-5-5", calibrate.TASK)
    assert session["findings"] == [] and len(seen) == 1
    assert given.root == BINDER / "binder"


def test_agent_harness_pydantic_session_sees_an_isolated_copy(monkeypatch):
    def run_pydantic(b, model, prompt, **kwargs):
        assert_isolated(b.root)
        return {"error": None, "issues": [], "tool_calls": [], "session_cost_usd": 0.0, "state": {}}

    monkeypatch.setattr(harness, "run_pydantic", run_pydantic)
    assert harness.run_session(binder(), "anthropic:unused", calibrate.TASK)["findings"] == []

import json
from pathlib import Path

from fastapi.testclient import TestClient

from oracle.web import agent_view
from oracle.web.app import create_app

DATA = Path(__file__).parents[2] / "data"
ARM = "agent-v3:claude:claude-haiku-5-5"
SYSTEM = (
    "<role>\nYou review binders.\n</role>\n\n<skills>\n**Triage.** Call run_checks.\n</skills>\n\n"
    "WORLD MODEL. Terms used by the checks.\nEntities: Person."
)


def write_session(tmp_path: Path) -> None:
    run = tmp_path / "agent-run"
    arm = run / ARM
    (run / "answer-keys").mkdir(parents=True)
    arm.mkdir()
    (run / "manifest.json").write_text(json.dumps({"models": [ARM], "split": "dev", "binders": {"dev-02": {}}}))
    (run / "answer-keys" / "dev-02.json").write_text(json.dumps({"expected_findings": [{"title": "SECRET KEY"}]}))
    command = [
        "claude", "-p", "--system-prompt", SYSTEM, "--model", "claude-haiku-5-5",
        "--json-schema", json.dumps({"title": "CitedAnswer"}),
        "--allowedTools", "mcp__oracle__run_checks", "mcp__oracle__review_issues",
    ]  # fmt: skip
    session = {
        "binder": "dev-02",
        "prompt": "What do we fix?",
        "command": command,
        "findings": [{"title": "Expired license", "severity": "blocker", "documents": ["a.pdf"]}],
        "tool_calls": [
            {"tool": "run_checks", "input": {}, "result": json.dumps([{"type": "text", "text": "[]"}])},
            {"tool": "review_issues", "input": {"issues": []}, "result": json.dumps([{"type": "text", "text": "[]"}])},
        ],
        "model_usage": {"claude-haiku-5-5": {"inputTokens": 10, "outputTokens": 20, "costUSD": 0.01}},
        "session_cost_usd": 0.01,
        "wall_seconds": 3.5,
        "corrections": [],
        "dropped": [],
    }
    (arm / "dev-02.session.json").write_text(json.dumps(session))
    native = run / "claude:claude-haiku-5-5"
    native.mkdir()
    (native / "dev-02.session.json").write_text(json.dumps({"prompt": "x", "findings": []}))


def test_split_prompt_names_each_block_and_the_world_model():
    sections = agent_view.split_prompt(SYSTEM)
    assert [s["id"] for s in sections] == ["role", "skills", "world_model"]
    assert sections[2]["text"].startswith("WORLD MODEL.")
    assert agent_view.split_prompt("Plain instructions.")[0]["id"] == "instructions"


def test_agent_runs_list_only_saved_agent_sessions(tmp_path):
    write_session(tmp_path)
    with TestClient(create_app(DATA, tmp_path)) as client:
        runs = client.get("/api/agent/runs").json()
    assert [r["id"] for r in runs] == ["agent-run"]
    arm = runs[0]["arms"][0]
    assert (arm["name"], arm["version"]) == (ARM, "v3")
    assert arm["cases"] == [{"binder": "dev-02", "issues": 1, "cost_usd": 0.01, "wall_seconds": 3.5, "error": False}]


def test_trace_returns_model_inputs_steps_and_output_without_the_answer_key(tmp_path):
    write_session(tmp_path)
    with TestClient(create_app(DATA, tmp_path)) as client:
        response = client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-02/trace")
        assert client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-99/trace").status_code == 404
        assert (
            client.get("/api/agent/runs/agent-run/models/claude:claude-haiku-5-5/binders/dev-02/trace").status_code
            == 404
        )
        assert client.get("/api/agent/runs/..%2Fx/models/m/binders/dev-02/trace").status_code == 404
    trace = response.json()
    assert trace["user_message"] == "What do we fix?"
    assert [s["id"] for s in trace["system_prompt"]["sections"]] == ["role", "skills", "world_model"]
    assert [t["name"] for t in trace["tools"]] == ["run_checks", "review_issues"]
    assert trace["tools"][0]["parameters"]["type"] == "object"
    assert [s["tool"] for s in trace["steps"]] == ["run_checks", "review_issues"]
    assert trace["verification"]["review_steps"] == [1]
    assert trace["output"]["findings"][0]["title"] == "Expired license"
    assert trace["usage"]["models"][0]["input"] == 10
    assert "SECRET KEY" not in response.text


def test_architecture_lays_out_one_version_statically():
    with TestClient(create_app(DATA)) as client:
        view = client.get("/api/agent/architecture?version=v3").json()
        assert client.get("/api/agent/architecture?version=nope").status_code == 404
    assert view["selected"]["name"] == "v3"
    assert {"role", "skills", "world_model"} <= {s["id"] for s in view["system_prompt"]["sections"]}
    assert "review_issues" in [t["name"] for t in view["tools"]]
    assert [s["id"] for s in view["stages"]][:2] == ["extraction", "checks"]

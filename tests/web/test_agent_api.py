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
    native_command = ["claude", "-p", "--model", "claude-haiku-5-5", "--tools", "Read,Glob,Grep", "--json-schema", "{}"]
    (native / "dev-02.session.json").write_text(
        json.dumps(
            {
                "model": "claude:claude-haiku-5-5",
                "prompt": "Review this binder",
                "command": native_command,
                "findings": [{"title": "Missing CV", "severity": "critical", "documents": [], "description": "d"}],
                "tool_calls": [{"tool": "Glob", "input": {"pattern": "**/*"}, "result": "a.pdf"}],
                "model_usage": {"claude-haiku-5-5": {"inputTokens": 5, "outputTokens": 6, "costUSD": 0.02}},
                "cost_usd": 0.02,
                "wall_seconds": 9.0,
            }
        )
    )
    codex = run / "codex:gpt-5.6-terra"
    codex.mkdir()
    (codex / "dev-02.session.json").write_text(
        json.dumps(
            {
                "model": "codex:gpt-5.6-terra",
                "prompt": "Review this binder",
                "findings": [],
                "commands": [{"command": "rg --files", "exit_code": 0}],
                "usage": {"input_tokens": 100, "output_tokens": 7, "reasoning_output_tokens": 3},
                "wall_seconds": 12.0,
            }
        )
    )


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
    arms = {arm["name"]: arm for arm in runs[0]["arms"]}
    assert list(arms) == [ARM, "claude:claude-haiku-5-5", "codex:gpt-5.6-terra"]
    assert (arms[ARM]["version"], arms[ARM]["kind"]) == ("v3", "agent")
    assert arms[ARM]["cases"] == [
        {"binder": "dev-02", "turn": None, "issues": 1, "cost_usd": 0.01, "wall_seconds": 3.5, "error": False}
    ]
    assert [(arm["kind"], arm["version"]) for arm in runs[0]["arms"][1:]] == [("native", None), ("native", None)]
    assert arms["claude:claude-haiku-5-5"]["cases"][0]["cost_usd"] == 0.02


def test_native_arms_open_with_their_prompt_answer_and_missing_inputs_marked(tmp_path):
    write_session(tmp_path)
    with TestClient(create_app(DATA, tmp_path)) as client:
        claude = client.get("/api/agent/runs/agent-run/models/claude:claude-haiku-5-5/binders/dev-02/trace").json()
        codex = client.get("/api/agent/runs/agent-run/models/codex:gpt-5.6-terra/binders/dev-02/trace").json()
    assert claude["kind"] == codex["kind"] == "native"
    assert claude["user_message"] == "Review this binder"
    assert claude["system_prompt"] is None and claude["tools"] == []
    assert claude["builtin_tools"] == ["Read", "Glob", "Grep"]
    assert set(claude["absent"]) == {"system_prompt", "tools", "world_model", "verification"}
    assert claude["output"]["findings"][0]["title"] == "Missing CV"
    assert claude["usage"]["models"][0]["input"] == 5
    assert claude["usage"]["session_cost_usd"] == 0.02
    assert codex["builtin_tools"] == ["shell"]
    assert codex["steps"][0]["summary"] == "rg --files"
    assert codex["usage"]["models"][0]["input"] == 100 and codex["usage"]["models"][0]["thinking"] == 3


def test_trace_returns_model_inputs_steps_and_output_without_the_answer_key(tmp_path):
    write_session(tmp_path)
    with TestClient(create_app(DATA, tmp_path)) as client:
        response = client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-02/trace")
        assert client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-99/trace").status_code == 404
        assert client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/..%2Fdev-02/trace").status_code == 404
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


def test_version_metrics_show_f1_false_positives_blocker_first_cost_and_turns_without_recall(tmp_path):
    write_session(tmp_path)
    run = tmp_path / "agent-run"
    (run / ARM / "dev-02.session.json").write_text(
        json.dumps({**json.loads((run / ARM / "dev-02.session.json").read_text()), "cost_usd": 0.04, "num_turns": 12})
    )
    head = {"f1": 0.9, "found": 5, "expected": 5, "false_positives": 2, "top_blocker_first": 1.0, "auditor_usd": 0.04}
    (run / "summary.json").write_text(json.dumps({"models": {ARM: {"headline": head, "binders": ["dev-02"]}}}))
    with TestClient(create_app(DATA, tmp_path)) as client:
        versions = client.get("/api/agent/versions").json()
        arm = client.get("/api/agent/runs").json()[0]["arms"][0]
    assert versions["cohort"]["binders"] == ["dev-02"]
    assert versions["versions"]["v3"] == {
        "trials": 1,
        "f1": 0.9,
        "false_positives_per_binder": 2.0,
        "top_blocker_first": 1.0,
        "usd_per_binder": 0.04,
        "turns_per_binder": 12.0,
    }
    assert arm["metrics"]["f1"] == 0.9 and "recall" not in json.dumps(versions)


def test_trace_reads_the_sidecar_and_per_call_usage_and_saved_tool_definitions(tmp_path):
    write_session(tmp_path)
    arm = tmp_path / "agent-run" / ARM
    session = json.loads((arm / "dev-02.session.json").read_text())
    full = "y" * 5000
    session["tool_calls"][0] |= {"result": full[:2000], "in_sidecar": True, "result_chars": 5000, "latency_s": 0.4}
    session["model_calls"] = [
        {"index": 0, "model": "m", "input_tokens": 11, "output_tokens": 3, "latency_s": 1.5, "tools": ["run_checks"]},
        {
            "index": 1,
            "model": "m",
            "input_tokens": 40,
            "output_tokens": 9,
            "latency_s": 2.0,
            "tools": ["review_issues"],
        },
        {"index": 2, "model": "m", "input_tokens": 70, "output_tokens": 5, "latency_s": 1.0, "tools": []},
    ]
    session["tool_definitions"] = [{"name": "run_checks", "description": "Run.", "parameters": {"type": "object"}}]
    session["system_prompt"] = SYSTEM
    (arm / "dev-02.session.json").write_text(json.dumps(session))
    (arm / "dev-02.tool-results.json").write_text(json.dumps({"0": full}))
    with TestClient(create_app(DATA, tmp_path)) as client:
        trace = client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-02/trace").json()
    first = trace["steps"][0]
    assert first["result"]["text"] == full and not first["result"]["truncated"]
    assert first["latency_s"] == 0.4 and first["model_call"] == 0
    assert trace["steps"][1]["model_call"] == 1
    assert [c["input"] for c in trace["usage"]["calls"]] == [11, 40, 70]
    assert trace["tools_source"] == "saved" and [t["name"] for t in trace["tools"]] == ["run_checks"]


def test_old_sessions_without_logging_fields_still_open(tmp_path):
    write_session(tmp_path)
    with TestClient(create_app(DATA, tmp_path)) as client:
        trace = client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-02/trace").json()
    assert trace["usage"]["calls"] == [] and trace["tools_source"] == "rebuilt"
    assert trace["steps"][0]["result"]["truncated"] is False

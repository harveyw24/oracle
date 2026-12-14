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
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        runs = client.get("/api/agent/runs").json()
    assert [r["id"] for r in runs] == ["agent-run"]
    arms = {arm["name"]: arm for arm in runs[0]["arms"]}
    assert list(arms) == [ARM, "claude:claude-haiku-5-5", "codex:gpt-5.6-terra"]
    assert (arms[ARM]["version"], arms[ARM]["kind"]) == ("v3", "agent")
    assert arms[ARM]["cases"] == [
        {
            "binder": "dev-02",
            "binder_id": "dev-02",
            "turn": None,
            "issues": 1,
            "cost_usd": 0.01,
            "wall_seconds": 3.5,
            "error": False,
        }
    ]
    assert [(arm["kind"], arm["version"]) for arm in runs[0]["arms"][1:]] == [("native", None), ("native", None)]
    assert arms["claude:claude-haiku-5-5"]["cases"][0]["cost_usd"] == 0.02


def test_native_arms_open_with_their_prompt_answer_and_missing_inputs_marked(tmp_path):
    write_session(tmp_path)
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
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
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        response = client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-02/trace")
        assert client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-99/trace").status_code == 404
        assert client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/..%2Fdev-02/trace").status_code == 404
        assert client.get("/api/agent/runs/..%2Fx/models/m/binders/dev-02/trace").status_code == 404
    trace = response.json()
    assert trace["user_message"] == "What do we fix?"
    prompt = trace["system_prompt"]
    assert [s["id"] for s in prompt["prompt"]] == ["role"]
    assert prompt["world_model"].startswith("WORLD MODEL.")
    assert prompt["workflows"] == [{"title": "Triage", "text": "Call run_checks."}]
    assert [t["name"] for t in trace["tools"]] == ["run_checks", "review_issues"]
    assert trace["tools"][0]["parameters"]["type"] == "object"
    assert [s["tool"] for s in trace["steps"]] == ["run_checks", "review_issues"]
    assert trace["verification"]["review_steps"] == [1]
    assert trace["output"]["findings"][0]["title"] == "Expired license"
    assert trace["usage"]["models"][0]["input"] == 10
    assert "SECRET KEY" not in response.text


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
        {"index": 2, "model": "m", "input_tokens": 70, "output_tokens": 5, "tools": [], "structured": {"issues": []}},
    ]
    session["raw_output"] = {"issues": [], "note": "as returned"}
    session["tool_definitions"] = [{"name": "run_checks", "description": "Run.", "parameters": {"type": "object"}}]
    session["system_prompt"] = SYSTEM
    (arm / "dev-02.session.json").write_text(json.dumps(session))
    (arm / "dev-02.tool-results.json").write_text(json.dumps({"0": full}))
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        trace = client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-02/trace").json()
    first = trace["steps"][0]
    assert first["result"]["text"] == full and not first["result"]["truncated"]
    assert first["latency_s"] == 0.4 and first["model_call"] == 0
    assert trace["steps"][1]["model_call"] == 1
    assert [c["input"] for c in trace["usage"]["calls"]] == [11, 40, 70]
    assert trace["usage"]["calls"][2]["structured"] == {"issues": []}
    assert trace["output"]["raw"] == {"issues": [], "note": "as returned"}
    assert trace["tools_source"] == "saved" and [t["name"] for t in trace["tools"]] == ["run_checks"]


def test_old_sessions_without_logging_fields_still_open(tmp_path):
    write_session(tmp_path)
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        trace = client.get(f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-02/trace").json()
    assert trace["usage"]["calls"] == [] and trace["tools_source"] == "rebuilt"
    assert trace["steps"][0]["result"]["truncated"] is False


def test_a_follow_up_trace_carries_the_earlier_turns_of_the_conversation(tmp_path):
    write_session(tmp_path)
    arm = tmp_path / "agent-run" / ARM
    first = json.loads((arm / "dev-02.session.json").read_text())
    (arm / "dev-02.session.json").write_text(json.dumps({**first, "turn": 1, "reply": "Fix the license."}))
    (arm / "dev-02.t2.session.json").write_text(json.dumps({**first, "turn": 2, "prompt": "Why?", "findings": []}))
    (arm / "dev-02.t3.session.json").write_text(
        json.dumps({**first, "turn": 3, "prompt": "And then?", "reply": "Renew it."})
    )
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        paths = {t: f"/api/agent/runs/agent-run/models/{ARM}/binders/dev-02{t}/trace" for t in ("", ".t3")}
        opening = client.get(paths[""]).json()
        latest = client.get(paths[".t3"]).json()
    assert opening["history"] == []
    assert latest["user_message"] == "And then?"
    assert [(row["turn"], row["message"], row["reply"]) for row in latest["history"]] == [
        (1, "What do we fix?", "Fix the license."),
        (2, "Why?", None),
    ]

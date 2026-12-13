import json
import sys
from datetime import date
from pathlib import Path

from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from oracle import harness
from oracle.agents import AGENTS, V3
from oracle.context import AuditContext
from oracle.graph.profiles import ProfileId
from oracle.harness import Binder, answer_type, run_claude, run_session, tool_definitions
from oracle.session_log import RESULT_INLINE, externalize_results, parse_stream


def usage(inp, out, read=0, write=0):
    return {
        "input_tokens": inp,
        "output_tokens": out,
        "cache_read_input_tokens": read,
        "cache_creation_input_tokens": write,
    }


def assistant(identifier, blocks, tokens):
    return {
        "type": "assistant",
        "message": {"id": identifier, "model": "claude-haiku-5-5", "content": blocks, "usage": tokens},
    }


def tool_result(identifier, text):
    block = {"type": "tool_result", "tool_use_id": identifier, "content": [{"type": "text", "text": text}]}
    return {"type": "user", "message": {"content": [block]}}


BIG = "x" * 5000
EVENTS = [
    (1.0, {"type": "system", "subtype": "init", "tools": ["mcp__oracle__run_checks"], "session_id": "s1"}),
    (3.0, assistant("m1", [{"type": "text", "text": "ok"}], usage(10, 1))),
    (
        3.5,
        assistant(
            "m1", [{"type": "tool_use", "id": "t1", "name": "mcp__oracle__run_checks", "input": {}}], usage(10, 7)
        ),
    ),
    (4.0, tool_result("t1", BIG)),
    (
        6.0,
        assistant(
            "m2",
            [{"type": "tool_use", "id": "t2", "name": "StructuredOutput", "input": {"issues": []}}],
            usage(30, 4, 8, 2),
        ),
    ),
    (6.1, {"type": "result", "session_id": "s1", "structured_output": {"issues": []}, "total_cost_usd": 0.01}),
]


def test_stream_log_has_one_record_per_model_call_with_tokens_and_latency():
    payload, calls, model_calls, init = parse_stream(EVENTS, started=0.0)
    assert payload["session_id"] == init["session_id"] == "s1"
    assert [(c["index"], c["input_tokens"], c["output_tokens"], c["latency_s"]) for c in model_calls] == [
        (0, 10, 7, 3.5),
        (1, 30, 4, 2.0),
    ]
    assert model_calls[1]["cache_read_tokens"] == 8 and model_calls[1]["cache_write_tokens"] == 2
    assert model_calls[0]["tools"] == ["mcp__oracle__run_checks"] and model_calls[1]["tools"] == []
    assert model_calls[0]["structured"] is None and model_calls[1]["structured"] == {"issues": []}
    assert len(calls) == 1 and calls[0]["latency_s"] == 0.5
    assert len(json.loads(calls[0]["result"])[0]["text"]) == 5000


def test_large_results_go_to_the_sidecar_and_small_ones_stay_inline():
    calls = [{"tool": "a", "result": "short"}, {"tool": "b", "result": BIG}, {"tool": "c", "result": None}]
    sidecar = externalize_results(calls)
    assert sidecar == {"1": BIG}
    assert calls[0] == {"tool": "a", "result": "short", "result_chars": 5}
    assert len(calls[1]["result"]) == RESULT_INLINE and calls[1]["in_sidecar"] and calls[1]["result_chars"] == 5000
    assert "result_chars" not in calls[2]


def test_tool_definitions_are_the_schemas_the_model_is_offered():
    definitions = tool_definitions(V3)
    assert [d["name"] for d in definitions] == list(V3.tools)
    correct = next(d for d in definitions if d["name"] == "correct_fact")
    assert correct["parameters"]["required"] == ["path", "field", "value", "quote"]
    assert "Correct one extracted value" in correct["description"]


def binder(tmp_path) -> Binder:
    return Binder(
        root=tmp_path,
        context=AuditContext(as_of=date(2026, 11, 4), activation_date=date(2026, 11, 30)),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=Path("unused"),
        documents=[],
    )  # fmt: skip


def test_claude_command_resumes_a_follow_up_and_logs_the_stream(tmp_path, monkeypatch):
    seen = []

    def fake(command, prompt, *, cwd, env, timeout):
        seen.append((command, prompt))
        return [(t, json.dumps(e) + "\n") for t, e in EVENTS], "", 0.0

    monkeypatch.setattr(harness, "run_streaming", fake)
    first = run_claude(binder(tmp_path), "claude-haiku-5-5", "audit", max_usd=0.1, timeout=5, version=V3, persist=True)
    follow = run_claude(
        binder(tmp_path), "claude-haiku-5-5", "why?", max_usd=0.1, timeout=5, version=V3, resume="s1", follow_up=True
    )
    audit_command, follow_command = seen[0][0], seen[1][0]
    assert "--no-session-persistence" not in audit_command and "--resume" not in audit_command
    assert follow_command[follow_command.index("--resume") + 1] == "s1"
    assert "--no-session-persistence" not in follow_command
    assert "reply" in follow_command[follow_command.index("--json-schema") + 1]
    assert first["claude_session_id"] == "s1" and len(first["model_calls"]) == 2
    assert follow["tool_calls"][0]["tool"] == "run_checks"
    assert seen[1][1] == "why?"


def test_claude_progress_uses_observed_messages_and_only_registered_tools(tmp_path, monkeypatch):
    partial = {
        "type": "stream_event",
        "event": {"type": "message_start", "message": {"id": "m1"}},
    }
    thought = {"type": "thinking", "thinking": "Private draft reasoning"}
    bogus = {"type": "tool_use", "id": "bogus", "name": "mcp__other__secret", "input": {"key": "private"}}
    reply = "The [license](license.pdf#page=1) is current."
    received, result = EVENTS[-1]
    events = [
        EVENTS[0],
        (1.1, partial),
        (2.0, assistant("m1", [thought, bogus], usage(10, 2))),
        *EVENTS[1:-1],
        (received, {**result, "structured_output": {"issues": [], "reply": reply}}),
    ]
    observed = []

    def stream(command, prompt, *, cwd, env, timeout, on_event):
        assert "--include-partial-messages" in command
        schema = json.loads(command[command.index("--json-schema") + 1])
        assert set(schema["properties"]) == {"issues", "reply"}
        for received, event in events:
            on_event(event)
            if received == 1.1:
                assert observed[-1] == ("model", "Claude started a response")
        return [(t, json.dumps(e) + "\n") for t, e in events], "", 0.0

    monkeypatch.setattr(harness, "run_streaming", stream)
    outcome = run_claude(
        binder(tmp_path), "claude-haiku-5-5", "audit", max_usd=0.1, timeout=5, version=V3,
        activity=lambda kind, label: observed.append((kind, label)),
        audit_reply=True,
    )  # fmt: skip
    assert observed == [
        ("status", "Claude session initialized"),
        ("model", "Claude started a response"),
        ("tool", "Running binder checks"),
        ("model", "Claude started a response"),
    ]
    assert outcome["model_calls"][0]["thinking"] == "Private draft reasoning"
    assert outcome["reply"] == reply


def test_pydantic_reports_model_requests_and_executed_tools(tmp_path):
    observed = []
    reply = "Check the [license](license.pdf#page=1)."
    issue = {"title": "Expired license", "severity": "blocker", "documents": ["license.pdf"]}

    def respond(messages, info):
        assert observed[-1] == ("model", "Waiting for the model")
        if len(observed) == 1:
            return ModelResponse(parts=[ToolCallPart("list_documents", {})])
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"issues": [issue], "reply": reply})])

    trace = run_session(
        binder(tmp_path), FunctionModel(respond), "audit", audit_reply=True,
        activity=lambda kind, label: observed.append((kind, label)),
    )  # fmt: skip
    assert trace["error"] is None
    assert trace["reply"] == reply and trace["findings"] == [{**issue, "check": None}]
    assert observed == [
        ("model", "Waiting for the model"),
        ("tool", "Listing binder documents"),
        ("model", "Waiting for the model"),
    ]
    assert [call["tool"] for call in trace["tool_calls"]] == ["list_documents"]


def test_only_question_audits_require_a_direct_reply_alongside_findings():
    version = AGENTS["v4.2"]
    audit = answer_type(version).model_json_schema()
    asked = answer_type(version, audit_reply=True).model_json_schema()
    reply = asked["properties"].pop("reply")
    assert reply["type"] == "string"
    asked["required"].remove("reply")
    assert audit == asked and "rejected_checks" in audit["properties"]


def test_stream_observer_receives_partial_messages_before_the_process_finishes(tmp_path):
    script = """\
import sys
import time
from pathlib import Path

sys.stdin.read()
print('{"type": "stream_event"}', flush=True)
while not Path('observed').exists():
    time.sleep(0.01)
print('{"type": "result"}', flush=True)
"""
    observed = []

    def observe(event):
        observed.append(event["type"])
        (tmp_path / "observed").touch()

    lines, _, _ = harness.run_streaming(
        [sys.executable, "-c", script], "audit", cwd=tmp_path, env={}, timeout=5, on_event=observe
    )
    assert observed == ["stream_event", "result"]
    assert [json.loads(line)["type"] for _, line in lines] == ["result"]


def test_session_carries_the_full_inputs_and_sidecar_texts(tmp_path, monkeypatch):
    monkeypatch.setattr(
        harness,
        "run_streaming",
        lambda command, prompt, *, cwd, env, timeout: ([(t, json.dumps(e) + "\n") for t, e in EVENTS], "", 0.0),
    )
    session = run_session(binder(tmp_path), "claude:claude-haiku-5-5", "task", version=V3)
    assert session["system_prompt"] == V3.instructions()
    assert [t["name"] for t in session["tool_definitions"]] == list(V3.tools)
    assert session["answer_schema"]["title"] == "CitedAnswer"
    assert [c["index"] for c in session["model_calls"]] == [0, 1]
    assert (
        session["tool_results_full"]["0"] == session["tool_calls"][0]["result"]
        or len(session["tool_results_full"]["0"]) > RESULT_INLINE
    )
    assert session["tool_calls"][0]["in_sidecar"] is True


def test_a_claude_session_whose_tool_server_did_not_connect_is_an_error(tmp_path, monkeypatch):
    down = [(0.5, {"type": "system", "subtype": "init", "mcp_servers": [{"name": "oracle", "status": "failed"}]})]
    monkeypatch.setattr(
        harness,
        "run_streaming",
        lambda command, prompt, *, cwd, env, timeout: (
            [(t, json.dumps(e) + "\n") for t, e in [*down, *EVENTS[1:]]],
            "",
            0.0,
        ),
    )
    outcome = run_claude(binder(tmp_path), "claude-haiku-5-5", "audit", max_usd=0.1, timeout=5, version=V3)
    assert outcome["error"] == "MCP server not connected: oracle"


def test_parallel_tool_calls_do_not_reset_the_model_call_clock():
    events = [
        (2.0, assistant("m1", [{"type": "tool_use", "id": "a", "name": "t", "input": {}}], usage(5, 1))),
        (2.1, assistant("m1", [{"type": "tool_use", "id": "b", "name": "t", "input": {}}], usage(5, 1))),
        (2.5, tool_result("a", "x")),
        (3.0, tool_result("b", "y")),
        (5.0, assistant("m2", [{"type": "text", "text": "done"}], usage(9, 2))),
    ]
    _, calls, model_calls, _ = parse_stream(events, started=0.0)
    assert [c["latency_s"] for c in model_calls] == [2.1, 2.0]
    assert [c["latency_s"] for c in calls] == [0.5, 0.9]


def test_each_model_call_keeps_its_reasoning_and_text_for_the_trace():
    events = [
        (1.0, assistant("m1", [{"type": "thinking", "thinking": "Check the 1572 first."}], usage(5, 1))),
        (2.0, assistant("m1", [{"type": "text", "text": "Reading the 1572."}], usage(5, 9))),
        (3.0, assistant("m2", [{"type": "text", "text": "Done."}], usage(8, 2))),
    ]
    _, _, calls, _ = parse_stream(events, 0.0)
    assert [(c["thinking"], c["text"]) for c in calls] == [
        ("Check the 1572 first.", "Reading the 1572."),
        ("", "Done."),
    ]

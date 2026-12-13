import json
from datetime import date
from pathlib import Path

from oracle import harness
from oracle.agents import V3
from oracle.context import AuditContext
from oracle.graph.profiles import ProfileId
from oracle.harness import Binder, run_claude, run_session, tool_definitions
from oracle.session_log import RESULT_INLINE, externalize_results, parse_stream

RUN_CHECKS = "mcp__oracle__run_checks"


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
    (3.5, assistant("m1", [{"type": "tool_use", "id": "t1", "name": RUN_CHECKS, "input": {}}], usage(10, 7))),
    (4.0, tool_result("t1", BIG)),
    (
        6.0,
        assistant("m2", [{"type": "tool_use", "id": "t2", "name": "StructuredOutput", "input": {"issues": []}}],
                  usage(30, 4, 8, 2)),
    ),
    (6.1, {"type": "result", "session_id": "s1", "structured_output": {"issues": []}, "total_cost_usd": 0.01}),
]  # fmt: skip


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

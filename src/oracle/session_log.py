"""What a harness session logs beyond its answer: per-call token usage and latency, and full tool results.

Results over RESULT_INLINE characters stay cut in the session file, as older sessions always were, and the full text
goes to a sidecar `<binder>.tool-results.json` keyed by the tool call's position.
"""

import json
from collections.abc import Callable, Iterable
from typing import Literal

RESULT_INLINE = 2000
SIDECAR_SUFFIX = ".tool-results.json"

type ActivityKind = Literal["model", "tool", "status"]
type ActivityCallback = Callable[[ActivityKind, str], None]

TOOL_ACTIVITY = {
    "run_checks": "Running binder checks",
    "get_facts": "Checking extracted facts",
    "inspect_entity": "Inspecting binder records",
    "get_requirements": "Looking up requirements",
    "search_documents": "Searching binder documents",
    "list_documents": "Listing binder documents",
    "read_document": "Reading a binder document",
    "correct_fact": "Correcting an extracted fact",
    "review_issues": "Reviewing draft findings",
}


def claude_activity(activity: ActivityCallback, tools: Iterable[str]) -> Callable[[dict], None]:
    allowed = {f"mcp__oracle__{name}": TOOL_ACTIVITY.get(name, f"Calling {name}") for name in tools}
    model_messages: set[str] = set()
    tool_calls: set[str] = set()

    def model_started(message: dict) -> None:
        identifier = message.get("id")
        if identifier and identifier not in model_messages:
            model_messages.add(identifier)
            activity("model", "Claude started a response")

    def observe(message: dict) -> None:
        kind = message.get("type")
        if kind == "system" and message.get("subtype") == "init":
            activity("status", "Claude session initialized")
        elif kind == "stream_event":
            event = message.get("event") or {}
            if event.get("type") == "message_start":
                model_started(event.get("message") or {})
        elif kind == "assistant":
            body = message.get("message") or {}
            model_started(body)
            for block in body.get("content") or []:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                label, identifier = allowed.get(block.get("name")), block.get("id")
                if label is not None and identifier and identifier not in tool_calls:
                    tool_calls.add(identifier)
                    activity("tool", label)

    return observe


def usage_row(usage: dict) -> dict:
    return {
        "input_tokens": usage.get("input_tokens"),
        "output_tokens": usage.get("output_tokens"),
        "cache_read_tokens": usage.get("cache_read_input_tokens"),
        "cache_write_tokens": usage.get("cache_creation_input_tokens"),
    }


def result_text(content: object) -> str:
    return content if isinstance(content, str) else json.dumps(content)


def parse_stream(events: Iterable[tuple[float, dict]], started: float) -> tuple[dict, list[dict], list[dict], dict]:
    """The result message, tool calls with their full results, one record per model call, and the init message.

    Each event carries the time the harness received it. A model call's latency runs from the tool result (or the
    start of the process) that preceded its first event to its last event. A tool's latency runs from the event that
    requested it to its result. The stream reports a message's output tokens as a partial count taken when the
    message starts, so per-call output tokens undercount; the result message's modelUsage has the exact total.
    """
    payload, init, calls, model_calls, by_id, by_message = {}, {}, [], [], {}, {}
    boundary = started
    for received, message in events:
        kind = message.get("type")
        if kind == "result":
            payload = message
        elif kind == "system" and message.get("subtype") == "init":
            init = message
        if kind not in ("assistant", "user"):
            continue
        body = message["message"]
        if kind == "assistant":
            record = by_message.get(body["id"])
            if record is None:
                record = {
                    "index": len(model_calls),
                    "message_id": body["id"],
                    "model": body.get("model"),
                    "tools": [],
                    "text": "",
                    "thinking": "",
                    "structured": None,
                    "since": boundary,
                }
                by_message[body["id"]] = record
                model_calls.append(record)
            record.update(usage_row(body.get("usage") or {}), stop_reason=body.get("stop_reason"))
            record["latency_s"] = round(received - record["since"], 2)
        for block in body.get("content", []) if isinstance(body.get("content"), list) else []:
            if not isinstance(block, dict):
                continue
            if kind == "assistant" and block.get("type") == "text":
                record["text"] += block.get("text", "")
            elif kind == "assistant" and block.get("type") == "thinking":
                record["thinking"] += block.get("thinking", "")
            elif kind == "assistant" and block.get("type") == "tool_use" and block.get("name") == "StructuredOutput":
                record["structured"] = block.get("input")
            elif kind == "assistant" and block.get("type") == "tool_use":
                call = {"tool": block["name"], "input": block.get("input"), "result": None, "asked": received}
                by_id[block["id"]] = call
                calls.append(call)
                record["tools"].append(block["name"])
            elif kind == "user" and block.get("type") == "tool_result" and block.get("tool_use_id") in by_id:
                call = by_id[block["tool_use_id"]]
                call["result"] = result_text(block.get("content"))
                call["latency_s"] = round(received - call["asked"], 2)
        if kind == "user":
            boundary = received
    for call in calls:
        call.pop("asked")
    for record in model_calls:
        record.pop("since")
    return payload, calls, model_calls, init


def externalize_results(calls: list[dict]) -> dict[str, str]:
    """Cut large results to RESULT_INLINE in place and return the full texts by call position."""
    sidecar = {}
    for position, call in enumerate(calls):
        text = call.get("result")
        if isinstance(text, str):
            call["result_chars"] = len(text)
            if len(text) > RESULT_INLINE:
                sidecar[str(position)] = text
                call["result"] = text[:RESULT_INLINE]
                call["in_sidecar"] = True
    return sidecar


def pydantic_calls(messages: list, tools: Iterable[str]) -> list[dict]:
    """One record per model response in a PydanticAI run, in the same shape as the Claude stream's."""
    from pydantic_ai.messages import ModelResponse, TextPart, ThinkingPart, ToolCallPart

    tools = set(tools)
    records = []
    for message in messages:
        if not isinstance(message, ModelResponse):
            continue
        latency = message.duration.total_seconds() if getattr(message, "duration", None) is not None else None
        if latency is None and message.request_timestamp is not None and message.timestamp is not None:
            latency = (message.timestamp - message.request_timestamp).total_seconds()
        usage = message.usage
        records.append(
            {
                "index": len(records),
                "message_id": message.provider_response_id,
                "model": message.model_name,
                "tools": [
                    part.tool_name
                    for part in message.parts
                    if isinstance(part, ToolCallPart) and part.tool_name in tools
                ],
                "text": "".join(part.content for part in message.parts if isinstance(part, TextPart)),
                "thinking": "".join(part.content for part in message.parts if isinstance(part, ThinkingPart)),
                "structured": next(
                    (
                        part.args_as_dict()
                        for part in message.parts
                        if isinstance(part, ToolCallPart) and part.tool_name not in tools
                    ),
                    None,
                ),
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cache_read_tokens": usage.cache_read_tokens,
                "cache_write_tokens": usage.cache_write_tokens,
                "stop_reason": message.finish_reason,
                "latency_s": round(latency, 2) if latency is not None else None,
            }
        )
    return records


def stamp_stream(stdout_lines: Iterable[tuple[float, str]]) -> list[tuple[float, dict]]:
    return [(received, json.loads(line)) for received, line in stdout_lines if line.strip()]

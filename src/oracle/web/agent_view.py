import json
import re
from pathlib import Path

from oracle.agents import AGENTS, PRODUCTION, PROMPTS, parse_spec
from oracle.session_log import SIDECAR_SUFFIX
from oracle.web.evals import arm_key
from oracle.web.runs import arm_identity, child, current_binders, paths_with_suffix, read_object, trace_steps

SECTION = re.compile(r"<(\w+)>\n(.*?)\n</\1>", re.S)
WORLD_MODEL = re.compile(r"^WORLD MODEL\b", re.M)
SECTION_TITLES = {
    "situation": "Situation",
    "role": "Role",
    "tasks": "Tasks",
    "principles": "Principles",
    "workflows": "Workflows",
    "skills": "Workflows",
    "goal": "Goal",
    "answer": "Answer format",
    "task": "Task",
}


def split_prompt(text: str) -> list[dict]:
    """The system prompt as named sections: each XML block, then the world model, then anything else."""
    sections, cursor = [], 0
    for match in SECTION.finditer(text):
        name = match.group(1)
        sections.append({"id": name, "title": SECTION_TITLES.get(name, name.title()), "text": match.group(2)})
        cursor = match.end()
    rest = text[cursor:].strip()
    world = WORLD_MODEL.search(rest)
    if not sections and not world:
        return [{"id": "instructions", "title": "Instructions", "text": rest}]
    head = rest[: world.start()] if world else rest
    if head.strip():
        sections.append({"id": "instructions", "title": "Instructions", "text": head.strip()})
    if world:
        sections.append({"id": "world_model", "title": "World model", "text": rest[world.start() :].strip()})
    return sections


def tool_definitions() -> list[dict]:
    from pydantic_ai import Tool

    from oracle.harness import ALL_TOOLS

    definitions = []
    for name, function in ALL_TOOLS.items():
        tool = Tool(function).tool_def
        definitions.append({"name": name, "description": tool.description, "parameters": tool.parameters_json_schema})
    return definitions


def command_value(command: list, flag: str) -> str | None:
    if flag in command and command.index(flag) + 1 < len(command):
        return command[command.index(flag) + 1]
    return None


def is_agent_session(session: dict) -> bool:
    command = session.get("command")
    return "system_prompt" in session or (isinstance(command, list) and "--system-prompt" in command)


def session_kind(session: dict, identity: dict) -> str | None:
    if is_agent_session(session):
        return "agent"
    if identity["kind"] == "native" and session.get("prompt") and isinstance(session.get("findings"), list):
        return "native"
    return None


def list_agent_runs(root: Path, data_root: Path | None = None) -> list[dict]:
    if not root.is_dir():
        return []
    current = current_binders(data_root)
    listing = []
    folders = [path for path in root.iterdir() if path.is_dir() and not path.is_symlink()]
    for run in sorted(folders, key=lambda item: (item.stat().st_mtime, item.name), reverse=True):
        manifest = read_object(run, "manifest.json")
        arms = []
        for arm in sorted(path for path in run.iterdir() if path.is_dir() and not path.is_symlink()):
            identity = arm_identity(arm.name, manifest)
            if identity["kind"] == "plugin":
                continue
            cases = []
            for binder in sorted(paths_with_suffix(arm, ".session.json")):
                session = read_object(arm, f"{binder}.session.json")
                if session_kind(session, identity):
                    cases.append(
                        {
                            "binder": binder,
                            "binder_id": session.get("binder") or binder,
                            "turn": session.get("turn"),
                            "issues": len(session.get("findings") or []),
                            "cost_usd": session.get("session_cost_usd", session.get("cost_usd")),
                            "wall_seconds": session.get("wall_seconds"),
                            "error": bool(session.get("error")),
                        }
                    )
            if cases:
                arms.append(
                    {
                        "name": arm.name,
                        "kind": identity["kind"],
                        "label": arm_key(arm.name, identity)[1],
                        "version": identity["version"],
                        "backend": identity["backend"],
                        "cases": cases,
                    }
                )
        if arms:
            cohort = {case["binder_id"] for arm in arms for case in arm["cases"]}
            listing.append(
                {
                    "id": run.name,
                    "split": manifest.get("split"),
                    "live": run.name.startswith("live-"),
                    "legacy": current is not None and not cohort <= current,
                    "arms": arms,
                }
            )
    return listing


def token_usage(session: dict) -> list[dict]:
    usage = session.get("usage")
    if isinstance(usage, dict) and not session.get("model_usage"):
        return [
            {
                "model": session.get("model"),
                "input": usage.get("input_tokens"),
                "output": usage.get("output_tokens"),
                "cache_read": usage.get("cached_input_tokens"),
                "cache_write": usage.get("cache_write_input_tokens"),
                "thinking": usage.get("reasoning_output_tokens"),
                "cost_usd": None,
            }
        ]
    return [
        {
            "model": model,
            "input": row.get("inputTokens"),
            "output": row.get("outputTokens"),
            "cache_read": row.get("cacheReadInputTokens"),
            "cache_write": row.get("cacheCreationInputTokens"),
            "thinking": row.get("thinkingTokens"),
            "cost_usd": row.get("costUSD"),
        }
        for model, row in (session.get("model_usage") or {}).items()
    ]


NATIVE_ABSENT = {
    "claude": {
        "system_prompt": "No system prompt was passed. Claude Code's built-in default applies.",
        "tools": "No Oracle tools. The session had only the CLI's Read, Glob and Grep, limited to the binder.",
        "world_model": "No world model. The model sees the task text and the PDFs it reads.",
        "verification": "No verification step. The first structured answer is the final answer.",
    },
    "codex": {
        "system_prompt": "No system prompt was passed. The Codex CLI's own default applies.",
        "tools": "No Oracle tools. The session had Codex's read-only shell and a helper that prints a PDF's text.",
        "world_model": "No world model. The model sees the task text and the PDFs it reads.",
        "verification": "No verification step. The first answer is the final answer.",
    },
}


def native_trace(session: dict, identity: dict, command: list | None) -> dict:
    schema = command_value(command, "--json-schema") if command else None
    provider = session["model"].partition(":")[0] if session.get("model") else "claude"
    return {
        "builtin_tools": command_value(command, "--tools").split(",")
        if command and command_value(command, "--tools")
        else ["shell"],
        "absent": NATIVE_ABSENT.get(provider, NATIVE_ABSENT["claude"]),
        "answer_schema": json.loads(schema) if schema else None,
        "auditor_model": command_value(command, "--model") if command else identity["backend"].partition(":")[2],
    }


def model_call_rows(session: dict) -> list[dict]:
    return [
        {
            "index": call.get("index"),
            "model": call.get("model"),
            "input": call.get("input_tokens"),
            "output": call.get("output_tokens"),
            "cache_read": call.get("cache_read_tokens"),
            "cache_write": call.get("cache_write_tokens"),
            "latency_s": call.get("latency_s"),
            "stop_reason": call.get("stop_reason"),
            "tools": [name.removeprefix("mcp__oracle__") for name in call.get("tools") or []],
            "text": call.get("text") or "",
            "thinking": call.get("thinking") or "",
            "structured": call.get("structured"),
        }
        for call in session.get("model_calls") or []
        if isinstance(call, dict)
    ]


def attach_model_calls(steps: list[dict], calls: list[dict]) -> None:
    """Point each tool step at the model call that requested it, which carries the tokens and latency."""
    position = 0
    for call in calls:
        for _ in call["tools"]:
            if position < len(steps):
                steps[position]["model_call"] = call["index"]
            position += 1


def raw_output(session: dict) -> object:
    """What the model returned before code parsed it. Native sessions keep it in their captured turn."""
    if session.get("raw_output") is not None:
        return session["raw_output"]
    turns = session.get("trace") or []
    return turns[0].get("output", {}).get("result") if turns and isinstance(turns[0], dict) else None


def earlier_turns(folder: Path, session: dict) -> list[dict]:
    """What the conversation held before this turn: each earlier turn's message, tool calls and reply."""
    binder, turn = session.get("binder"), session.get("turn") or 1
    cases = [binder if number == 1 else f"{binder}.t{number}" for number in range(1, turn)]
    rows = []
    for number, case in enumerate(cases, start=1):
        earlier = read_object(folder, f"{case}.session.json")
        rows.append(
            {
                "turn": number,
                "case": case,
                "message": earlier.get("prompt"),
                "reply": earlier.get("reply"),
                "findings": len(earlier.get("findings") or []),
                "tools": [{"tool": step["tool"], "summary": step["summary"]} for step in trace_steps(earlier)],
            }
        )
    return rows


def trace(root: Path, run_id: str, model: str, binder_id: str) -> dict | None:
    run = child(root, run_id)
    folder = child(run, model) if run else None
    if folder is None:
        return None
    session = read_object(folder, f"{binder_id}.session.json")
    manifest = read_object(run, "manifest.json")
    identity = arm_identity(model, manifest)
    kind = session_kind(session, identity)
    if kind is None:
        return None
    steps = trace_steps(session, read_object(folder, f"{binder_id}{SIDECAR_SUFFIX}"))
    for index, step in enumerate(steps):
        step["index"] = index
    model_calls = model_call_rows(session)
    attach_model_calls(steps, model_calls)
    command = session.get("command")
    common = {
        "run": run_id,
        "model": model,
        "binder": session.get("binder") or binder_id,
        "case": binder_id,
        "gradable": (keys := child(run, "answer-keys")) is not None and keys.is_dir(),
        "kind": kind,
        "identity": identity,
        "extraction_model": session.get("extraction_model"),
        "user_message": session.get("prompt"),
        "steps": steps,
        "corrections": session.get("corrections") or [],
        "checks_at_end": session.get("checks_at_end") or [],
        "output": {"findings": session.get("findings"), "error": session.get("error"), "raw": raw_output(session)},
        "usage": {
            "wall_seconds": session.get("wall_seconds"),
            "num_turns": session.get("num_turns"),
            "session_cost_usd": session.get("session_cost_usd", session.get("cost_usd")),
            "extraction_cost_usd": (session.get("extraction") or {}).get("cost_usd"),
            "extraction_calls": (session.get("extraction") or {}).get("calls"),
            "tool_cost_usd": session.get("tool_cost_usd"),
            "models": token_usage(session),
            "calls": model_calls,
        },
    }
    if kind == "native":
        return {
            **common,
            **native_trace(session, identity, command),
            "version": {"name": None},
            "system_prompt": None,
            "tools": [],
            "verification": None,
        }
    recorded = manifest.get("agents", {}).get(model)
    parsed = parse_spec(model, recorded, stored=True)
    version = recorded or (parsed[0].manifest() if parsed else {})
    system_text = session.get("system_prompt") or command_value(command or [], "--system-prompt") or ""
    saved_tools = session.get("tool_definitions")
    if saved_tools is not None:
        tools = saved_tools
    else:
        allowed = [value.removeprefix("mcp__oracle__") for value in command[command.index("--allowedTools") + 1 :]]
        tools = [tool for tool in tool_definitions() if tool["name"] in allowed]
    schema = session.get("answer_schema") or command_value(command or [], "--json-schema")
    verifier_prompt = (PROMPTS / "verifier-v1.md").read_text().strip() if "pass" in version.get("verify", "") else None
    return {
        **common,
        "version": {key: version.get(key) for key in ("name", "parent", "changes", "tools", "verify", "cite")}
        | {"workflows": version.get("skills")},
        "auditor_model": command_value(command, "--model") if command else identity["backend"],
        "system_prompt": {"text": system_text, **prompt_parts(system_text)},
        "answer_schema": json.loads(schema) if isinstance(schema, str) else schema,
        "tools": tools,
        "tools_source": "rebuilt" if saved_tools is None else "saved",
        "reply": session.get("reply"),
        "turn": session.get("turn"),
        "history": earlier_turns(folder, session) if (session.get("turn") or 1) > 1 else [],
        "verification": {
            "mode": version.get("verify", "none"),
            "review_steps": [step["index"] for step in steps if step["tool"] == "review_issues"],
            "dropped": session.get("dropped") or [],
            "pass": session.get("verification"),
            "draft_findings": session.get("draft_findings"),
            "verifier_prompt": verifier_prompt,
        },
    }


WORKFLOW = re.compile(r"^\*\*(.+?)\.\*\* ", re.M)


def workflow_list(text: str) -> list[dict]:
    parts = WORKFLOW.split(text)
    return [{"title": title, "text": body.strip()} for title, body in zip(parts[1::2], parts[2::2], strict=True)]


def prompt_parts(text: str) -> dict:
    """The core prompt sections apart from the context inserted into it: the world model and the workflows.
    Prompts before auditor-v6.1 call the workflows section skills."""
    sections = split_prompt(text)
    pick = lambda key: next((s["text"] for s in sections if s["id"] == key), None)
    workflows = pick("workflows") or pick("skills")
    return {
        "prompt": [s for s in sections if s["id"] not in ("world_model", "workflows", "skills")],
        "world_model": pick("world_model"),
        "workflows": workflow_list(workflows) if workflows else [],
    }


def version_detail(name: str) -> dict | None:
    """Everything an agent version is: its prompt, world model, workflows, tools and the model per step."""
    from oracle.harness import tool_definitions as offered

    version = AGENTS.get(name)
    if version is None:
        return None
    lineage = [version.name]
    while AGENTS[lineage[0]].parent:
        lineage.insert(0, AGENTS[lineage[0]].parent)
    return {
        "name": version.name,
        "title": version.title,
        "lineage": lineage,
        "production": version.name == PRODUCTION,
        "changes": list(version.changes),
        "extraction": version.extraction,
        "models": dict(version.models),
        "verify": version.verify,
        "cite": version.cite,
        "prompt_file": version.prompt,
        **prompt_parts(version.instructions()),
        "tools": offered(version),
        "verifier_prompt": (PROMPTS / "verifier-v1.md").read_text().strip() if "pass" in version.verify else None,
    }

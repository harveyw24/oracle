import json
import re
from pathlib import Path

from oracle.agents import AGENTS, PROMPTS, parse_spec
from oracle.session_log import SIDECAR_SUFFIX
from oracle.web.runs import arm_identity, child, paths_with_suffix, read_object, trace_steps, trends

SECTION = re.compile(r"<(\w+)>\n(.*?)\n</\1>", re.S)
WORLD_MODEL = "WORLD MODEL."
SECTION_TITLES = {
    "situation": "Situation",
    "role": "Role",
    "tasks": "Tasks",
    "principles": "Principles",
    "skills": "Skills",
    "answer": "Answer format",
    "task": "Task",
}
STAGES = [
    {
        "id": "extraction",
        "title": "Read the documents",
        "actor": "LLM, fixed schema",
        "text": (
            "Each PDF is classified and extracted into typed facts. This is the only step that reads "
            "documents for the checks."
        ),
    },
    {
        "id": "checks",
        "title": "Run the checks",
        "actor": "Code",
        "text": (
            "Applicability, dates, versions, identity, severity and ranking are decided by rules over "
            "the extracted facts."
        ),
    },
    {
        "id": "loop",
        "title": "Audit loop",
        "actor": "Agent model with tools",
        "text": (
            "The agent triages the findings, checks them against the pages, corrects misread facts and looks for gaps."
        ),
    },
    {
        "id": "verification",
        "title": "Verify the draft",
        "actor": "Tool, optional second model",
        "text": (
            "review_issues tests the draft against the checks and the pages. A later version adds a "
            "separate verifier call."
        ),
    },
    {
        "id": "present",
        "title": "Present the answer",
        "actor": "Code",
        "text": (
            "Code fixes severities from the check catalogue, attaches page evidence and drops "
            "model-only issues without a found quote."
        ),
    },
]
NATIVE_BASELINES = ("claude:claude-haiku-5-5", "codex:gpt-5.6-terra")
ROLE_NOTES = {
    "extraction": "Reads each document into typed facts. Per document, schema-bound.",
    "auditor": "Runs the loop: triage, correction, review and the final list.",
    "verifier": "A separate context that keeps or drops model-only issues against their cited pages.",
}


def split_prompt(text: str) -> list[dict]:
    """The system prompt as named sections: each XML block, then the world model, then anything else."""
    sections, cursor = [], 0
    for match in SECTION.finditer(text):
        name = match.group(1)
        sections.append({"id": name, "title": SECTION_TITLES.get(name, name.title()), "text": match.group(2)})
        cursor = match.end()
    rest = text[cursor:].strip()
    if not sections and WORLD_MODEL not in rest:
        return [{"id": "instructions", "title": "Instructions", "text": rest}]
    head, marker, world = rest.partition(WORLD_MODEL)
    if head.strip():
        sections.append({"id": "instructions", "title": "Instructions", "text": head.strip()})
    if marker:
        sections.append({"id": "world_model", "title": "World model", "text": f"{marker}{world}".strip()})
    return sections


def tool_definitions() -> list[dict]:
    from pydantic_ai import Tool

    from oracle.harness import ALL_TOOLS

    definitions = []
    for name, function in ALL_TOOLS.items():
        tool = Tool(function).tool_def
        definitions.append({"name": name, "description": tool.description, "parameters": tool.parameters_json_schema})
    return definitions


def version_summary(name: str) -> dict:
    version = AGENTS[name].manifest()
    return {key: version[key] for key in ("name", "parent", "changes", "tools", "skills", "verify", "cite", "models")}


def architecture(version_name: str | None) -> dict | None:
    name = version_name or "v3"
    if name not in AGENTS:
        return None
    version = AGENTS[name]
    instructions = version.instructions()
    return {
        "versions": [version_summary(key) for key in AGENTS],
        "selected": version_summary(name),
        "system_prompt": {"text": instructions, "sections": split_prompt(instructions)},
        "tools": [tool for tool in tool_definitions() if tool["name"] in version.tools],
        "stages": STAGES,
        "model_roles": [
            {"role": role, "setting": setting, "note": ROLE_NOTES.get(role, "")} for role, setting in version.models
        ],
        "verifier_prompt": (PROMPTS / "verifier-v1.md").read_text().strip() if "pass" in version.verify else None,
    }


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


METRICS = ("f1", "false_positives_per_binder", "top_blocker_first", "usd_per_binder", "turns_per_binder")


def session_mean(arm: Path, binders: list[str], key: str, digits: int) -> float | None:
    values = [read_object(arm, f"{binder}.session.json").get(key) for binder in binders]
    values = [value for value in values if isinstance(value, int | float)]
    return round(sum(values) / len(values), digits) if values else None


def arm_metrics(run: Path, model: str) -> dict | None:
    """Headline numbers for one arm of a graded run. Recall is left out because every arm saturates it."""
    report = read_object(run, "summary.json").get("models", {}).get(model, {})
    head, binders = report.get("headline", {}), report.get("binders", [])
    arm = child(run, model)
    if not binders or head.get("f1") is None or arm is None:
        return None
    folder = sorted(binders)
    return {
        "binders": len(binders),
        "f1": head["f1"],
        "false_positives": head.get("false_positives"),
        "false_positives_per_binder": round(head.get("false_positives", 0) / len(binders), 2),
        "top_blocker_first": head.get("top_blocker_first"),
        "usd_per_binder": session_mean(arm, folder, "cost_usd", 3),
        "turns_per_binder": session_mean(arm, folder, "num_turns", 1),
    }


def version_metrics(root: Path) -> dict:
    """Mean metrics per agent version over one binder cohort: the one with the most versions, then the most binders."""
    cohorts: dict[tuple, list[dict]] = {}
    for point in trends(root)["points"]:
        if point["kind"] == "agent":
            cohorts.setdefault((point["split"], tuple(point["cohort"])), []).append(point)
    if not cohorts:
        return {"cohort": None, "versions": {}}
    (split, binders), points = max(
        cohorts.items(), key=lambda item: (len({p["version"] for p in item[1]}), len(item[0][1]))
    )
    rows: dict[str, list[dict]] = {}
    for point in points:
        metrics = arm_metrics(root / point["run"], point["model"])
        if metrics:
            rows.setdefault(point["version"], []).append(metrics)
    averaged = {}
    for version, trials in rows.items():
        averaged[version] = {"trials": len(trials)}
        for key in METRICS:
            values = [trial[key] for trial in trials if trial[key] is not None]
            averaged[version][key] = round(sum(values) / len(values), 4) if values else None
    return {"cohort": {"split": split, "binders": list(binders)}, "versions": averaged}


def list_agent_runs(root: Path) -> list[dict]:
    if not root.is_dir():
        return []
    listing = []
    folders = [path for path in root.iterdir() if path.is_dir() and not path.is_symlink()]
    for run in sorted(folders, key=lambda item: (item.stat().st_mtime, item.name), reverse=True):
        manifest = read_object(run, "manifest.json")
        arms = []
        for arm in sorted(path for path in run.iterdir() if path.is_dir() and not path.is_symlink()):
            identity = arm_identity(arm.name, manifest)
            if identity["kind"] == "plugin" or (identity["kind"] == "native" and arm.name not in NATIVE_BASELINES):
                continue
            cases = []
            for binder in sorted(paths_with_suffix(arm, ".session.json")):
                session = read_object(arm, f"{binder}.session.json")
                if session_kind(session, identity):
                    cases.append(
                        {
                            "binder": binder,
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
                        "label": identity["label"],
                        "version": identity["version"],
                        "backend": identity["backend"],
                        "metrics": arm_metrics(run, arm.name),
                        "cases": cases,
                    }
                )
        if arms:
            listing.append({"id": run.name, "split": manifest.get("split"), "arms": arms})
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
        "output": {"findings": session.get("findings"), "error": session.get("error")},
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
    parsed = parse_spec(model)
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
        "version": {
            key: version.get(key) for key in ("name", "parent", "changes", "tools", "skills", "verify", "cite")
        },
        "auditor_model": command_value(command, "--model") if command else identity["backend"],
        "system_prompt": {"text": system_text, "sections": split_prompt(system_text)},
        "answer_schema": json.loads(schema) if isinstance(schema, str) else schema,
        "tools": tools,
        "tools_source": "rebuilt" if saved_tools is None else "saved",
        "reply": session.get("reply"),
        "turn": session.get("turn"),
        "verification": {
            "mode": version.get("verify", "none"),
            "review_steps": [step["index"] for step in steps if step["tool"] == "review_issues"],
            "dropped": session.get("dropped") or [],
            "pass": session.get("verification"),
            "draft_findings": session.get("draft_findings"),
            "verifier_prompt": verifier_prompt,
        },
    }

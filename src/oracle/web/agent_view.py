import json
import re
from pathlib import Path

from oracle.agents import AGENTS, PROMPTS, parse_spec
from oracle.web.runs import arm_identity, child, paths_with_suffix, read_object, trace_steps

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
    return isinstance(command, list) and "--system-prompt" in command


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
            if identity["kind"] != "agent":
                continue
            cases = []
            for binder in sorted(paths_with_suffix(arm, ".session.json")):
                session = read_object(arm, f"{binder}.session.json")
                if is_agent_session(session):
                    cases.append(
                        {
                            "binder": binder,
                            "issues": len(session.get("findings") or []),
                            "cost_usd": session.get("session_cost_usd"),
                            "wall_seconds": session.get("wall_seconds"),
                            "error": bool(session.get("error")),
                        }
                    )
            if cases:
                arms.append(
                    {"name": arm.name, "version": identity["version"], "backend": identity["backend"], "cases": cases}
                )
        if arms:
            listing.append({"id": run.name, "split": manifest.get("split"), "arms": arms})
    return listing


def token_usage(session: dict) -> list[dict]:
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


def trace(root: Path, run_id: str, model: str, binder_id: str) -> dict | None:
    run = child(root, run_id)
    folder = child(run, model) if run else None
    if folder is None:
        return None
    session = read_object(folder, f"{binder_id}.session.json")
    if not is_agent_session(session):
        return None
    manifest = read_object(run, "manifest.json")
    identity = arm_identity(model, manifest)
    recorded = manifest.get("agents", {}).get(model)
    parsed = parse_spec(model)
    version = recorded or (parsed[0].manifest() if parsed else {})
    command = session["command"]
    system_text = command_value(command, "--system-prompt") or ""
    allowed = [value.removeprefix("mcp__oracle__") for value in command[command.index("--allowedTools") + 1 :]]
    schema = command_value(command, "--json-schema")
    steps = trace_steps(session)
    for index, step in enumerate(steps):
        step["index"] = index
    verifier_prompt = (PROMPTS / "verifier-v1.md").read_text().strip() if "pass" in version.get("verify", "") else None
    return {
        "run": run_id,
        "model": model,
        "binder": binder_id,
        "identity": identity,
        "version": {
            key: version.get(key) for key in ("name", "parent", "changes", "tools", "skills", "verify", "cite")
        },
        "auditor_model": command_value(command, "--model"),
        "extraction_model": session.get("extraction_model"),
        "user_message": session.get("prompt"),
        "system_prompt": {"text": system_text, "sections": split_prompt(system_text)},
        "answer_schema": json.loads(schema) if schema else None,
        "tools": [tool for tool in tool_definitions() if tool["name"] in allowed],
        "steps": steps,
        "corrections": session.get("corrections") or [],
        "verification": {
            "mode": version.get("verify", "none"),
            "review_steps": [step["index"] for step in steps if step["tool"] == "review_issues"],
            "dropped": session.get("dropped") or [],
            "pass": session.get("verification"),
            "draft_findings": session.get("draft_findings"),
            "verifier_prompt": verifier_prompt,
        },
        "checks_at_end": session.get("checks_at_end") or [],
        "output": {"findings": session.get("findings"), "error": session.get("error")},
        "usage": {
            "wall_seconds": session.get("wall_seconds"),
            "num_turns": session.get("num_turns"),
            "session_cost_usd": session.get("session_cost_usd"),
            "extraction_cost_usd": (session.get("extraction") or {}).get("cost_usd"),
            "extraction_calls": (session.get("extraction") or {}).get("calls"),
            "tool_cost_usd": session.get("tool_cost_usd"),
            "models": token_usage(session),
        },
    }

"""PreToolUse guard for the two worlds: the world-model role never sees the generator or answer keys, and the
generator role never edits the auditor's world model. The world-model role never sees holdout data or runs."""

import json
import re
import sys

GENERATOR_ONLY = re.compile(r"src/oracle/synth/|/keys/|truth\.json|answer-keys|\.judge\.json|oracle\.synth")
HOLDOUT = re.compile(r"holdout", re.IGNORECASE)
GENERATOR_WRITES = re.compile(r"src/oracle/synth/|(^|/)data/|docs/research/|docs/project/|tests/(test_synth|synth)")
WRITERS = {"Edit", "Write", "NotebookEdit"}


def touched(tool: str, args: dict) -> str:
    keys = ("file_path", "path", "pattern", "command", "notebook_path")
    return " ".join(str(args.get(key, "")) for key in keys)


def verdict(role: str, tool: str, args: dict) -> str | None:
    text = touched(tool, args)
    if role == "world-model" and GENERATOR_ONLY.search(text):
        return "The world-model role may not read or run the generator, its keys or judge files."
    if role == "world-model" and HOLDOUT.search(text):
        return "The world-model role tunes on dev only: holdout binders, runs and results are off limits."
    if role == "generator" and tool in WRITERS and not GENERATOR_WRITES.search(text):
        return "The generator role edits only src/oracle/synth, data, docs/research, docs/project and synth tests."
    return None


def main() -> None:
    role = sys.argv[1]
    event = json.load(sys.stdin)
    reason = verdict(role, event.get("tool_name", ""), event.get("tool_input", {}))
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    main()

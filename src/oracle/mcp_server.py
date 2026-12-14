"""Stdio MCP server exposing the deterministic binder audit to a Claude Code session.

It audits only the PDFs under the directory it was started in.
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

from oracle.agent import AuditReport, run_audit
from oracle.context import AuditContext
from oracle.graph.profiles import ProfileId
from oracle.graph.trace import build_trace
from oracle.llm import Metered, connect

PROTOCOL_VERSION = "2024-11-05"
DEFAULT_EXTRACTION_MODEL = "claude:claude-haiku-5-5"
HOSTED_WORKERS = 8
TOOL = {
    "name": "audit_binder",
    "description": (
        "Run the deterministic activation-readiness audit on the PDFs in the working directory. "
        "Returns ranked findings (P0 blocker, P1 critical, P2 important, P3 warning) with evidence files."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "as_of": {"type": "string", "description": "Audit date, YYYY-MM-DD"},
            "activation_date": {"type": "string", "description": "Planned site activation date, YYYY-MM-DD"},
            "profile": {
                "type": "string",
                "enum": [profile.value for profile in ProfileId],
                "description": "Study profile. Use auto unless the study is known to run without an IND.",
            },
        },
        "required": ["as_of", "activation_date"],
    },
}


def audit_binder(root: Path, arguments: dict) -> dict:
    context = AuditContext(
        as_of=date.fromisoformat(arguments["as_of"]), activation_date=date.fromisoformat(arguments["activation_date"])
    )
    profile = ProfileId(arguments.get("profile", ProfileId.AUTO))
    model = os.environ.get("ORACLE_EXTRACTION_MODEL", DEFAULT_EXTRACTION_MODEL)
    llm = Metered(connect(model))
    workers = 4 if model.startswith("ollama:") else HOSTED_WORKERS
    report = run_audit(root, context, llm, workers=workers, profile=profile)
    if trace_file := os.environ.get("ORACLE_TRACE_FILE"):
        write_trace(Path(trace_file), report, profile, llm)
    return {
        "status": report.status,
        "issue": report.graph and (report.graph.selection.issue or report.graph.issue),
        "extraction_errors": report.extraction_errors,
        "findings": [
            {
                "priority": item.priority,
                "check": item.check,
                "subject": item.subject,
                "message": item.message,
                "next_step": item.action,
                "evidence": item.evidence,
                "blocks_on": item.blocks_on,
                "provisional": item.provisional,
            }
            for item in report.recommendations
        ],
    }


def write_trace(path: Path, report: AuditReport, profile: ProfileId, llm: Metered) -> None:
    trace = {
        "extraction_model": llm.name,
        "extraction_calls": llm.calls,
        "extraction_cost_usd": round(llm.cost_usd, 4),
        "requested_profile": profile.value,
        "extraction_errors": report.extraction_errors,
        **build_trace(report.documents, report.context, profile, complete=not report.extraction_errors),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(trace, indent=1))
    temporary.replace(path)


def handle(request: dict, root: Path) -> dict | None:
    method, identifier = request.get("method"), request.get("id")
    if identifier is None:
        return None
    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "oracle", "version": "0.1.0"},
        }
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        try:
            if request["params"]["name"] != TOOL["name"]:
                raise ValueError("unknown tool")
            report = audit_binder(root, request["params"].get("arguments") or {})
            result = {"content": [{"type": "text", "text": json.dumps(report, default=str)}]}
        except Exception as error:
            result = {"isError": True, "content": [{"type": "text", "text": f"Audit failed: {error}"}]}
    else:
        return {"jsonrpc": "2.0", "id": identifier, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": identifier, "result": result}


def main() -> None:
    root = Path.cwd()
    for line in sys.stdin:
        if line.strip() and (response := handle(json.loads(line), root)):
            print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()

"""Our own audit agent: our instructions and tools over a binder, with the checks ranking what they find.

The tools are defined once. Ollama and Codex models run in a PydanticAI loop; Claude models run in the Claude CLI
with the same tools served over MCP, because Claude is reached through the CLI login, not an API key.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_ai import ModelRetry, RunContext

from oracle import review
from oracle.agents import AGENTS, V1, AgentVersion
from oracle.binder import person_key
from oracle.context import AuditContext
from oracle.definitions import REQUIREMENTS
from oracle.documents import Document
from oracle.extract import Cached, extract_binder, read_pdf
from oracle.findings import CHECKS, rank
from oracle.graph.catalog_requirements import SLOTS
from oracle.graph.profiles import ProfileId
from oracle.graph.projection import project
from oracle.graph.workflow import verify_binder
from oracle.isolation import auditor_workspace
from oracle.llm import Metered, connect

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

PAGE_CHARS = 8000
MAX_HITS = 40
MAX_ISSUES = 10
MAX_CORRECTIONS = 12
TIER_SEVERITY = {"P0": "blocker", "P1": "critical", "P2": "important", "P3": "warning"}

INSTRUCTIONS = V1.instructions()


class Issue(BaseModel):
    title: str = Field(description="One sentence naming the person, record or version affected")
    severity: Literal["blocker", "critical", "important", "warning"]
    documents: list[str] = Field(description="Binder files that show the issue")
    check: str | None = Field(None, description="Check id from run_checks, if the issue came from it")


class Answer(BaseModel):
    issues: list[Issue] = Field(max_length=MAX_ISSUES)


class Citation(BaseModel):
    path: str = Field(description="Binder file, relative to its root")
    page: int = Field(description="Page number, from 1")
    quote: str = Field(description="Verbatim text from that page, at most 25 words")


class CitedIssue(Issue):
    evidence: list[Citation] = Field(
        default_factory=list, description="Required when check is null: where the documents show the issue"
    )


class CitedAnswer(BaseModel):
    issues: list[CitedIssue] = Field(max_length=MAX_ISSUES)


class NoCalls:
    """Stands in for the extraction model so a run uses cached extractions only."""

    def __init__(self, name: str) -> None:
        self.name = name

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        raise RuntimeError(f"{self.name}: extraction not cached and live extraction is off")


@dataclass
class Binder:
    root: Path
    context: AuditContext
    profile: ProfileId
    extraction_model: str
    cache: Path
    live_extraction: bool = True
    documents: list[Document] | None = field(default=None, repr=False)
    meter: Metered | None = field(default=None, repr=False)
    corrections: list[dict] = field(default_factory=list)
    review_sources: bool = False

    def path(self, relative: str) -> Path:
        resolved = (self.root / relative).resolve()
        if not resolved.is_relative_to(self.root.resolve()) or resolved.suffix.lower() != ".pdf":
            raise ValueError("Give a PDF path relative to the binder")
        return resolved

    def extracted(self) -> list[Document]:
        if self.documents is None:
            llm = connect(self.extraction_model) if self.live_extraction else NoCalls(self.extraction_model)
            self.meter = Metered(llm)
            self.documents = extract_binder(Cached(self.meter, self.cache), self.root, workers=8).documents
        return self.documents

    def findings(self) -> list:
        return rank(verify_binder(self.extracted(), self.context, self.profile)[0])

    def state(self) -> dict:
        """What the session leaves behind: extraction spend, corrections and the findings they produce."""
        meter = {"calls": self.meter.calls, "cost_usd": round(self.meter.cost_usd, 4)} if self.meter else {}
        findings = [finding_row(i, f) for i, f in enumerate(self.findings(), 1)] if self.documents else []
        return {**meter, "corrections": self.corrections, "findings": findings}


def list_documents(ctx: RunContext[Binder]) -> list[str]:
    """List every PDF in the binder, relative to its root."""
    return sorted(p.relative_to(ctx.deps.root).as_posix() for p in ctx.deps.root.rglob("*.pdf"))


def read_document(ctx: RunContext[Binder], path: str, page: int = 1) -> str:
    """Read one PDF's text, 8000 characters per page. Pages count from 1."""
    text = read_pdf(ctx.deps.path(path))
    pages = max(1, -(-len(text) // PAGE_CHARS))
    return f"[{path} page {page} of {pages}]\n{text[(page - 1) * PAGE_CHARS : page * PAGE_CHARS]}"


def search_documents(ctx: RunContext[Binder], pattern: str) -> list[str]:
    """Search every PDF's text for a case-insensitive regular expression. Returns file: matching line."""
    expression = re.compile(pattern, re.IGNORECASE)
    hits = []
    for pdf in sorted(ctx.deps.root.rglob("*.pdf")):
        for line in read_pdf(pdf).splitlines():
            if expression.search(line):
                hits.append(f"{pdf.relative_to(ctx.deps.root).as_posix()}: {line.strip()[:200]}")
                if len(hits) == MAX_HITS:
                    return hits
    return hits


def finding_row(index: int, f) -> dict:
    return {
        "rank": index,
        "check": f.check,
        "severity": TIER_SEVERITY[f.tier.name],
        "subject": f.subject,
        "message": f.message,
        "blocks_on": f.blocks_on and f.blocks_on.isoformat(),
        "documents": f.evidence,
    }


def run_checks(ctx: RunContext[Binder]) -> list[dict]:
    """Extract every document and run the deterministic activation checks. Findings come ranked, most urgent first."""
    return [finding_row(index, f) for index, f in enumerate(ctx.deps.findings(), 1)]


def get_facts(ctx: RunContext[Binder], path: str) -> dict:
    """Return the facts extracted from one document, to compare against its text."""
    for document in ctx.deps.extracted():
        if document.path == path:
            return document.facts.model_dump(mode="json")
    raise ValueError(f"No extracted document at {path}")


def inspect_entity(ctx: RunContext[Binder], name: str) -> dict:
    """Everything the extracted binder records about one person, lab or equipment item, and its findings."""
    key = person_key(name)
    wanted = {f"person:{key}", f"lab:{key}", f"equipment:{name}"}
    records = [
        {"kind": r.kind, **{k: v if isinstance(v, str | int | bool) else str(v) for k, v in r.fields.items()}}
        for r in project(ctx.deps.extracted(), ctx.deps.context)
        if r.fields.get("subject") in wanted or (key and key in person_key(str(r.fields.get("name", "")) or "-"))
    ]
    findings = [f.message for f in ctx.deps.findings() if f.subject in wanted]
    return {"records": records, "findings": findings}


def get_requirements(ctx: RunContext[Binder], topic: str) -> list[dict]:
    """Requirements for a site role (e.g. sub_investigator, nurse) or a topic word (e.g. IRB, calibration)."""
    word = topic.lower().replace(" ", "_")
    roles = {slot.id for slot in SLOTS if word in slot.id or word in slot.label.lower().replace(" ", "_")}
    return [
        {
            "statement": entry.statement,
            "applies_to": entry.applies_to,
            "window": entry.window.text,
            "condition": entry.condition,
            "status": entry.status,
            "checks": list(entry.check_ids),
        }
        for entry in REQUIREMENTS
        if roles & set(entry.applies_to if isinstance(entry.applies_to, tuple) else (entry.applies_to,))
        or word in entry.statement.lower().replace(" ", "_")
        or word in entry.group.lower()
    ][:40]


def set_path(data: Any, path: list[str], value: Any) -> Any:
    """Return the old value at a dotted path (dict keys and list indices) and set the new one."""
    *parents, last = path
    for part in parents:
        data = data[int(part)] if isinstance(data, list) else data[part]
    key = int(last) if isinstance(data, list) else last
    if isinstance(data, dict) and key not in data:
        raise KeyError(f"no field {last!r}; fields here are {sorted(data)}")
    old = data[key]
    data[key] = value
    return old


def correct_fact(ctx: RunContext[Binder], path: str, field: str, value: Any, quote: str) -> dict:
    """Correct one extracted value that the document's own text shows is wrong, then rerun the checks.

    path is the binder file. field is a dotted path into its get_facts output, with list positions as numbers, for
    example required_equipment, signature.signed_date or entries.2.start_date. value is the corrected value in the
    same JSON shape get_facts shows (a list for a list field, YYYY-MM-DD for a date, null to clear). quote is a short
    verbatim passage from the document that shows the corrected value; the correction is refused if the quote is not
    on a page of that document. Returns the old and new value and the check findings added and removed.
    """
    binder = ctx.deps
    if len(binder.corrections) >= MAX_CORRECTIONS:
        raise ModelRetry(f"at most {MAX_CORRECTIONS} corrections per session")
    page = review.find_quote(binder.root, path, quote)
    if page is None:
        raise ModelRetry(f"the quote is not in {path}; copy the text exactly as it appears on the page")
    documents = binder.extracted()
    index = next((i for i, d in enumerate(documents) if d.path == path), None)
    if index is None:
        raise ModelRetry(f"No extracted document at {path}")
    facts = documents[index].facts
    data = facts.model_dump(mode="json")
    try:
        if isinstance(value, str) and value[:1] in "[{":
            value = json.loads(value)
        old = set_path(data, field.split("."), value)
        updated = type(facts).model_validate(data)
    except (KeyError, IndexError, ValueError, TypeError) as error:
        raise ModelRetry(f"cannot set {field}: {error}") from error
    before = {(f.check, f.subject): f.message for f in binder.findings()}
    documents[index] = Document(path=path, facts=updated)
    after = {(f.check, f.subject): f.message for f in binder.findings()}
    effect = {
        "findings_added": [
            {"check": c, "subject": s, "message": m} for (c, s), m in after.items() if (c, s) not in before
        ],
        "findings_removed": [{"check": c, "subject": s} for (c, s) in before if (c, s) not in after],
    }
    record = {"path": path, "field": field, "old": old, "new": value, "quote": quote, "page": page, **effect}
    binder.corrections.append(record)
    return record


def review_issues(ctx: RunContext[Binder], issues: list[CitedIssue]) -> list[dict]:
    """Check a draft answer before you submit it. For each issue, reports whether a current run_checks finding backs
    its check id, whether an issue without a check id overlaps a check finding (a likely repeat), and whether each
    citation quote is on the cited page. Returns notes and the reviewer questions to settle for model-only issues.
    """
    findings = [finding_row(i, f) for i, f in enumerate(ctx.deps.findings(), 1)]
    drafts = [issue if isinstance(issue, dict) else issue.model_dump() for issue in issues]
    return review.review(ctx.deps.root, drafts, findings, sources=ctx.deps.review_sources)


TOOLS = [run_checks, get_facts, inspect_entity, get_requirements, search_documents, list_documents, read_document]
ALL_TOOLS = {tool.__name__: tool for tool in [*TOOLS, correct_fact, review_issues]}


def tools_for(version: AgentVersion) -> list:
    return [ALL_TOOLS[name] for name in version.tools]


def answer_type(version: AgentVersion) -> type[BaseModel]:
    return CitedAnswer if version.cite else Answer


def settle(issues: list[Issue]) -> list[dict]:
    """A known check keeps its catalogued severity; an unknown check id is dropped."""
    return [
        issue.model_copy(
            update={"severity": TIER_SEVERITY[CHECKS[issue.check].tier.name]}
            if issue.check in CHECKS
            else {"check": None}
        ).model_dump()
        for issue in issues[:MAX_ISSUES]
    ]


def matching_finding(issue: dict, findings: list[dict]) -> dict | None:
    same = [f for f in findings if f["check"] == issue["check"]]
    named = [f for f in same if review.mentions(issue["title"], f)]
    return (named or same or [None])[0]


def present(root: Path, settled: list[dict], findings: list[dict]) -> tuple[list[dict], list[dict]]:
    """Attach page evidence and the requirement source to check issues; drop model-only issues with no quote found."""
    kept, dropped = [], []
    for issue in settled:
        if issue["check"]:
            finding = matching_finding(issue, findings)
            located = review.check_evidence(root, finding) if finding else []
            cited = review.verified_citations(root, issue.get("evidence", []))
            kept.append({**issue, "evidence": cited or located, "requirement": review.requirement_for(issue["check"])})
            continue
        cited = review.verified_citations(root, issue.get("evidence", []))
        if cited:
            kept.append({**issue, "evidence": cited, "requirement": None})
        else:
            dropped.append({**issue, "reason": "no citation quote found on the cited pages"})
    return kept, dropped


def prompt_for(context: AuditContext, task: str) -> str:
    return (
        f"Today's date: {context.as_of.isoformat()}\n"
        f"Planned site activation date: {context.activation_date.isoformat()}\n\n{task}"
    )


def pydantic_model(spec: str, effort: str | None):
    from pydantic_ai.settings import ModelSettings

    provider, _, name = spec.partition(":")
    settings = ModelSettings(thinking=effort) if effort else ModelSettings()
    if provider == "ollama":
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.ollama import OllamaProvider

        base = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        return OpenAIChatModel(name, provider=OllamaProvider(base_url=f"{base}/v1")), settings
    if provider == "codex":
        from pydantic_ai.models.openai_codex import OpenAICodexModel

        name, _, suffix = name.partition("@")
        effort = effort or suffix or None
        return OpenAICodexModel(name), ModelSettings(thinking=effort) if effort else ModelSettings()
    raise ValueError(f"the PydanticAI loop takes ollama: or codex: models, got {spec!r}")


def run_pydantic(
    binder: Binder, model, prompt: str, *, effort: str | None, request_limit: int, version: AgentVersion = V1
) -> dict:
    from pydantic_ai import Agent, capture_run_messages
    from pydantic_ai.messages import ModelMessagesTypeAdapter, ToolCallPart, ToolReturnPart
    from pydantic_ai.models import Model
    from pydantic_ai.settings import ModelSettings
    from pydantic_ai.toolsets import FunctionToolset
    from pydantic_ai.usage import UsageLimits

    llm, settings = (model, ModelSettings()) if isinstance(model, Model) else pydantic_model(model, effort)
    agent = Agent(
        llm,
        deps_type=Binder,
        output_type=answer_type(version),
        instructions=version.instructions(),
        toolsets=[FunctionToolset(tools_for(version))],
    )
    error, result = None, None
    with capture_run_messages() as captured:
        try:
            limits = UsageLimits(request_limit=request_limit)
            result = agent.run_sync(prompt, deps=binder, model_settings=settings, usage_limits=limits)
        except Exception as failure:
            error = f"{type(failure).__name__}: {failure}"
    messages = result.all_messages() if result else captured
    returns = {p.tool_call_id: p for m in messages for p in m.parts if isinstance(p, ToolReturnPart)}
    calls = [
        {"tool": p.tool_name, "input": p.args_as_dict(), "result": str(returns[p.tool_call_id].content)}
        for m in messages
        for p in m.parts
        if isinstance(p, ToolCallPart) and p.tool_call_id in returns and p.tool_name in version.tools
    ]
    usage = result.usage if result else None
    return {
        "error": error,
        "issues": result.output.issues if result else [],
        "tool_calls": calls,
        "num_turns": usage.requests if usage else None,
        "model_usage": usage and {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens},
        "session_cost_usd": 0.0,
        "state": binder.state(),
        "messages": ModelMessagesTypeAdapter.dump_python(messages, mode="json"),
    }


def binder_args(binder: Binder) -> list[str]:
    return [
        "--root", str(binder.root),
        "--as-of", binder.context.as_of.isoformat(),
        "--activation", binder.context.activation_date.isoformat(),
        "--profile", binder.profile.value,
        "--extraction-model", binder.extraction_model,
        "--cache", str(binder.cache.resolve()),
    ]  # fmt: skip


def run_claude(
    binder: Binder, model: str, prompt: str, *, max_usd: float, timeout: int, version: AgentVersion = V1
) -> dict:
    from oracle.calibrate import clean_env, read_stream

    with tempfile.TemporaryDirectory(prefix="oracle-agent-") as temporary:
        meter_file = Path(temporary) / "meter.json"
        server = {
            "command": sys.executable,
            "args": [
                "-m",
                "oracle.harness",
                "serve",
                *binder_args(binder),
                "--meter-file",
                str(meter_file),
                "--version",
                version.name,
            ],  # fmt: skip
        }
        command = [
            "claude", "-p",
            "--strict-mcp-config", "--mcp-config", json.dumps({"mcpServers": {"oracle": server}}),
            "--setting-sources", "", "--no-session-persistence", "--disable-slash-commands",
            "--system-prompt", version.instructions(),
            "--model", model,
            "--output-format", "stream-json", "--verbose",
            "--json-schema", json.dumps(answer_type(version).model_json_schema()),
            "--max-budget-usd", str(max_usd),
            "--tools", "",
            "--allowedTools", *(f"mcp__oracle__{name}" for name in version.tools),
        ]  # fmt: skip
        result = subprocess.run(
            command, input=prompt, capture_output=True, text=True, cwd=binder.root, env=clean_env(), timeout=timeout
        )
        state = json.loads(meter_file.read_text()) if meter_file.exists() else {}
    payload, calls = read_stream(result.stdout)
    structured = payload.get("structured_output") or {}
    issue_type = CitedIssue if version.cite else Issue
    return {
        "error": None if structured else (payload.get("result") or result.stderr[-500:]),
        "issues": [issue_type.model_validate(issue) for issue in structured.get("issues", [])],
        "tool_calls": [{**call, "tool": call["tool"].removeprefix("mcp__oracle__")} for call in calls],
        "num_turns": payload.get("num_turns"),
        "model_usage": payload.get("modelUsage"),
        "session_cost_usd": payload.get("total_cost_usd", 0.0),
        "state": state,
        "command": command,
    }


def run_session(
    binder: Binder, model, task: str, *, effort: str | None = None, request_limit: int = 40, max_usd: float = 1.0,
    timeout: int = 1800, world_model: bool = False, version: AgentVersion | None = None,
) -> dict:  # fmt: skip
    """One agent session over a binder, in the shape calibrate saves for every auditor. The session sees a fresh
    PDF-only copy of the binder outside the repository, never the folder it was given."""
    original = binder.root
    with auditor_workspace(original) as root:
        binder.root = root
        try:
            return _session(binder, model, task, effort, request_limit, max_usd, timeout, world_model, version)
        finally:
            binder.root = original


def _session(binder, model, task, effort, request_limit, max_usd, timeout, world_model, version) -> dict:
    version = version or AGENTS["v2" if world_model else "v1"]
    binder.review_sources = version.review_sources
    prompt = prompt_for(binder.context, task)
    started = time.monotonic()
    if isinstance(model, str) and model.startswith("claude:"):
        outcome = run_claude(
            binder, model.removeprefix("claude:"), prompt, max_usd=max_usd, timeout=timeout, version=version
        )
    else:
        outcome = run_pydantic(binder, model, prompt, effort=effort, request_limit=request_limit, version=version)
    state = outcome.pop("state")
    extraction = {key: state[key] for key in ("calls", "cost_usd") if key in state}
    extraction_cost = extraction.get("cost_usd", 0.0)
    findings = settle(outcome.pop("issues"))
    extra: dict = {}
    if version.cite:
        findings, extra["dropped"] = present(binder.root, findings, state.get("findings", []))
    verifier_cost = 0.0
    if "pass" in version.verify and isinstance(model, str):
        step = dict(version.models).get("verifier", "arm")
        verifier = Metered(connect(model if step == "arm" else step))
        draft = findings
        findings, extra["verification"] = review.verify_pass(verifier, binder.root, draft, state.get("findings", []))
        extra["draft_findings"] = draft
        verifier_cost = round(verifier.cost_usd, 4)
        extra["verification"]["cost_usd"] = verifier_cost
    return {
        "prompt": prompt,
        "condition": "oracle-agent+onto" if version.world_model else "oracle-agent",
        "agent_version": version.name,
        "extraction_model": binder.extraction_model,
        "wall_seconds": round(time.monotonic() - started, 1),
        "tool_cost_usd": extraction_cost,
        "cost_usd": round(outcome["session_cost_usd"] + extraction_cost + verifier_cost, 4),
        "findings": findings,
        "corrections": state.get("corrections", []),
        "checks_at_end": state.get("findings", []),
        "extraction": extraction,
        **extra,
        **outcome,
    }


def serve(binder: Binder, meter_file: Path, version: AgentVersion = V1) -> None:
    """Minimal MCP stdio server over the version's tools. After each call it writes the session state to meter_file."""
    from pydantic_ai.toolsets import FunctionToolset

    tools = FunctionToolset(tools_for(version)).tools
    ctx = SimpleNamespace(deps=binder)
    for line in sys.stdin:
        if not line.strip():
            continue
        request = json.loads(line)
        method, identifier = request.get("method"), request.get("id")
        if identifier is None:
            continue
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "oracle", "version": "0.2.0"},
            }
        elif method == "tools/list":
            result = {
                "tools": [
                    {"name": name, "description": tool.description, "inputSchema": tool.function_schema.json_schema}
                    for name, tool in tools.items()
                ]
            }
        elif method == "tools/call":
            params = request["params"]
            try:
                value = tools[params["name"]].function(ctx, **(params.get("arguments") or {}))
                text = value if isinstance(value, str) else json.dumps(value, default=str)
                result = {"content": [{"type": "text", "text": text}]}
            except Exception as failure:
                result = {
                    "isError": True,
                    "content": [{"type": "text", "text": f"{type(failure).__name__}: {failure}"}],
                }
            if binder.documents is not None:
                meter_file.write_text(json.dumps(binder.state(), default=str))
        else:
            reply = {
                "jsonrpc": "2.0",
                "id": identifier,
                "error": {"code": -32601, "message": f"unknown method {method}"},
            }
            print(json.dumps(reply), flush=True)
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": identifier, "result": result}), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    served = sub.add_parser("serve", help="serve the agent tools over MCP stdio for a Claude CLI session")
    for name in ("--root", "--as-of", "--activation", "--profile", "--extraction-model", "--cache", "--meter-file"):
        served.add_argument(name, required=True)
    served.add_argument("--version", default="v1", choices=sorted(AGENTS))
    args = parser.parse_args()
    binder = Binder(
        root=Path(args.root),
        context=AuditContext(as_of=date.fromisoformat(args.as_of), activation_date=date.fromisoformat(args.activation)),
        profile=ProfileId(args.profile),
        extraction_model=args.extraction_model,
        cache=Path(args.cache),
        review_sources=AGENTS[args.version].review_sources,
    )
    serve(binder, Path(args.meter_file), AGENTS[args.version])


if __name__ == "__main__":
    main()

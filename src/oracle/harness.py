"""Our own audit agent: our instructions and tools over a binder, with the checks ranking what they find.

The tools are defined once. Anthropic API and Codex models run in a PydanticAI loop; claude: models run in the Claude
CLI with the same tools served over MCP, reached through the CLI login rather than an API key.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal

from pydantic import BaseModel, Field, create_model
from pydantic_ai import ModelRetry, RunContext

from oracle import binder as audit_binder
from oracle import ocr, review, tools_v1
from oracle.agents import AGENTS, V1, AgentVersion
from oracle.context import AuditContext
from oracle.core_fields import GAP_NOTE, core_gaps
from oracle.documents import Document
from oracle.extract import VARIANTS, Cached, extract_binder
from oracle.findings import CHECKS, rank
from oracle.generic_record import GenericRecord
from oracle.graph.profiles import ProfileId
from oracle.graph.trace import build_trace
from oracle.graph.workflow import verify_binder
from oracle.isolation import REPO, auditor_workspace, outside
from oracle.llm import Metered, api_usd, connect, ollama_host, ollama_models
from oracle.notes import NOTES_NOTE, Note
from oracle.ontology import lookup
from oracle.session_log import (
    TOOL_ACTIVITY,
    ActivityCallback,
    claude_activity,
    externalize_results,
    parse_stream,
    pydantic_calls,
    stamp_stream,
)

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

READ_CHARS = 12_000
MAX_HITS = 40
MAX_ISSUES = 10
MAX_CORRECTIONS = 12
REQUEST_LIMIT = 40
MAX_USD = 1.0
TIMEOUT_SECONDS = 1800
AGENT_NUM_CTX = 32768
TIER_SEVERITY = {"P0": "blocker", "P1": "critical", "P2": "important", "P3": "warning"}
TIERS = list(TIER_SEVERITY)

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


class Rejection(BaseModel):
    check: str = Field(description="Check id of the run_checks finding")
    subject: str = Field(description="Subject of that finding, as run_checks shows it")
    reason: str
    citation: Citation = Field(description="The page text that shows the fact behind the finding is different")


REPLY_DESCRIPTION = "Concise answer to the coordinator's question, citing relevant check ids and binder PDF links"


class TieredIssue(BaseModel):
    title: str = Field(description="One sentence naming the person, record or version affected and the dates")
    tier: Literal["P0", "P1", "P2", "P3"] = Field(
        description="P0 to P3 by the world model's tier criteria; a check id keeps its catalog tier"
    )
    documents: list[str] = Field(description="Binder files that show the issue")
    check: str | None = Field(None, description="Check id from run_checks, if the issue came from it")
    evidence: list[Citation] = Field(
        default_factory=list, description="Required when check is null: where the documents show the issue"
    )


class Reply(BaseModel):
    reply: str = Field(description=REPLY_DESCRIPTION)


class NoCalls:
    """Stands in for the extraction model so a run uses cached extractions only."""

    def __init__(self, name: str) -> None:
        self.name = name

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict:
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
    extraction: str = "v1"
    extraction_seconds: float = 0.0
    cached: Cached | None = field(default=None, repr=False)
    max_corrections: int = MAX_CORRECTIONS
    records: dict[str, GenericRecord] = field(default_factory=dict, repr=False)
    notes: dict[str, list[Note]] = field(default_factory=dict, repr=False)

    def path(self, relative: str) -> Path:
        resolved = (self.root / relative).resolve()
        if not resolved.is_relative_to(self.root.resolve()) or resolved.suffix.lower() != ".pdf":
            raise ValueError("Give a PDF path relative to the binder")
        return resolved

    def extracted(self) -> list[Document]:
        if self.documents is None:
            llm = connect(self.extraction_model) if self.live_extraction else NoCalls(self.extraction_model)
            self.meter = Metered(llm)
            started = time.monotonic()
            cache = self.cache / VARIANTS[self.extraction].cache_namespace
            self.cached = Cached(self.meter, cache)
            extraction = extract_binder(self.cached, self.root, workers=8, variant=self.extraction)
            self.documents, self.records = extraction.documents, extraction.records
            self.notes = extraction.notes
            self.extraction_seconds = round(time.monotonic() - started, 1)
            for record in self.corrections:
                edit_document(self.documents, record["path"], record["field"], record["new"])
        return self.documents

    def gaps(self, document: Document) -> dict:
        """Core fields read as null and the extractor's own notes on the page, for what the variant produces."""
        fields = core_gaps(document) if VARIANTS[self.extraction].core else []
        notes = self.notes.get(document.path, [])
        return {
            **({"core_fields_null": {"fields": fields, "note": GAP_NOTE}} if fields else {}),
            **({"extractor_notes": {"notes": [n.model_dump() for n in notes], "note": NOTES_NOTE}} if notes else {}),
        }

    def findings(self) -> list:
        return rank(verify_binder(self.extracted(), self.context, self.profile)[0])

    def state(self) -> dict:
        """What the session leaves behind: extraction spend, corrections and the findings they produce."""
        meter = (
            {
                "calls": self.meter.calls,
                "cost_usd": round(self.meter.cost_usd, 4),
                "seconds": self.extraction_seconds,
                "full_usd": round(self.cached.full_usd, 4),
                "unpriced_hits": self.cached.unpriced_hits,
            }
            if self.meter
            else {}
        )
        findings = [finding_row(i, f) for i, f in enumerate(self.findings(), 1)] if self.documents else []
        return {**meter, "corrections": self.corrections, "findings": findings}


def graph_trace(binder: Binder, session: dict) -> dict | None:
    """The documents the session read and the rules run on them, rebuilt from the extraction cache with no model call.
    None when any extraction is not cached, so a trace never rests on a partial read."""
    with auditor_workspace(binder.root) as root:
        if VARIANTS[binder.extraction].ocr:
            ocr.add_text_layers(root, binder.cache / "scan-text")
        documents = read_cached(replace(binder, root=root), session.get("corrections") or [])
    if documents is None:
        return None
    extraction = session.get("extraction") or {}
    return {
        "extraction_model": binder.extraction_model,
        "extraction_calls": extraction.get("calls", 0),
        "extraction_cost_usd": extraction.get("cost_usd", 0.0),
        "requested_profile": binder.profile.value,
        "extraction_errors": {},
        **build_trace(documents, binder.context, binder.profile),
    }


def read_cached(binder: Binder, corrections: list[dict]) -> list[Document] | None:
    probe = replace(
        binder,
        live_extraction=False,
        documents=None,
        meter=None,
        cached=None,
        records={},
        notes={},
        corrections=corrections,
    )
    try:
        return probe.extracted()
    except RuntimeError:
        return None


def list_documents(ctx: RunContext[Binder]) -> list[str]:
    """List every PDF in the binder, relative to its root."""
    return sorted(p.relative_to(ctx.deps.root).as_posix() for p in ctx.deps.root.rglob("*.pdf"))


def read_document(ctx: RunContext[Binder], path: str, pages: str = "") -> str:
    """Read a PDF's text by page. pages is a page number or range such as "3" or "2-5" (default: from page 1).
    Returns as many of those pages as fit in 12,000 characters; the header gives the page count and the range to
    request next when more remain. Page numbers match the PDF's own pages and are the ones to cite."""
    texts = review.pages(ctx.deps.path(path))
    if not texts:
        return f"[{path}: no text layer]"
    first, dash, last = pages.partition("-")
    start = max(1, int(first or 1))
    end = min(len(texts), int(last) if last else len(texts) if dash or not first else start)
    if start > len(texts):
        raise ModelRetry(f"{path} has {len(texts)} pages")
    shown, size = [], 0
    for number in range(start, end + 1):
        text = texts[number - 1]
        if shown and size + len(text) > READ_CHARS:
            break
        shown.append(f"--- page {number} ---\n{text}")
        size += len(text)
    last_shown = start + len(shown) - 1
    more = f"; next: pages={last_shown + 1}-{end}" if last_shown < end else ""
    return f"[{path} pages {start}-{last_shown} of {len(texts)}{more}]\n" + "".join(shown)


def search_documents(ctx: RunContext[Binder], pattern: str, path: str = "", offset: int = 0) -> dict:
    """Search PDF text for a case-insensitive regular expression, in every PDF or in the PDFs whose path contains
    path. Returns matching lines as "file p.N: line", the total match count, and next_offset when more remain."""
    expression = re.compile(pattern, re.IGNORECASE)
    hits = []
    for pdf in sorted(ctx.deps.root.rglob("*.pdf")):
        name = pdf.relative_to(ctx.deps.root).as_posix()
        if path.lower() not in name.lower():
            continue
        for number, text in enumerate(review.pages(pdf), 1):
            lines = (line.strip()[:200] for line in text.splitlines() if expression.search(line))
            hits += [f"{name} p.{number}: {line}" for line in lines]
    page = hits[offset : offset + MAX_HITS]
    more = offset + len(page) < len(hits)
    return {"matches": page, "total": len(hits), "next_offset": offset + len(page) if more else None}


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
    binder = ctx.deps
    for document in binder.extracted():
        if document.path == path:
            record = binder.records.get(path)
            parts = audit_binder.Binder(binder.extracted())
            part = (
                {"part_of_consent_version": parts.consent_version(document.facts)}
                if any(d.path == path for d, _ in parts.consent_components)
                else {}
            )
            return {
                **document.facts.model_dump(mode="json"),
                **part,
                **({"record": record.model_dump(mode="json")} if record else {}),
                **binder.gaps(document),
            }
    raise ValueError(f"No extracted document at {path}")


def inspect_entity(ctx: RunContext[Binder], name: str) -> dict:
    """Everything the world model holds about one person, lab, IRB or equipment item, by name (partial names work).
    Use it before raising or rejecting an issue about that entity, or to see what a suspect extracted fact affects.
    Returns its roles, duties and delegated tasks; its connections to other entities in both directions with the
    documents that show them; the extracted facts of its own documents; its findings; obligations, which give each
    applicable check as violated, passed, or "not evaluated" with the missing input (not evaluated is not a pass);
    and depends_on_its_facts, each fact traced to the checks that read it, the findings it feeds and their owners.
    An unknown or ambiguous name returns the entity names to choose from. Large shared logs say "use get_facts"."""
    b = ctx.deps
    return lookup.inspect(b.extracted(), b.context, b.profile, name, generic=b.records, gaps=b.gaps)


def get_requirements(ctx: RunContext[Binder], query: str, offset: int = 0) -> dict:
    """Requirements that apply to one thing, with who they apply to, the condition, the time window, the evidence
    and each check's tier and title. query is a check id (cv.stale), a requirement id, a document type
    (medical_license, "Form FDA 1572"), a site role (nurse, sub_investigator), a person in this binder, or else a
    topic word matched against statements and groups (IRB, calibration). Use it to confirm a requirement applies to
    this role and study before raising an issue the checks did not. Returns matched_as (how the query was read),
    total, one page of requirements and next_offset; when next_offset is not null, call again with that offset."""
    b = ctx.deps
    return lookup.requirements(query, offset, lookup.person_roles(b.extracted(), b.context, b.profile))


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


def edit_document(documents: list[Document], path: str, field: str, value: Any) -> Any:
    """Set one field of one extracted document, validating the result, and return the old value."""
    index = next((i for i, d in enumerate(documents) if d.path == path), None)
    if index is None:
        raise ValueError(f"No extracted document at {path}")
    facts = documents[index].facts
    data = facts.model_dump(mode="json")
    if isinstance(value, str) and value[:1] in "[{":
        value = json.loads(value)
    old = set_path(data, field.split("."), value)
    documents[index] = Document(path=path, facts=type(facts).model_validate(data))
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
    if len(binder.corrections) >= binder.max_corrections:
        raise ModelRetry(f"at most {binder.max_corrections} corrections per session")
    page = review.find_quote(binder.root, path, quote)
    if page is None:
        raise ModelRetry(f"the quote is not in {path}; copy the text exactly as it appears on the page")
    documents = binder.extracted()
    before = {(f.check, f.subject): f.message for f in binder.findings()}
    try:
        old = edit_document(documents, path, field, value)
    except (KeyError, IndexError, ValueError, TypeError) as error:
        raise ModelRetry(f"cannot set {field}: {error}") from error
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


def review_tiered_issues(ctx: RunContext[Binder], issues: list[TieredIssue]) -> list[dict]:
    return review_issues(ctx, issues)


review_tiered_issues.__doc__ = review_issues.__doc__

TOOLS = [run_checks, get_facts, inspect_entity, get_requirements, search_documents, list_documents, read_document]
ALL_TOOLS = {tool.__name__: tool for tool in [*TOOLS, correct_fact, review_issues]}


def tools_for(version: AgentVersion) -> list:
    """Versions before toolset 2 keep the tools they ran with. A prioritized report drafts tiered issues, so its
    review_issues takes that shape."""
    from pydantic_ai import Tool

    tools = ALL_TOOLS if version.toolset else {**ALL_TOOLS, **tools_v1.TOOLS}
    return [
        Tool(review_tiered_issues, name=name) if version.report and name == "review_issues" else tools[name]
        for name in version.tools
    ]


def tool_definitions(version: AgentVersion) -> list[dict]:
    """The tools exactly as the model is offered them: name, description and JSON schema of the arguments."""
    from pydantic_ai.toolsets import FunctionToolset

    return [
        {"name": name, "description": tool.description, "parameters": tool.function_schema.json_schema}
        for name, tool in FunctionToolset(tools_for(version)).tools.items()
    ]


def answer_type(
    version: AgentVersion, follow_up: bool = False, audit_reply: bool = False, chat: bool = False
) -> type[BaseModel]:
    if chat:
        return chat_answer(version)
    if follow_up:
        return Reply
    if version.report:
        return create_model(
            "Report",
            overview=(str, Field(description="Two to four sentences: the core problems and their root causes")),
            issues=(list[TieredIssue], Field(max_length=version.max_issues)),
            total_found=(int, Field(description="How many issues you found before applying the limit")),
            truncated=(bool, Field(description="True when total_found is more than the issues listed")),
            rejected_checks=(list[Rejection], Field(default_factory=list)),
            **({"reply": (str, Field(description=REPLY_DESCRIPTION))} if audit_reply else {}),
        )
    base = CitedAnswer if version.cite else Answer
    if version.max_issues == MAX_ISSUES and not (version.reinstate or audit_reply):
        return base
    fields = {
        "issues": (list[CitedIssue if version.cite else Issue], Field(max_length=version.max_issues)),
        **({"rejected_checks": (list[Rejection], Field(default_factory=list))} if version.reinstate else {}),
        **({"reply": (str, Field(description=REPLY_DESCRIPTION))} if audit_reply else {}),
    }
    return create_model(base.__name__, **fields)


def chat_answer(version: AgentVersion) -> type[BaseModel]:
    """A chat turn always replies; it fills the audit fields only when it ran the audit."""
    issue = TieredIssue if version.report else CitedIssue if version.cite else Issue
    fields: dict = {
        "reply": (str, Field(description=REPLY_DESCRIPTION)),
        "issues": (list[issue], Field(default_factory=list, max_length=version.max_issues)),
        "rejected_checks": (list[Rejection], Field(default_factory=list)),
    }
    if version.report:
        fields |= {
            "overview": (str | None, None),
            "total_found": (int, 0),
            "truncated": (bool, False),
        }
    return create_model("ChatAnswer", **fields)


def system_prompt(version: AgentVersion, chat: str | None = None) -> str:
    return f"{chat}\n\n{version.instructions()}" if chat else version.instructions()


def settle(issues: list[Issue | TieredIssue], limit: int = MAX_ISSUES) -> list[dict]:
    """A known check keeps its catalogued tier and severity; an unknown check id is dropped. A tiered issue gets the
    severity of its tier, so there is one scale."""
    settled = []
    for issue in issues[:limit]:
        row = issue.model_dump()
        if issue.check in CHECKS:
            tier = CHECKS[issue.check].tier.name
            row.update(severity=TIER_SEVERITY[tier], **({"tier": tier} if "tier" in row else {}))
        else:
            row["check"] = None
            if "tier" in row:
                row["severity"] = TIER_SEVERITY[row["tier"]]
        settled.append(row)
    return settled


def tier_of(issue: dict) -> int:
    return TIERS.index(issue["tier"]) if issue.get("tier") in TIERS else len(TIERS)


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


def assign_findings(issues: list[dict], findings: list[dict]) -> list[dict | None]:
    """The finding behind each check issue, one finding per issue: a named match first, then the next of that check."""
    free = list(findings)
    assigned = []
    for issue in issues:
        pool = [f for f in free if issue["check"] and f["check"] == issue["check"]]
        named = [f for f in pool if review.mentions(issue["title"], f)]
        chosen = (named or pool or [None])[0]
        if chosen is not None:
            free.remove(chosen)
        assigned.append(chosen)
    return assigned


def reinstate(
    root: Path, kept: list[dict], findings: list[dict], rejections: list[dict], limit: int, strict: bool = False,
    by_tier: bool = False,
) -> tuple[list[dict], dict]:  # fmt: skip
    """Every check finding stays in the answer unless the agent rejected it with a quote that refutes its fact.

    Check issues follow engine rank; with by_tier, every issue follows its tier and keeps the agent's order within it,
    and a reinstated finding goes at the end of its tier. The limit cuts from the bottom, so a lower-tier issue never
    displaces a higher-tier one."""
    assigned = assign_findings(kept, findings)
    by_key = {(f["check"], f["subject"]): f for f in findings}
    accepted = [r for r in rejections if review.verified_citations(root, [r.get("citation") or {}])]
    if strict:
        accepted = [
            r for r in accepted if (f := by_key.get((r.get("check"), r.get("subject")))) and review.refutes(root, f, r)
        ]
    rejected = {(r["check"], r["subject"]) for r in accepted}
    covered = {id(f) for f in assigned if f}
    added = [
        (
            f["rank"],
            {
                "title": f["message"], "severity": f["severity"], "documents": f["documents"], "check": f["check"],
                "evidence": review.check_evidence(root, f), "requirement": review.requirement_for(f["check"]),
                **({"tier": CHECKS[f["check"]].tier.name} if by_tier and f["check"] in CHECKS else {}),
            },
        )
        for f in findings
        if id(f) not in covered and (f["check"], f["subject"]) not in rejected
    ]  # fmt: skip
    rows = [(f["rank"] if f else None, issue) for issue, f in zip(kept, assigned, strict=True)] + added
    if by_tier:
        ordered = sorted((issue for _, issue in rows), key=tier_of)
    else:
        checked = sorted((row for row in rows if row[0] is not None), key=lambda row: row[0])
        ordered = [issue for _, issue in checked] + [issue for rank, issue in rows if rank is None]
    log = {
        "reinstated": [{"check": a["check"], "title": a["title"]} for _, a in added],
        "rejections": [{**r, "accepted": r in accepted} for r in rejections],
        "over_limit": [i["title"] for i in ordered[limit:]],
    }
    return ordered[:limit], log


def checks_report(root: Path, findings: list[dict], limit: int, error: str) -> tuple[list[dict], dict]:
    """What a prioritized report falls back to when the session fails: the ranked check findings."""
    issues = [
        {
            "title": f["message"], "severity": f["severity"], "documents": f["documents"], "check": f["check"],
            "evidence": review.check_evidence(root, f), "requirement": review.requirement_for(f["check"]),
            **({"tier": CHECKS[f["check"]].tier.name} if f["check"] in CHECKS else {}),
        }
        for f in findings
    ]  # fmt: skip
    report = {
        "overview": None,
        "total_found": len(issues),
        "truncated": len(issues) > limit,
        "agent_incomplete": True,
        "agent_error": error,
    }
    return issues[:limit], report


def ceiling(given, cap, default):
    """A version's limit caps what a caller asks for; with neither, the caller's default holds."""
    values = [value for value in (given, cap) if value is not None]
    return min(values) if values else default


def prompt_for(context: AuditContext, task: str) -> str:
    return (
        f"Today's date: {context.as_of.isoformat()}\n"
        f"Planned site activation date: {context.activation_date.isoformat()}\n\n{task}"
    )


def ollama_model(name: str, num_ctx: int = AGENT_NUM_CTX):
    """The OpenAI-compatible endpoint ignores request options and cuts the prompt to about 2,048 tokens, but it honours
    a context size baked into the model. A derived tag carrying num_ctx costs no extra weights and gives the loop the
    whole prompt."""
    import httpx
    from pydantic_ai.models.ollama import OllamaModel
    from pydantic_ai.providers.ollama import OllamaProvider

    host = ollama_host()
    tag = f"{name}-oracle-ctx{num_ctx // 1024}k"
    if not {tag, f"{tag}:latest"} & set(ollama_models(host, timeout=10) or []):
        created = httpx.post(
            f"{host}/api/create",
            json={"model": tag, "from": name, "parameters": {"num_ctx": num_ctx}, "stream": False},
            timeout=120,
        )
        created.raise_for_status()
    return OllamaModel(tag, provider=OllamaProvider(base_url=f"{host}/v1"))


def pydantic_model(spec: str, effort: str | None):
    from pydantic_ai.settings import ModelSettings

    provider, _, name = spec.partition(":")
    settings = ModelSettings(thinking=effort) if effort else ModelSettings()
    if provider == "anthropic":
        from pydantic_ai.models.anthropic import AnthropicModel

        return AnthropicModel(name), settings
    if provider == "ollama":
        return ollama_model(name), settings
    if provider == "codex":
        from pydantic_ai.models.openai_codex import OpenAICodexModel

        name, _, suffix = name.partition("@")
        effort = effort or suffix or None
        return OpenAICodexModel(name), ModelSettings(thinking=effort) if effort else ModelSettings()
    raise ValueError(f"the PydanticAI loop takes ollama:, anthropic: or codex: models, got {spec!r}")


def run_pydantic(
    binder: Binder, model, prompt: str, *, effort: str | None, request_limit: int, version: AgentVersion = V1,
    history: list[dict] | None = None, follow_up: bool = False, retries: int = 1,
    activity: ActivityCallback | None = None, audit_reply: bool = False, chat: str | None = None,
) -> dict:  # fmt: skip
    from pydantic_ai import Agent, capture_run_messages
    from pydantic_ai.capabilities import Hooks
    from pydantic_ai.messages import ModelMessagesTypeAdapter, ToolCallPart, ToolReturnPart
    from pydantic_ai.models import Model
    from pydantic_ai.settings import ModelSettings
    from pydantic_ai.toolsets import FunctionToolset
    from pydantic_ai.usage import UsageLimits

    llm, settings = (model, ModelSettings()) if isinstance(model, Model) else pydantic_model(model, effort)
    output = answer_type(version, follow_up, audit_reply, chat is not None)
    if chat is not None:
        # A small model often answers a chat message in plain text; take that as the reply instead of retrying.
        output = [output, str]
    capabilities = []
    if activity is not None:
        hooks = Hooks()

        @hooks.on.prepare_model_request
        async def report_model(_ctx, request_context):
            activity("model", "Waiting for the model")
            return request_context

        @hooks.on.before_tool_execute(tools=version.tools)
        async def report_tool(_ctx, *, call, tool_def, args):
            name = tool_def.name
            activity("tool", TOOL_ACTIVITY.get(name, f"Calling {name}"))
            return args

        capabilities.append(hooks)
    agent = Agent(
        llm,
        deps_type=Binder,
        output_type=output,
        retries=retries,
        instructions=system_prompt(version, chat),
        toolsets=[FunctionToolset(tools_for(version))],
        capabilities=capabilities,
    )
    prior = ModelMessagesTypeAdapter.validate_python(history) if history else None
    error, result = None, None
    with capture_run_messages() as captured:
        try:
            limits = UsageLimits(request_limit=request_limit)
            result = agent.run_sync(
                prompt, deps=binder, model_settings=settings, usage_limits=limits, message_history=prior
            )
        except Exception as failure:
            error = f"{type(failure).__name__}: {failure}"
    messages = result.new_messages() if result else captured[len(prior or []) :]
    returns = {p.tool_call_id: p for m in messages for p in m.parts if isinstance(p, ToolReturnPart)}
    calls = [
        {"tool": p.tool_name, "input": p.args_as_dict(), "result": str(returns[p.tool_call_id].content)}
        for m in messages
        for p in m.parts
        if isinstance(p, ToolCallPart) and p.tool_call_id in returns and p.tool_name in version.tools
    ]
    usage = result.usage if result else None
    model_calls = pydantic_calls(messages, version.tools)
    answer = result.output if result else None
    text = isinstance(answer, str)
    return {
        "error": error,
        "issues": answer.issues if answer is not None and not text and (chat or not follow_up) else [],
        "reply": answer if text else getattr(answer, "reply", None),
        "raw_output": {"reply": answer} if text else answer.model_dump(mode="json") if answer is not None else None,
        "tool_calls": calls,
        "model_calls": model_calls,
        "num_turns": usage.requests if usage else None,
        "model_usage": usage and pydantic_usage(model_calls),
        "session_cost_usd": api_session_usd(model, model_calls),
        "state": binder.state(),
        "messages": ModelMessagesTypeAdapter.dump_python(result.all_messages() if result else captured, mode="json"),
    }


def api_session_usd(spec, model_calls: list[dict]) -> float:
    if not (isinstance(spec, str) and spec.startswith("anthropic:")):
        return 0.0
    return round(
        sum(
            api_usd(
                spec.removeprefix("anthropic:"),
                call["input_tokens"] or 0,
                call["output_tokens"] or 0,
                call["cache_read_tokens"] or 0,
                call["cache_write_tokens"] or 0,
            )
            for call in model_calls
        ),
        4,
    )


def pydantic_usage(model_calls: list[dict]) -> dict:
    """Token totals per model, shaped like the Claude CLI's modelUsage."""
    totals: dict[str, dict] = {}
    for call in model_calls:
        row = totals.setdefault(call["model"] or "unknown", {})
        for key, name in (
            ("input_tokens", "inputTokens"),
            ("output_tokens", "outputTokens"),
            ("cache_read_tokens", "cacheReadInputTokens"),
            ("cache_write_tokens", "cacheCreationInputTokens"),
        ):
            row[name] = row.get(name, 0) + (call[key] or 0)
    return totals


def binder_args(binder: Binder) -> list[str]:
    return [
        "--root", str(binder.root),
        "--as-of", binder.context.as_of.isoformat(),
        "--activation", binder.context.activation_date.isoformat(),
        "--profile", binder.profile.value,
        "--extraction-model", binder.extraction_model,
        "--cache", str(binder.cache.resolve()),
    ]  # fmt: skip


def run_streaming(
    command: list[str], prompt: str, *, cwd: Path, env: dict, timeout: int,
    on_event: Callable[[dict], None] | None = None,
) -> tuple[list, str, float]:  # fmt: skip
    """Run a command that prints JSON lines, stamping each line with the time it arrived."""
    started = time.monotonic()
    process = subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=cwd, env=env
    )
    lines: list[tuple[float, str]] = []
    errors: list[str] = []

    def read_stdout() -> None:
        for line in process.stdout:
            received = time.monotonic()
            if on_event is not None:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    event = None
                if isinstance(event, dict):
                    on_event(event)
                    if event.get("type") == "stream_event":
                        continue
            lines.append((received, line))

    readers = [
        threading.Thread(target=read_stdout),
        threading.Thread(target=lambda: errors.append(process.stderr.read())),
    ]
    for reader in readers:
        reader.start()
    process.stdin.write(prompt)
    process.stdin.close()
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        raise
    finally:
        for reader in readers:
            reader.join()
    return lines, "".join(errors), started


def run_claude(
    binder: Binder, model: str, prompt: str, *, max_usd: float, timeout: int, version: AgentVersion = V1,
    resume: str | None = None, follow_up: bool = False, persist: bool = False, effort: str | None = None,
    activity: ActivityCallback | None = None, audit_reply: bool = False, chat: str | None = None,
) -> dict:  # fmt: skip
    """persist keeps the CLI's own session so a later turn can resume it. A follow-up turn resumes `resume`."""
    from oracle.isolation import clean_env

    with tempfile.TemporaryDirectory(prefix="oracle-agent-") as temporary:
        meter_file = Path(temporary) / "meter.json"
        corrections_file = Path(temporary) / "corrections.json"
        corrections_file.write_text(json.dumps(binder.corrections, default=str))
        server = {
            "command": sys.executable,
            "args": [
                "-m",
                "oracle.harness",
                "serve",
                *binder_args(binder),
                "--meter-file",
                str(meter_file),
                "--corrections-file",
                str(corrections_file),
                "--version",
                version.name,
            ],  # fmt: skip
        }
        command = [
            "claude", "-p",
            "--strict-mcp-config", "--mcp-config", json.dumps({"mcpServers": {"oracle": server}}),
            "--setting-sources", "", *([] if persist or resume else ["--no-session-persistence"]),
            "--disable-slash-commands",
            *(["--resume", resume] if resume else []),
            "--system-prompt", system_prompt(version, chat),
            "--model", model,
            *(["--effort", effort] if effort else []),
            "--output-format", "stream-json", "--verbose",
            *(["--include-partial-messages"] if activity is not None else []),
            "--json-schema",
            json.dumps(answer_type(version, follow_up, audit_reply, chat is not None).model_json_schema()),
            "--max-budget-usd", str(max_usd),
            "--tools", "",
            "--allowedTools", *(f"mcp__oracle__{name}" for name in version.tools),
        ]  # fmt: skip
        observer = {"on_event": claude_activity(activity, version.tools)} if activity is not None else {}
        try:
            lines, stderr, started = run_streaming(
                command, prompt, cwd=binder.root, env=clean_env(), timeout=timeout, **observer
            )
        except subprocess.TimeoutExpired:
            if not version.report:
                raise
            lines, stderr, started = [], f"session timed out after {timeout} s", time.monotonic()
        state = json.loads(meter_file.read_text()) if meter_file.exists() else {}
    payload, calls, model_calls, init = parse_stream(stamp_stream(lines), started)
    structured = payload.get("structured_output") or {}
    issue_type = TieredIssue if version.report else CitedIssue if version.cite else Issue
    down = [row["name"] for row in init.get("mcp_servers", []) if row.get("status") != "connected"]
    if down:
        error = f"MCP server not connected: {', '.join(down)}"
    else:
        error = None if structured else (payload.get("result") or stderr[-500:])
    if version.report and structured and (chat or not follow_up):
        try:
            answer_type(version, chat=chat is not None).model_validate(structured)
        except ValueError as invalid:
            error, structured = f"invalid structured output: {invalid}"[:500], {}
    return {
        "error": error,
        "issues": [issue_type.model_validate(issue) for issue in structured.get("issues", [])],
        "reply": structured.get("reply"),
        "raw_output": payload.get("structured_output") or payload.get("result"),
        "tool_calls": [{**call, "tool": call["tool"].removeprefix("mcp__oracle__")} for call in calls],
        "model_calls": model_calls,
        "num_turns": payload.get("num_turns"),
        "model_usage": payload.get("modelUsage"),
        "session_cost_usd": payload.get("total_cost_usd", 0.0),
        "claude_session_id": payload.get("session_id"),
        "state": state,
        "command": command,
    }


def run_session(
    binder: Binder, model, task: str, *, effort: str | None = None, request_limit: int | None = None,
    max_usd: float | None = None, timeout: int | None = None, world_model: bool = False,
    version: AgentVersion | None = None,
    follow_up: str | None = None, resume: dict | None = None, persist: bool = False, retries: int = 1,
    activity: ActivityCallback | None = None, audit_reply: bool = False, chat: str | None = None,
) -> dict:  # fmt: skip
    """One agent session over a binder, in the shape calibrate saves for every auditor.

    The session runs in a fresh PDF-only copy of the binder outside the repository, unless binder.root already is
    one: live chat keeps one workspace per conversation because the Claude CLI resumes sessions by working directory.
    A follow-up turn sends `follow_up` instead of the audit task and continues from `resume`, the claude_session_id or
    messages that the previous turn's session returned. The version's limits cap request_limit, max_usd and timeout.
    `chat` is live chat's preamble to the version's instructions: every turn replies, and returns findings only when it
    ran the checks.
    """
    arguments = dict(
        effort=effort, request_limit=request_limit, max_usd=max_usd, timeout=timeout, world_model=world_model,
        version=version, follow_up=follow_up, resume=resume, persist=persist, retries=retries, activity=activity,
        audit_reply=audit_reply, chat=chat,
    )  # fmt: skip
    if outside(binder.root, REPO):
        return _session(binder, model, task, **arguments)
    original = binder.root
    with auditor_workspace(original) as root:
        binder.root = root
        try:
            return _session(binder, model, task, **arguments)
        finally:
            binder.root = original


def _session(
    binder: Binder, model, task: str, *, effort, request_limit, max_usd, timeout, world_model, version, follow_up,
    resume, persist, retries, activity: ActivityCallback | None, audit_reply: bool, chat: str | None,
) -> dict:  # fmt: skip
    version = version or AGENTS["v2" if world_model else "v1"]
    request_limit = ceiling(request_limit, version.request_limit, REQUEST_LIMIT)
    max_usd = ceiling(max_usd, version.max_session_usd, MAX_USD)
    timeout = ceiling(timeout, version.timeout_seconds, TIMEOUT_SECONDS)
    binder.review_sources = version.review_sources
    binder.extraction = version.extraction
    binder.max_corrections = version.max_corrections or MAX_CORRECTIONS
    if VARIANTS[version.extraction].ocr:
        if activity is not None and ocr.scanned(binder.root):
            activity("status", "Preparing searchable PDFs")
        ocr.add_text_layers(binder.root, binder.cache / "scan-text")
    resume = resume or {}
    prompt = follow_up or prompt_for(binder.context, task)
    started = time.monotonic()
    if isinstance(model, str) and model.startswith("claude:"):
        outcome = run_claude(
            binder, model.removeprefix("claude:"), prompt, max_usd=max_usd, timeout=timeout, version=version,
            resume=resume.get("claude_session_id"), follow_up=follow_up is not None, persist=persist, effort=effort,
            activity=activity, audit_reply=audit_reply, chat=chat,
        )  # fmt: skip
    else:
        outcome = run_pydantic(
            binder, model, prompt, effort=effort, request_limit=request_limit, version=version,
            history=resume.get("messages"), follow_up=follow_up is not None, retries=retries, activity=activity,
            audit_reply=audit_reply, chat=chat,
        )  # fmt: skip
    state = outcome.pop("state")
    issues = outcome.pop("issues")
    extra: dict = {}
    if chat is not None and not any(call["tool"] == "run_checks" for call in outcome["tool_calls"]):
        return finish(binder, model, version, prompt, started, outcome, state, [], extra, follow_up, chat=chat)
    audit = follow_up is None or chat is not None
    if version.report and audit and (outcome["error"] and not issues):
        state = fallback_state(binder, state)
        checks = state.get("findings", [])
        findings, extra["report"] = checks_report(binder.root, checks, version.max_issues, outcome["error"])
        return finish(
            binder, model, version, prompt, started, outcome, state, findings, extra, follow_up,
            audit_reply=audit_reply, chat=chat,
        )  # fmt: skip
    findings = settle(issues, version.max_issues)
    if version.cite:
        findings, extra["dropped"] = present(binder.root, findings, state.get("findings", []))
    if version.reinstate and audit:
        rejections = (
            (outcome["raw_output"] or {}).get("rejected_checks", []) if isinstance(outcome["raw_output"], dict) else []
        )
        findings, extra["reinstatement"] = reinstate(
            binder.root,
            findings,
            state.get("findings", []),
            rejections,
            version.max_issues,
            version.strict_rejections,
            by_tier=bool(version.report),
        )
        if version.report:
            answer = outcome["raw_output"] if isinstance(outcome["raw_output"], dict) else {}
            over = extra["reinstatement"]["over_limit"]
            extra["report"] = {
                "overview": answer.get("overview"),
                "total_found": max(answer.get("total_found") or 0, len(findings) + len(over)),
                "truncated": bool(answer.get("truncated") or over),
                "agent_incomplete": False,
            }
    verifier_cost = 0.0
    if "pass" in version.verify and isinstance(model, str) and audit:
        if activity is not None:
            activity("model", "Verifying draft findings")
        step = dict(version.models).get("verifier", "arm")
        verifier = Metered(connect(model if step == "arm" else step))
        draft = findings
        findings, extra["verification"] = review.verify_pass(verifier, binder.root, draft, state.get("findings", []))
        extra["draft_findings"] = draft
        verifier_cost = round(verifier.cost_usd, 4)
        extra["verification"]["cost_usd"] = verifier_cost
    return finish(
        binder, model, version, prompt, started, outcome, state, findings, extra, follow_up, verifier_cost, audit_reply,
        chat,
    )  # fmt: skip


def fallback_state(binder: Binder, state: dict) -> dict:
    """The session's state, with the checks run here if the session ended before it ran them."""
    if state.get("findings"):
        return state
    try:
        binder.findings()
    except Exception:
        return state
    return {**state, **binder.state()}


def finish(
    binder: Binder, model, version: AgentVersion, prompt: str, started: float, outcome: dict, state: dict,
    findings: list[dict], extra: dict, follow_up: str | None, verifier_cost: float = 0.0, audit_reply: bool = False,
    chat: str | None = None,
) -> dict:  # fmt: skip
    tool_results = externalize_results(outcome["tool_calls"])
    extraction = {
        key: state[key] for key in ("calls", "cost_usd", "seconds", "full_usd", "unpriced_hits") if key in state
    }
    extraction_cost = extraction.get("cost_usd", 0.0)
    return {
        "prompt": prompt,
        "condition": "oracle-agent+onto" if version.world_model else "oracle-agent",
        "agent_version": version.name,
        "extraction_model": binder.extraction_model,
        "wall_seconds": round(time.monotonic() - started, 1),
        "tool_cost_usd": extraction_cost,
        "tool_seconds": extraction.get("seconds", 0.0),
        **(
            {"tool_full_usd": extraction["full_usd"]}
            if "full_usd" in extraction and not extraction.get("unpriced_hits")
            else {}
        ),
        "cost_usd": round(outcome["session_cost_usd"] + extraction_cost + verifier_cost, 4),
        "findings": findings,
        "corrections": state.get("corrections", []),
        "checks_at_end": state.get("findings", []),
        "extraction": extraction,
        "system_prompt": system_prompt(version, chat),
        "tool_definitions": tool_definitions(version),
        "answer_schema": answer_type(version, follow_up is not None, audit_reply, chat is not None).model_json_schema(),
        **({"tool_results_full": tool_results} if tool_results else {}),
        **extra,
        **outcome,
    }


def serve(binder: Binder, meter_file: Path, version: AgentVersion = V1) -> None:
    """Minimal MCP stdio server over the version's tools. After each call it writes the session state to meter_file."""
    from pydantic_ai.toolsets import FunctionToolset

    tools = FunctionToolset(tools_for(version)).tools
    definitions = tool_definitions(version)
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
                    {"name": d["name"], "description": d["description"], "inputSchema": d["parameters"]}
                    for d in definitions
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
    served.add_argument("--corrections-file")
    served.add_argument("--version", default="v1", choices=sorted(AGENTS))
    args = parser.parse_args()
    binder = Binder(
        root=Path(args.root),
        context=AuditContext(as_of=date.fromisoformat(args.as_of), activation_date=date.fromisoformat(args.activation)),
        profile=ProfileId(args.profile),
        extraction_model=args.extraction_model,
        cache=Path(args.cache),
        review_sources=AGENTS[args.version].review_sources,
        extraction=AGENTS[args.version].extraction,
        max_corrections=AGENTS[args.version].max_corrections or MAX_CORRECTIONS,
        corrections=json.loads(Path(args.corrections_file).read_text()) if args.corrections_file else [],
    )
    serve(binder, Path(args.meter_file), AGENTS[args.version])


if __name__ == "__main__":
    main()

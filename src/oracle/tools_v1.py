"""The document and lookup tools as agent versions v1 to v4.2 ran them, kept so those versions replay unchanged."""

import re
from typing import Any

from pydantic_ai import RunContext

from oracle.binder import person_key
from oracle.definitions import REQUIREMENTS
from oracle.extract import read_pdf
from oracle.graph.catalog_requirements import SLOTS
from oracle.graph.projection import project

PAGE_CHARS = 8000
MAX_HITS = 40


def read_document(ctx: RunContext[Any], path: str, page: int = 1) -> str:
    """Read one PDF's text, 8000 characters per page. Pages count from 1."""
    text = read_pdf(ctx.deps.path(path))
    pages = max(1, -(-len(text) // PAGE_CHARS))
    return f"[{path} page {page} of {pages}]\n{text[(page - 1) * PAGE_CHARS : page * PAGE_CHARS]}"


def search_documents(ctx: RunContext[Any], pattern: str) -> list[str]:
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


def inspect_entity(ctx: RunContext[Any], name: str) -> dict:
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


def get_requirements(ctx: RunContext[Any], topic: str) -> list[dict]:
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


TOOLS = {tool.__name__: tool for tool in (read_document, search_documents, inspect_entity, get_requirements)}

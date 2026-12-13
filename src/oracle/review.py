"""Reviewer support for the audit agent: page-level evidence, quote checks, duplicate hints and a verifier pass.

Everything here except the verifier pass is deterministic. Evidence is located in the PDF text after extraction, so the
extraction cache stays valid.
"""

import json
import re
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path

from oracle.definitions import OWNER
from oracle.extract import read_pdf
from oracle.graph.profiles import requirement_source

QUOTE_WORDS = 25
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
IDENTIFIER = re.compile(r"\b[A-Z]{2,5}-\d{2,4}(?:-\d{2})?\b")
TOPICS = {
    "irb": ("irb", "approval", "continuing review", "consent"),
    "form1572": ("1572", "statement of investigator"),
    "license": ("license", "licence"),
    "cv": ("cv", "curriculum vitae"),
    "financial_disclosure": ("financial", "disclosure"),
    "training": ("training", "trained", "gcp"),
    "delegation": ("delegat", "authoriz"),
    "lab": ("lab", "clia", "cap ", "normal range", "reference range"),
    "equipment": ("calibrat", "equipment", "asset"),
    "protocol": ("protocol", "signature page"),
    "ib": ("brochure",),
    "pi": ("principal investigator",),
    "identity": ("name",),
    "document": ("version",),
    "blinding": ("unblind", "blind", "decod"),
    "ip_label": ("label", "caution"),
    "agreement": ("agreement", "contract"),
    "advertisement": ("advertis", "recruit"),
}

SOURCE_NOTE = "If the source text contradicts the finding, fix the fact with correct_fact; do not report it."
REVIEWER_QUESTIONS = (
    "Does the requirement apply to this role and study type?",
    "Is the evidence the document's content rather than its file name or folder?",
    "Is it more than a convention (typed signature, name variant, superseded copy, person not delegated)?",
    "Is it already covered by a check finding?",
)


@cache
def pages(pdf: Path) -> tuple[str, ...]:
    text = read_pdf(pdf)
    if not text:
        return ()
    return tuple(re.split(r"--- page \d+ ---\n", text)[1:])


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'").replace("—", "-").replace("–", "-")
    return re.sub(r"\s+", " ", re.sub(r"[\"“”]", "", text)).strip()


def find_quote(root: Path, path: str, quote: str, page: int | None = None) -> int | None:
    """The page on which a quote appears, allowing whitespace, case and small copying differences."""
    wanted = normalize(quote)
    if not wanted:
        return None
    pdf = (root / path).resolve()
    if not pdf.is_relative_to(root.resolve()) or not pdf.is_file():
        return None
    texts = pages(pdf)
    order = sorted(range(len(texts)), key=lambda i: i + 1 != page)
    for index in order:
        text = normalize(texts[index])
        if wanted in text:
            return index + 1
        match = SequenceMatcher(None, text, wanted, autojunk=False).find_longest_match(0, len(text), 0, len(wanted))
        if len(wanted) >= 12 and match.size >= 0.85 * len(wanted):
            return index + 1
    return None


COMMON = {"clinical", "services", "service", "laboratory", "laboratories", "lab", "labs", "center", "medical", "health"}
WINDOW = 8
ROW_LINES = 6


def subject_terms(subject: str, message: str) -> tuple[list[str], list[str]]:
    kind, _, key = subject.partition(":")
    if kind in {"person", "lab"}:
        names = [w for w in key.split("-") if len(w) > 2 and w not in COMMON]
    else:
        names = [key] if key and kind == "equipment" else []
    return [*names, *IDENTIFIER.findall(message)], DATE.findall(message)


def locate(root: Path, path: str, terms: tuple[list[str], list[str]]) -> dict | None:
    """The shortest run of page lines, starting at a label line, that best covers the subject's names and dates."""
    names, dates = terms
    pdf = (root / path).resolve()
    if not (names or dates) or not pdf.is_relative_to(root.resolve()) or not pdf.is_file():
        return None
    best = (0, 0, 0, "")
    for number, text in enumerate(pages(pdf), 1):
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        lowered = [line.lower() for line in lines]
        for i in range(len(lines)):
            if not any(t.lower() in lowered[i] for t in [*names, *dates]):
                continue
            window = lowered[i : i + WINDOW]
            hits = [j for j, line in enumerate(window) if any(t.lower() in line for t in [*names, *dates])]
            text_window = " ".join(window)
            score = sum(n.lower() in text_window for n in names) + 3 * sum(d in text_window for d in dates)
            span = hits[-1] + 1
            if score > best[0]:
                label = i and len(lines[i - 1].split()) <= 4 and not any(t.lower() in lowered[i - 1] for t in names)
                start = i - 1 if label else i
                best = (score, number, span, " ".join(lines[start : i + max(span, ROW_LINES)]))
    if not best[0]:
        return None
    return {"path": path, "page": best[1], "quote": " ".join(best[3].split()[:QUOTE_WORDS])}


def requirement_for(check: str) -> dict | None:
    entry = OWNER.get(check)
    if entry is None:
        return None
    return {"statement": entry.statement, "source": requirement_source(check), "cites": entry.cites}


def check_evidence(root: Path, finding: dict) -> list[dict]:
    terms = subject_terms(finding["subject"], finding["message"])
    return [hit for path in finding.get("documents", []) if (hit := locate(root, path, terms))][:3]


def topic_of(check: str) -> str:
    return check.split(".", 1)[0]


def mentions(title: str, finding: dict) -> bool:
    lowered = title.lower()
    kind, _, key = finding["subject"].partition(":")
    names = [w for w in key.split("-") if len(w) > 2] if kind in {"person", "lab"} else [key.lower()]
    same_subject = bool(names) and any(name.lower() in lowered for name in names)
    same_topic = any(word in lowered for word in TOPICS.get(topic_of(finding["check"]), ()))
    study_level = kind not in {"person", "lab", "equipment"}
    return same_topic and (same_subject or study_level)


def review(root: Path, issues: list[dict], findings: list[dict], sources: bool = False) -> list[dict]:
    """For each draft issue: is it backed by a current check, does it repeat one, and are its quotes on the page.
    With sources, a check-backed issue also shows the page text its finding rests on, so a misread can be caught."""
    current = {f["check"] for f in findings}
    rows = []
    for index, issue in enumerate(issues):
        notes, status = [], ""
        citations = issue.get("evidence") or []
        found = [find_quote(root, c["path"], c["quote"], c.get("page")) for c in citations]
        if issue.get("check"):
            status = "check_confirmed" if issue["check"] in current else "check_not_current"
            if status == "check_not_current":
                notes.append("No current run_checks finding has this check id. Drop it or remove the check id.")
            elif sources:
                same = [f for f in findings if f["check"] == issue["check"]]
                finding = next((f for f in same if mentions(issue["title"], f)), same[0])
                for hit in check_evidence(root, finding)[:2]:
                    notes.append(f"Source {hit['path']} page {hit['page']}: {hit['quote']}")
                notes.append(SOURCE_NOTE)
        else:
            repeats = [f for f in findings if mentions(issue["title"], f)]
            if repeats:
                status = "possible_repeat"
                notes += [f"Overlaps {f['check']}: {f['message']}" for f in repeats[:3]]
            elif not citations:
                status = "needs_citation"
                notes.append("Give a path, page and verbatim quote, or drop the issue.")
            elif not any(found):
                status = "quote_not_found"
            else:
                status = "cited"
            notes += list(REVIEWER_QUESTIONS)
        for citation, page in zip(citations, found, strict=True):
            if page is None:
                notes.append(f"Quote not found in {citation['path']}: {citation['quote'][:80]!r}")
        rows.append({"index": index, "title": issue["title"], "status": status, "notes": notes})
    return rows


def verified_citations(root: Path, citations: list[dict]) -> list[dict]:
    return [
        {**c, "page": page}
        for c in citations
        if (page := find_quote(root, c.get("path", ""), c.get("quote", ""), c.get("page"))) is not None
    ]


YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def refutes(root: Path, finding: dict, rejection: dict) -> bool:
    """A rejection stands only if its quote is on the cited page and bears on the fact the finding rests on: it names
    the finding's subject (or, for a study-level finding, its topic) and, for a dated finding, shows a date."""
    citation = rejection.get("citation") or {}
    if not verified_citations(root, [citation]):
        return False
    quote = normalize(citation["quote"])
    names, _ = subject_terms(finding["subject"], "")
    if names:
        if not any(name.lower() in quote for name in names):
            return False
    elif finding["subject"] == "study" and not any(w in quote for w in TOPICS.get(topic_of(finding["check"]), ("",))):
        return False
    return not DATE.search(finding["message"]) or bool(YEAR.search(quote))


VERIFIER_SYSTEM = (Path(__file__).parent / "prompts" / "verifier-v1.md").read_text().strip()

VERDICTS = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "keep": {"type": "boolean"},
                    "reason": {"type": "string"},
                    "quote": {"type": ["string", "null"]},
                },
                "required": ["index", "keep", "reason", "quote"],
            },
        }
    },
    "required": ["verdicts"],
}
DOCUMENT_CHARS = 6000


def verifier_prompt(root: Path, issues: list[tuple[int, dict]], findings: list[dict]) -> str:
    paths = sorted({path for _, issue in issues for path in issue.get("documents", [])})
    documents = []
    for path in paths:
        pdf = (root / path).resolve()
        if pdf.is_relative_to(root.resolve()) and pdf.is_file():
            documents.append(f'<document path="{path}">\n{read_pdf(pdf)[:DOCUMENT_CHARS]}\n</document>')
    checks = "\n".join(f"- {f['check']}: {f['message']}" for f in findings)
    proposed = json.dumps([{"index": i, **issue} for i, issue in issues], indent=1)
    return (
        f"<check_findings>\n{checks}\n</check_findings>\n\n<proposed_issues>\n{proposed}\n</proposed_issues>\n\n"
        f"<documents>\n{chr(10).join(documents)}\n</documents>"
    )


def verify_pass(llm, root: Path, issues: list[dict], findings: list[dict]) -> tuple[list[dict], dict]:
    """A separate call keeps or drops each issue without a check id. Check-backed issues pass through."""
    candidates = [(i, issue) for i, issue in enumerate(issues) if not issue.get("check")]
    if not candidates:
        return issues, {"verdicts": [], "dropped": []}
    response = llm.generate(VERIFIER_SYSTEM, verifier_prompt(root, candidates, findings), VERDICTS)
    drop = {v["index"] for v in response.get("verdicts", []) if not v.get("keep", True)}
    kept = [issue for i, issue in enumerate(issues) if i not in drop]
    return kept, {"verdicts": response.get("verdicts", []), "dropped": [issues[i]["title"] for i in sorted(drop)]}

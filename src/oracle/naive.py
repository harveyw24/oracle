"""Baseline: one prompt holding the whole binder text and the same check catalog the rules engine uses."""

from pathlib import Path

from pydantic import BaseModel

from oracle.context import AuditContext
from oracle.extract import read_pdf
from oracle.findings import CHECKS, TIER_MEANING
from oracle.llm import LLM

SYSTEM = """You audit a US clinical-trial site's regulatory binder (eISF) before site activation for an \
interventional drug study. Report what is missing, expired or expiring, and inconsistent, ranked so the items that \
will block activation first come first. Only report problems you can support from the documents."""


class NaiveFinding(BaseModel):
    check: str
    subject: str
    tier: int
    message: str
    evidence: list[str]


class NaiveReport(BaseModel):
    findings: list[NaiveFinding]


def brief(ctx: AuditContext) -> str:
    catalog = "\n".join(f"- {c.id} (P{c.tier.value}): {c.title}" for c in CHECKS.values())
    tiers = "\n".join(f"- P{t.value}: {meaning}" for t, meaning in TIER_MEANING.items())
    return f"""Audit date: {ctx.as_of}. Planned site activation: {ctx.activation_date}.
A record is valid through its expiration date. Treat a record that lapses before activation as expired/overdue; \
one that lapses within {ctx.warning_days} days after activation as expiring soon / due soon.
Sponsor policy: investigator CVs must be signed and dated within {ctx.cv_max_age_months} months of activation; \
GCP certificates without a printed expiration are valid {ctx.gcp_validity_months} months from completion.
Requirements apply only where relevant: Form 1572, Investigator's Brochure and financial disclosures only for IND \
studies; CVs, licenses and financial disclosures for investigators (PI and sub-investigators); GCP and protocol \
training for staff currently on the delegation log; lab certificates and normal ranges for labs on Form 1572 \
section 4; calibration for equipment the protocol requires.

Tiers:
{tiers}

Use exactly these check ids:
{catalog}

Subject format: "study" for study-level checks; "person:<First Last>"; "lab:<laboratory name>"; \
"equipment:<asset id>" (or "equipment:<type>" when a required type has no record at all).
Return every finding with its check id, subject, tier number, a one-sentence message, and evidence file paths, \
ordered by priority."""


def binder_text(binder: Path) -> str:
    return "\n\n".join(
        f"===== FILE: {pdf.relative_to(binder).as_posix()} =====\n{read_pdf(pdf)}"
        for pdf in sorted(binder.rglob("*.pdf"))
    )


def run(llm: LLM, binder: Path, ctx: AuditContext) -> NaiveReport:
    prompt = f"{brief(ctx)}\n\nBINDER CONTENTS\n\n{binder_text(binder)}"
    return NaiveReport.model_validate(llm.generate(SYSTEM, prompt, NaiveReport.model_json_schema()))

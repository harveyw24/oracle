from oracle.binder import Binder
from oracle.checks import equipment, investigators, labs, records, staff, study
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.findings import Finding, rank
from oracle.sponsor import apply_sponsor

DOMAINS = (study, investigators, staff, labs, equipment, records)


def audit(documents: list[Document], ctx: AuditContext) -> list[Finding]:
    ctx = apply_sponsor(documents, ctx)
    binder = Binder(documents)
    merged: dict[tuple[str, str], Finding] = {}
    for domain in DOMAINS:
        for finding in domain.check(binder, ctx):
            key = (finding.check, finding.subject)
            if key in merged:
                merged[key].evidence = sorted({*merged[key].evidence, *finding.evidence})
            else:
                merged[key] = finding
    return rank(list(merged.values()))

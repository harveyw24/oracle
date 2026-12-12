from pydantic import BaseModel

from oracle.context import AuditContext
from oracle.documents import Document
from oracle.findings import Finding
from oracle.graph.contract import Absent
from oracle.graph.engine import verify
from oracle.graph.profiles import TAXONOMY_VERSION, ProfileId, ProfileSelection, select_profile
from oracle.graph.projection import project

LATEST_APPROVAL_CHECKS = {"irb.approval_expired", "irb.approval_expiring_soon"}


class GraphCoverage(BaseModel):
    selection: ProfileSelection
    taxonomy_version: str = TAXONOMY_VERSION
    evaluated_checks: list[str] = []
    deferred_checks: list[str] = []
    issue: str | None = None


def verify_binder(
    documents: list[Document],
    context: AuditContext,
    choice: ProfileId,
    *,
    extraction_complete: bool = True,
) -> tuple[list[Finding], GraphCoverage]:
    selection = select_profile(documents, choice)
    coverage = GraphCoverage(selection=selection)
    if selection.profile is None:
        return [], coverage

    rules = selection.profile.rules
    if not documents:
        coverage.deferred_checks = sorted({rule.check for rule in rules})
        coverage.issue = "No document facts were available for verification."
        return [], coverage

    evaluated = rules
    if not extraction_complete:
        evaluated = tuple(
            rule
            for rule in rules
            if rule.check not in LATEST_APPROVAL_CHECKS
            and not any(isinstance(clause, Absent) for clause in rule.clauses)
        )
        coverage.issue = (
            "Checks for missing evidence and current IRB validity were deferred because PDFs are unreadable."
        )
    checks = {rule.check for rule in evaluated}
    coverage.evaluated_checks = sorted(checks)
    coverage.deferred_checks = sorted({rule.check for rule in rules} - checks)
    return verify(project(documents, context), evaluated), coverage

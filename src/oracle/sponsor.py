"""A sponsor's own documentation requirements, read from the binder, layered over the audit defaults."""

from dataclasses import dataclass

from oracle.context import AuditContext
from oracle.documents import Document, SponsorRequirements


def apply_sponsor(documents: list[Document], ctx: AuditContext) -> AuditContext:
    """Use the parameters of the one sponsor requirements document filed; two that disagree change nothing."""
    found = [d.facts for d in documents if isinstance(d.facts, SponsorRequirements)]
    values = {
        name: {getattr(f, name) for f in found if getattr(f, name)}
        for name in ("cv_max_age_months", "gcp_validity_months")
    }
    return ctx.model_copy(update={name: next(iter(v)) for name, v in values.items() if len(v) == 1})


@dataclass(frozen=True)
class DeviationWindow:
    days: int
    working: bool
    category: str
    from_awareness: bool


def deviation_window(documents: list[Document]) -> DeviationWindow | None:
    """The window a sponsor sets for reporting deviations to the IRB. None when no document states one, or two
    disagree. No default: a window the binder does not state is not invented. A window naming no category covers
    major deviations."""
    windows = {
        DeviationWindow(
            f.deviation_report_days,
            f.deviation_report_day_basis == "working",
            (f.deviation_report_category or "major").strip().lower(),
            f.deviation_report_from != "occurrence",
        )
        for d in documents
        if isinstance(f := d.facts, SponsorRequirements) and f.deviation_report_days
    }
    return next(iter(windows)) if len(windows) == 1 else None


@dataclass(frozen=True)
class CredentialRequirement:
    credential: str
    task: str | None
    months: int


def credential_requirements(documents: list[Document]) -> list[CredentialRequirement]:
    """Credentials a sponsor requires of staff for a task, with their reissue period. A credential two documents give
    different periods for is left out. No default: a credential the binder does not state is not required."""
    periods: dict[tuple[str, str | None], set[int]] = {}
    for d in documents:
        if isinstance(f := d.facts, SponsorRequirements):
            for rule in f.credential_rules:
                if rule.credential and rule.reissue_months:
                    periods.setdefault((rule.credential.strip(), rule.task), set()).add(rule.reissue_months)
    return [CredentialRequirement(c, t, next(iter(m))) for (c, t), m in periods.items() if len(m) == 1]

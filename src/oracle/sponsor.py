"""A sponsor's own documentation requirements, read from the binder, layered over the audit defaults."""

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

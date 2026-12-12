"""Investigator qualification records: CV, medical license, financial disclosure, 1572 listing."""

from collections.abc import Iterator
from datetime import date

from oracle.binder import Binder, Person, person_key
from oracle.context import AuditContext, months_before
from oracle.documents import CurriculumVitae, FinancialDisclosure, MedicalLicense, Role
from oracle.findings import Finding


def check(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    for person in b.investigators:
        yield from _cv(b, ctx, person)
        yield from _license(b, ctx, person)
        yield from _disclosure_and_listing(b, person)


def _cv(b: Binder, ctx: AuditContext, person: Person) -> Iterator[Finding]:
    cvs = [(d, f) for d, f in b.of(CurriculumVitae) if f.person_name and person_key(f.person_name) == person.key]
    if not cvs:
        yield Finding(check="cv.missing", subject=person.subject, message=f"No CV for investigator {person.name}")
        return
    doc, cv = max(cvs, key=lambda pair: (pair[1].signature and pair[1].signature.signed_date) or date.min)
    signed_on = cv.signature.signed_date if cv.signature and cv.signature.signed else None
    if signed_on is None:
        yield Finding(
            check="cv.unsigned",
            subject=person.subject,
            message=f"CV for {person.name} is not signed and dated",
            evidence=[doc.path],
        )
    elif ctx.cv_max_age_months and signed_on < months_before(ctx.activation_date, ctx.cv_max_age_months):
        yield Finding(
            check="cv.stale",
            subject=person.subject,
            message=f"CV for {person.name} dated {signed_on} is older than {ctx.cv_max_age_months} months",
            evidence=[doc.path],
        )


def _license(b: Binder, ctx: AuditContext, person: Person) -> Iterator[Finding]:
    licenses = [(d, f) for d, f in b.of(MedicalLicense) if f.person_name and person_key(f.person_name) == person.key]
    if not licenses:
        yield Finding(
            check="license.missing",
            subject=person.subject,
            message=f"No medical license for investigator {person.name}",
        )
        return
    in_state = [(d, f) for d, f in licenses if not b.site_state or f.state == b.site_state]
    if not in_state:
        states = ", ".join(sorted({f.state or "unknown" for _, f in licenses}))
        yield Finding(
            check="license.state_mismatch",
            subject=person.subject,
            message=f"{person.name} holds a license in {states} but the site is in {b.site_state}",
            evidence=[d.path for d, _ in licenses],
        )
        return
    doc, best = max(in_state, key=lambda pair: pair[1].expiration_date or date.min)
    lapse = ctx.lapse(
        best.expiration_date,
        lapsed="license.expired",
        soon="license.expiring_soon",
        subject=person.subject,
        what=f"Medical license for {person.name}",
        evidence=[doc.path],
    )
    if lapse:
        yield lapse


def _disclosure_and_listing(b: Binder, person: Person) -> Iterator[Finding]:
    if not b.under_ind:
        return
    disclosures = [f for _, f in b.of(FinancialDisclosure) if f.person_name and person_key(f.person_name) == person.key]
    if not disclosures:
        yield Finding(
            check="financial_disclosure.missing",
            subject=person.subject,
            message=f"No financial disclosure for investigator {person.name}",
        )
    if b.form_1572 and Role.SUB_INVESTIGATOR in person.roles and Role.PRINCIPAL_INVESTIGATOR not in person.roles:
        listed = {person_key(name) for name in b.form_1572[1].sub_investigators}
        if person.key not in listed:
            yield Finding(
                check="form1572.subinvestigator_not_listed",
                subject=person.subject,
                message=f"{person.name} is delegated as sub-investigator but not listed in Form 1572 section 6",
                evidence=[b.form_1572[0].path, *([b.delegation_log[0].path] if b.delegation_log else [])],
            )

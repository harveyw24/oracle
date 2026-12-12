"""Protocol, Investigator's Brochure, IRB approval, consent and Form 1572 study-level checks."""

from collections.abc import Iterator
from datetime import date

from oracle.binder import Binder, person_key, protocol_key, same_lab_name, same_site_name, same_version, version_key
from oracle.context import AuditContext
from oracle.documents import (
    ConsentForm,
    InvestigatorBrochure,
    IrbDetermination,
    IrbLetter,
    ProtocolSignaturePage,
)
from oracle.findings import Finding

STUDY = "study"


def check(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    yield from _protocol(b)
    yield from _irb(b, ctx)
    yield from _form_1572(b)
    yield from _pi_identity(b)
    yield from _document_control(b)


def _protocol(b: Binder) -> Iterator[Finding]:
    if not b.protocol:
        yield Finding(check="protocol.missing", subject=STUDY, message="No protocol document found")
        return
    version = b.current_protocol_version
    pages = b.of(ProtocolSignaturePage)
    if not any(same_version(f.protocol_version, version) and f.signature and f.signature.signed for _, f in pages):
        yield Finding(
            check="protocol.signature_missing",
            subject=STUDY,
            message=f"No signed investigator signature page for protocol version {version}",
            evidence=[b.protocol[0].path, *(d.path for d, _ in pages)],
        )
    if b.under_ind and not b.of(InvestigatorBrochure):
        yield Finding(check="ib.missing", subject=STUDY, message="No Investigator's Brochure found")


def _irb(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    letters = b.of(IrbLetter)
    approvals = [(d, f) for d, f in letters if f.determination == IrbDetermination.APPROVED]
    if not approvals:
        others = ", ".join(sorted({str(f.determination) for _, f in letters})) or "none"
        yield Finding(
            check="irb.approval_missing",
            subject=STUDY,
            message=f"No IRB approval letter found (IRB letters present: {others})",
            evidence=[d.path for d, _ in letters],
        )
        return
    approval_paths = [d.path for d, _ in approvals]
    site = b.site.name if b.site else None
    named = [(d, f) for d, f in approvals if f.site_name]
    if site and named and len(named) == len(approvals) and not any(same_site_name(site, f.site_name) for _, f in named):
        yield Finding(
            check="irb.site_mismatch",
            subject=STUDY,
            message=f"IRB approval names {', '.join(sorted({f.site_name for _, f in named}))}; this site is {site}",
            evidence=[d.path for d, _ in named],
        )
    version = b.current_protocol_version
    if version and not any(same_version(f.approved_protocol_version, version) for _, f in approvals):
        approved = ", ".join(sorted({f.approved_protocol_version or "unknown" for _, f in approvals}))
        yield Finding(
            check="irb.protocol_version_not_approved",
            subject=STUDY,
            message=f"Current protocol is version {version}; IRB approved version(s) {approved}",
            evidence=[b.protocol[0].path, *approval_paths],
        )
    consents = b.of(ConsentForm)
    if consents:
        consent_doc, consent = max(consents, key=lambda pair: version_key(pair[1].version))
        approved_consents = [v for _, f in approvals for v in f.approved_consent_versions]
        if not any(same_version(consent.version, v) for v in approved_consents):
            yield Finding(
                check="irb.consent_version_not_approved",
                subject=STUDY,
                message=f"Consent form version {consent.version} is not among IRB-approved versions "
                f"({', '.join(approved_consents) or 'none listed'})",
                evidence=[consent_doc.path, *approval_paths],
            )
    dated = [(d, f) for d, f in approvals if f.expiration_date]
    if not dated:
        return
    latest_doc, latest = max(dated, key=lambda pair: pair[1].approval_date or pair[1].letter_date or date.min)
    lapse = ctx.lapse(
        latest.expiration_date,
        lapsed="irb.approval_expired",
        soon="irb.approval_expiring_soon",
        subject=STUDY,
        what="IRB approval",
        evidence=[latest_doc.path],
    )
    if lapse:
        yield lapse


def _form_1572(b: Binder) -> Iterator[Finding]:
    if not b.under_ind:
        return
    if not b.form_1572:
        yield Finding(check="form1572.missing", subject=STUDY, message="IND study but no Form FDA 1572 found")
        return
    doc, form = b.form_1572
    if not (form.signature and form.signature.signed and form.signature.signed_date):
        yield Finding(
            check="form1572.unsigned",
            subject=STUDY,
            message="Form FDA 1572 is missing the investigator signature or date",
            evidence=[doc.path],
        )
    signer = form.signature.signer if form.signature and form.signature.signed else None
    if signer and form.investigator_name and person_key(signer) != person_key(form.investigator_name):
        yield Finding(
            check="form1572.signer_mismatch",
            subject=STUDY,
            message=f"Form 1572 section 1 names {form.investigator_name} but {signer} signed it",
            evidence=[doc.path],
        )
    if b.protocol and (number := b.protocol[1].protocol_number) and form.protocol_number:
        if protocol_key(number) != protocol_key(form.protocol_number):
            yield Finding(
                check="form1572.protocol_mismatch",
                subject=STUDY,
                message=f"Form 1572 is for protocol {form.protocol_number}; the binder's protocol is {number}",
                evidence=[doc.path, b.protocol[0].path],
            )
    approvals = [(d, f) for d, f in b.of(IrbLetter) if f.determination == IrbDetermination.APPROVED]
    irb_names = {f.irb_name for _, f in approvals if f.irb_name}
    listed = form.irb.name if form.irb else None
    if listed and irb_names and not any(same_lab_name(listed, name) for name in irb_names):
        yield Finding(
            check="form1572.irb_mismatch",
            subject=STUDY,
            message=f"Form 1572 lists IRB '{listed}' but approval is from {', '.join(sorted(irb_names))}",
            evidence=[doc.path, *(d.path for d, _ in approvals)],
        )


def _pi_identity(b: Binder) -> Iterator[Finding]:
    if not b.pi_name:
        return
    pi = person_key(b.pi_name)
    dissent = [(path, name) for path, name in b.pi_claims if person_key(name) != pi]
    if dissent:
        others = "; ".join(f"{name} in {path}" for path, name in dissent)
        yield Finding(
            check="pi.identity_mismatch",
            subject=STUDY,
            message=f"Most records name {b.pi_name} as PI, but: {others}",
            evidence=[path for path, _ in dissent],
        )


def _document_control(b: Binder) -> Iterator[Finding]:
    for subject, kind, path, complete in b.versioned_documents:
        if not complete:
            yield Finding(
                check="document.version_missing",
                subject=subject,
                message=f"The {kind} on file lacks a version or a version date",
                evidence=[path],
            )

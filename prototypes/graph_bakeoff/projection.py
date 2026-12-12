from collections.abc import Iterator
from datetime import date, timedelta

from oracle.binder import Binder, lab_key, person_key, same_address, same_lab_name, version_key
from oracle.context import AuditContext, months_before
from oracle.documents import (
    ConsentForm,
    CurriculumVitae,
    EquipmentCalibration,
    EquipmentInventory,
    FinancialDisclosure,
    GcpCertificate,
    IrbDetermination,
    IrbLetter,
    LabCertificate,
    MedicalLicense,
    Role,
    TrainingLog,
)
from prototypes.graph_bakeoff.contract import Record, fact


def version(raw: str | None) -> str | None:
    key = list(version_key(raw))
    if not key:
        return None
    while len(key) > 1 and key[-1] == 0:
        key.pop()
    return ".".join(map(str, key))


def asset(raw: str | None) -> str:
    return (raw or "").upper().replace(" ", "")


def study_records(binder: Binder) -> Iterator[Record]:
    letters = binder.of(IrbLetter)
    approvals = [(doc, letter) for doc, letter in letters if letter.determination == IrbDetermination.APPROVED]
    yield fact("study", subject="study", ind=binder.under_ind, irb_letters="\n".join(d.path for d, _ in letters))
    if binder.protocol:
        yield fact("protocol", version=version(binder.current_protocol_version), path=binder.protocol[0].path)
    consents = binder.of(ConsentForm)
    if consents:
        doc, consent = max(consents, key=lambda pair: version_key(pair[1].version))
        yield fact("consent", version=version(consent.version) or "", path=doc.path)
    for doc, letter in approvals:
        yield fact("approval", path=doc.path, protocol=version(letter.approved_protocol_version))
        for approved in letter.approved_consent_versions:
            yield fact("consent_approval", version=version(approved), path=doc.path)
    if approvals:
        doc, letter = max(approvals, key=lambda pair: pair[1].approval_date or pair[1].letter_date or date.min)
        yield fact("latest_approval", expires=letter.expiration_date, path=doc.path, subject="study")
    if binder.pi_name:
        yield fact("canonical_pi", person=person_key(binder.pi_name))
    for path, name in binder.pi_claims:
        yield fact("pi_claim", person=person_key(name), path=path)
    if binder.form_1572:
        doc, form = binder.form_1572
        yield fact(
            "form", path=doc.path, signed=bool(form.signature and form.signature.signed and form.signature.signed_date)
        )
        for name in form.sub_investigators:
            yield fact("form_listing", subject=f"person:{person_key(name)}", path=doc.path)
        if form.irb and form.irb.name:
            for approval_doc, approval in approvals:
                if approval.irb_name:
                    yield fact(
                        "irb_identity", agrees=same_lab_name(form.irb.name, approval.irb_name), path=approval_doc.path
                    )


def qualification_records(binder: Binder) -> Iterator[Record]:
    for person in binder.investigators:
        subinvestigator = Role.SUB_INVESTIGATOR in person.roles and Role.PRINCIPAL_INVESTIGATOR not in person.roles
        subject = person.subject
        yield fact("investigator", subject=subject, subinvestigator=subinvestigator)
        cvs = [
            (d, f) for d, f in binder.of(CurriculumVitae) if f.person_name and person_key(f.person_name) == person.key
        ]
        if cvs:
            doc, cv = max(cvs, key=lambda pair: (pair[1].signature and pair[1].signature.signed_date) or date.min)
            signed = cv.signature.signed_date if cv.signature and cv.signature.signed else None
            yield fact("cv", subject=subject, signed=signed, path=doc.path)
        licenses = [
            (d, f) for d, f in binder.of(MedicalLicense) if f.person_name and person_key(f.person_name) == person.key
        ]
        local_licenses = [(d, f) for d, f in licenses if not binder.site_state or f.state == binder.site_state]
        for doc, _ in licenses:
            yield fact("license", subject=subject, path=doc.path)
        if local_licenses:
            doc, license_ = max(local_licenses, key=lambda pair: pair[1].expiration_date or date.min)
            yield fact("local_license", subject=subject, path=doc.path, expires=license_.expiration_date)
        for doc, form in binder.of(FinancialDisclosure):
            if form.person_name and person_key(form.person_name) == person.key:
                yield fact("disclosure", subject=subject, path=doc.path)


def staff_records(binder: Binder, ctx: AuditContext) -> Iterator[Record]:
    if not binder.delegation_log:
        return
    path = binder.delegation_log[0].path
    yield fact("delegation_log", path=path)
    for entry in binder.delegated(ctx.activation_date):
        key = person_key(entry.name)
        subject = f"person:{key}"
        yield fact("delegate", subject=subject, authorized=bool(entry.pi_authorized), start=entry.start_date, path=path)
        certs = []
        for doc, cert in binder.of(GcpCertificate):
            if cert.person_name and person_key(cert.person_name) == key:
                expiration = cert.expiration_date
                if expiration is None and cert.completion_date and ctx.gcp_validity_months:
                    expiration = months_before(cert.completion_date, -ctx.gcp_validity_months)
                certs.append((doc.path, expiration))
        if certs:
            cert_path, expiration = max(certs, key=lambda pair: pair[1] or date.min)
            yield fact("gcp", subject=subject, expires=expiration, path=cert_path)
        for doc, log in binder.of(TrainingLog):
            for row in log.entries:
                if row.name and person_key(row.name) == key:
                    yield fact(
                        "training",
                        subject=subject,
                        version=version(row.protocol_version),
                        trained=row.training_date,
                        path=doc.path,
                    )


def credential_records(binder: Binder) -> Iterator[Record]:
    if binder.form_1572:
        doc, form = binder.form_1572
        for lab in form.laboratories:
            if not lab.name:
                continue
            subject = f"lab:{lab_key(lab.name)}"
            yield fact("listed_lab", subject=subject, path=doc.path)
            for cert_doc, cert in binder.of(LabCertificate):
                if not cert.laboratory:
                    continue
                name = same_lab_name(lab.name, cert.laboratory.name)
                address = same_address(lab.address, cert.laboratory.address)
                if name or address:
                    yield fact("lab_candidate", subject=subject, path=cert_doc.path)
                if name and address:
                    yield fact("lab_certificate", subject=subject, expires=cert.expiration_date, path=cert_doc.path)
    if binder.protocol:
        doc, protocol = binder.protocol
        for kind in protocol.required_equipment:
            yield fact("required_equipment", equipment=str(kind), subject=f"equipment:{kind}", path=doc.path)
    for doc, calibration in binder.of(EquipmentCalibration):
        identifier = asset(calibration.asset_id)
        if calibration.kind:
            yield fact(
                "calibration",
                equipment=str(calibration.kind),
                asset=identifier,
                subject=f"equipment:{identifier}",
                expires=calibration.next_due_date,
                path=doc.path,
            )
    for doc, inventory in binder.of(EquipmentInventory):
        for item in inventory.items:
            if item.asset_id:
                yield fact("inventory", asset=asset(item.asset_id), path=doc.path)


def project(documents, ctx: AuditContext) -> list[Record]:
    binder = Binder(documents)
    cutoff = months_before(ctx.activation_date, ctx.cv_max_age_months) if ctx.cv_max_age_months else None
    return [
        fact(
            "dates",
            activation=ctx.activation_date,
            warning=ctx.activation_date + timedelta(days=ctx.warning_days),
            cv_cutoff=cutoff,
        ),
        *study_records(binder),
        *qualification_records(binder),
        *staff_records(binder, ctx),
        *credential_records(binder),
    ]

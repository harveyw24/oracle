from collections.abc import Iterator
from datetime import date, timedelta

from oracle.binder import (
    Binder,
    credential_gaps,
    known_people,
    lab_key,
    late_deviation_reports,
    ledger_break,
    person_key,
    protocol_key,
    receipt_gap,
    roster_gaps,
    same_address,
    same_lab_name,
    same_site_name,
    sponsor_task_roles,
    system_duties,
    tasks_outside_sponsor_matrix,
    undelegated_entries,
    version_key,
)
from oracle.clia import ranges_gaps, waiver_gaps
from oracle.context import AuditContext, months_before
from oracle.documents import (
    INVESTIGATOR_ROLES,
    INVESTIGATOR_TASKS,
    ActivityLog,
    ConsentForm,
    CurriculumVitae,
    DelegationTaskMatrix,
    DeviationLog,
    Document,
    EquipmentCalibration,
    EquipmentInventory,
    FinancialDisclosure,
    GcpCertificate,
    InvestigatorBrochure,
    IpAccountabilityLog,
    IpLabel,
    IrbCorrespondenceLog,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    ProtocolSignaturePage,
    Role,
    ShipmentRecord,
    SystemTrainingLog,
    TrainingLog,
    UnblindingProcedure,
)
from oracle.graph.contract import Record, fact
from oracle.sponsor import apply_sponsor, credential_requirements, deviation_window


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
    yield fact(
        "study",
        site_state=binder.site_state,
        irb_letters=tuple(doc.path for doc, _ in letters),
        irb_determinations=", ".join(sorted({str(letter.determination) for _, letter in letters})) or "none",
    )
    if binder.protocol:
        doc, protocol = binder.protocol
        yield fact(
            "protocol",
            version=version(protocol.version) or "",
            version_label=protocol.version or "unknown",
            version_recorded=bool(protocol.version),
            number=protocol_key(protocol.protocol_number) or None,
            number_label=protocol.protocol_number,
            path=doc.path,
            signature_pages=tuple(binder.paths(ProtocolSignaturePage)),
        )
    for doc, page in binder.of(ProtocolSignaturePage):
        yield fact(
            "protocol_signature",
            version=version(page.protocol_version),
            signed=bool(page.signature and page.signature.signed),
            path=doc.path,
        )
    for doc, _ in binder.of(InvestigatorBrochure):
        yield fact("ib", path=doc.path)
    consents = binder.of(ConsentForm)
    if consents:
        doc, consent = max(consents, key=lambda pair: version_key(pair[1].version))
        yield fact(
            "consent", version=version(consent.version) or "", version_label=consent.version or "unknown", path=doc.path
        )
    for doc, letter in approvals:
        yield fact("approval", path=doc.path, protocol=version(letter.approved_protocol_version))
        if binder.site and binder.site.name:
            status = (
                "unnamed"
                if not letter.site_name
                else "agrees"
                if same_site_name(binder.site.name, letter.site_name)
                else "differs"
            )
            yield fact(
                "approval_site", status=status, site=binder.site.name, claimed_site=letter.site_name, path=doc.path
            )
        for approved in letter.approved_consent_versions:
            yield fact("consent_approval", version=version(approved), path=doc.path)
    for approved in sorted(
        {letter.approved_protocol_version for _, letter in approvals if letter.approved_protocol_version}
    ):
        if amendment := binder.amendment_approval(approved):
            yield fact("protocol_approval", version=version(approved), approved_on=amendment[1], path=amendment[0].path)
    for subject, kind, path, complete in binder.versioned_documents:
        yield fact("versioned_document", subject=subject, document=kind, complete=complete, path=path)
    if approvals:
        yield fact(
            "approval_set",
            paths=tuple(doc.path for doc, _ in approvals),
            protocol_versions=", ".join(
                sorted({letter.approved_protocol_version or "unknown" for _, letter in approvals})
            ),
            consent_versions=", ".join(v for _, letter in approvals for v in letter.approved_consent_versions)
            or "none listed",
            irb_names=", ".join(sorted({letter.irb_name for _, letter in approvals if letter.irb_name})),
        )
        # Amendments do not restart the approval period; only initial and continuing reviews set it.
        periods = [pair for pair in approvals if pair[1].review != IrbReview.AMENDMENT] or approvals
        doc, letter = max(periods, key=lambda pair: pair[1].approval_date or pair[1].letter_date or date.min)
        yield fact("latest_approval", expires=letter.expiration_date, path=doc.path, subject="study")
    if binder.pi_name:
        yield fact("canonical_pi", person=person_key(binder.pi_name), name=binder.pi_name)
    for path, name in binder.pi_claims:
        yield fact("pi_claim", person=person_key(name), name=name, path=path)
    if binder.form_1572:
        doc, form = binder.form_1572
        listed_irb = form.irb.name if form.irb else None
        yield fact(
            "form",
            path=doc.path,
            signed=bool(form.signature and form.signature.signed and form.signature.signed_date),
            irb_name=listed_irb,
            investigator=person_key(form.investigator_name or "") or None,
            investigator_name=form.investigator_name,
            signer=person_key(form.signature.signer or "") or None
            if form.signature and form.signature.signed
            else None,
            signer_name=form.signature.signer if form.signature and form.signature.signed else None,
            protocol_number=protocol_key(form.protocol_number) or None,
            protocol_label=form.protocol_number,
        )
        for name in form.sub_investigators:
            yield fact("form_listing", subject=f"person:{person_key(name)}", path=doc.path)
        if listed_irb:
            for approval_doc, approval in approvals:
                if approval.irb_name:
                    yield fact(
                        "irb_identity", agrees=same_lab_name(listed_irb, approval.irb_name), path=approval_doc.path
                    )


def qualification_records(binder: Binder) -> Iterator[Record]:
    delegation_paths = (binder.delegation_log[0].path,) if binder.delegation_log else ()
    for person in binder.investigators:
        subinvestigator = Role.SUB_INVESTIGATOR in person.roles and Role.PRINCIPAL_INVESTIGATOR not in person.roles
        subject = person.subject
        yield fact(
            "investigator",
            subject=subject,
            name=person.name,
            subinvestigator=subinvestigator,
            delegation=delegation_paths,
        )
        cvs = [
            (d, cv)
            for d, cv in binder.of(CurriculumVitae)
            if cv.person_name and person_key(cv.person_name) == person.key
        ]
        if cvs:
            doc, cv = max(cvs, key=lambda pair: (pair[1].signature and pair[1].signature.signed_date) or date.min)
            signed_on = cv.signature.signed_date if cv.signature and cv.signature.signed else None
            yield fact(
                "cv",
                subject=subject,
                name=person.name,
                signed_on=signed_on,
                signed=signed_on is not None,
                path=doc.path,
            )
        licenses = [
            (d, license_)
            for d, license_ in binder.of(MedicalLicense)
            if license_.person_name and person_key(license_.person_name) == person.key
        ]
        if licenses:
            yield fact(
                "license",
                subject=subject,
                name=person.name,
                states=", ".join(sorted({license_.state or "unknown" for _, license_ in licenses})),
                paths=tuple(doc.path for doc, _ in licenses),
            )
        local_licenses = [
            (d, license_) for d, license_ in licenses if not binder.site_state or license_.state == binder.site_state
        ]
        if local_licenses:
            doc, license_ = max(local_licenses, key=lambda pair: pair[1].expiration_date or date.min)
            yield fact(
                "local_license", subject=subject, name=person.name, path=doc.path, expires=license_.expiration_date
            )
        for doc, form in binder.of(FinancialDisclosure):
            if form.person_name and person_key(form.person_name) == person.key:
                yield fact("disclosure", subject=subject, path=doc.path)


def staff_records(binder: Binder, ctx: AuditContext) -> Iterator[Record]:
    for subject, known, claimed, path in binder.name_conflicts:
        yield fact("name_conflict", subject=subject, name=known, claimed_name=claimed, path=path)
    if not binder.delegation_log:
        return
    path = binder.delegation_log[0].path
    yield fact("delegation_log", path=path)
    for entry in binder.delegated(ctx.activation_date):
        key = person_key(entry.name)
        subject = f"person:{key}"
        yield fact(
            "delegate",
            subject=subject,
            name=entry.name,
            authorized=bool(entry.pi_authorized),
            pending=ctx.authorization_pending(entry.start_date),
            authorized_on=entry.pi_authorized_on if entry.pi_authorized else None,
            start=entry.start_date,
            investigator=entry.role in INVESTIGATOR_ROLES,
            role=entry.role,
            path=path,
        )
        if reserved := sorted(INVESTIGATOR_TASKS & set(entry.tasks)):
            yield fact("investigator_tasks", subject=subject, tasks=", ".join(reserved))
        certs = []
        for doc, cert in binder.of(GcpCertificate):
            if cert.person_name and person_key(cert.person_name) == key:
                expiration = cert.expiration_date
                if expiration is None and cert.completion_date and ctx.gcp_validity_months:
                    expiration = months_before(cert.completion_date, -ctx.gcp_validity_months)
                certs.append((doc.path, expiration))
        if certs:
            cert_path, expiration = max(certs, key=lambda pair: pair[1] or date.min)
            yield fact("gcp", subject=subject, name=entry.name, expires=expiration, path=cert_path)
        records = [
            (doc.path, row)
            for doc, log in binder.of(TrainingLog)
            for row in log.entries
            if row.name and person_key(row.name) == key
        ]
        if records:
            yield fact(
                "training_history",
                subject=subject,
                paths=tuple(sorted({path for path, _ in records})),
                versions=", ".join(sorted({row.protocol_version or "unknown" for _, row in records})),
                first_trained=min((row.training_date for _, row in records if row.training_date), default=None),
            )
        for training_path, row in records:
            yield fact(
                "training",
                subject=subject,
                version=version(row.protocol_version),
                trained_on=row.training_date,
                path=training_path,
            )


def laboratory_records(binder: Binder) -> Iterator[Record]:
    if binder.protocol and (central := binder.protocol[1].central_laboratory):
        yield fact("protocol_lab", subject=f"lab:{lab_key(central)}", name=central, path=binder.protocol[0].path)
    certificates = [(d, cert) for d, cert in binder.of(LabCertificate) if cert.laboratory]
    ranges = binder.of(LabNormalRanges)
    for index, (source, lab) in enumerate(binder.labs):
        subject = f"lab:{lab_key(lab.name)}"
        yield fact("listed_lab", lab=index, subject=subject, name=lab.name, path=source)
        by_name = [(d, cert) for d, cert in certificates if same_lab_name(lab.name, cert.laboratory.name)]
        by_address = [(d, cert) for d, cert in certificates if same_address(lab.address, cert.laboratory.address)]
        candidates = by_name or by_address
        if candidates:
            yield fact(
                "lab_candidate",
                lab=index,
                paths=tuple(d.path for d, _ in candidates),
                name=candidates[0][1].laboratory.name or "an unnamed laboratory",
                mismatch="address" if by_name else "name",
            )
        confirmed = by_name if lab.address is None else [pair for pair in by_name if pair in by_address]
        for cert_doc, cert in confirmed:
            yield fact(
                "lab_certificate",
                lab=index,
                subject=subject,
                name=lab.name,
                certifier=cert.certifier or "Lab",
                expires=cert.expiration_date,
                path=cert_doc.path,
            )
        for ranges_doc, record in ranges:
            if same_lab_name(lab.name, record.laboratory_name):
                yield fact("lab_normal_ranges", lab=index, path=ranges_doc.path)
    for check_fact, gaps in (("lab_ranges_gap", ranges_gaps(binder)), ("lab_waiver_gap", waiver_gaps(binder))):
        for gap in gaps:
            yield fact(
                check_fact,
                subject=f"lab:{lab_key(gap.lab_name)}",
                name=gap.lab_name,
                tests=", ".join(gap.tests),
                path=gap.path,
            )
    known = [lab.name for _, lab in binder.labs] + [cert.laboratory.name for _, cert in certificates]
    if binder.protocol and binder.protocol[1].central_laboratory:
        known.append(binder.protocol[1].central_laboratory)
    for ranges_doc, record in ranges:
        if record.laboratory_name and not any(same_lab_name(record.laboratory_name, other) for other in known):
            yield fact(
                "unknown_lab_ranges",
                subject=f"lab:{lab_key(record.laboratory_name)}",
                name=record.laboratory_name,
                path=ranges_doc.path,
            )


def equipment_records(binder: Binder) -> Iterator[Record]:
    if binder.protocol:
        doc, protocol = binder.protocol
        for kind in protocol.required_equipment:
            yield fact("required_equipment", equipment=str(kind), subject=f"equipment:{kind}", path=doc.path)
    latest: dict[str, tuple] = {}
    for doc, calibration in binder.of(EquipmentCalibration):
        held = latest.get(asset(calibration.asset_id))
        if held is None or (calibration.calibration_date or date.min) > (held[1].calibration_date or date.min):
            latest[asset(calibration.asset_id)] = (doc, calibration)
    for doc, calibration in latest.values():
        identifier = asset(calibration.asset_id)
        if calibration.kind:
            yield fact(
                "calibration",
                equipment=str(calibration.kind),
                asset=identifier,
                asset_label=calibration.asset_id or "unknown",
                subject=f"equipment:{identifier}",
                expires=calibration.next_due_date,
                path=doc.path,
            )
    inventories = binder.of(EquipmentInventory)
    items = [
        (doc.path, asset(item.asset_id)) for doc, inventory in inventories for item in inventory.items if item.asset_id
    ]
    if items:
        yield fact("inventory", paths=tuple(doc.path for doc, _ in inventories))
    for path, identifier in items:
        yield fact("inventory_asset", asset=identifier, path=path)


def start_up_records(binder: Binder, ctx: AuditContext) -> Iterator[Record]:
    if binder.start_up_file:
        yield fact("start_up_file")
    if binder.roster and (gaps := roster_gaps(binder.roster[1].members)):
        yield fact("roster_gap", path=binder.roster[0].path, gaps="; ".join(gaps))
    for doc, _ in binder.advertisements:
        yield fact("advertisement_gap", path=doc.path)
    for doc, agreement in binder.agreements:
        signers = (agreement.institution_signature, agreement.counterparty_signature)
        yield fact("cta", path=doc.path, executed=all(s is not None and s.signed for s in signers))
    if binder.blinded:
        yield fact("blinded_study", path=binder.protocol[0].path)
    for doc, _ in binder.of(UnblindingProcedure):
        yield fact("unblinding_procedure", path=doc.path)
    for entry in binder.delegated(ctx.activation_date):
        key = person_key(entry.name)
        for system in system_duties(entry.tasks):
            yield fact("system_duty", subject=f"person:{key}", name=entry.name, system=system)
    for doc, log in binder.of(SystemTrainingLog):
        for row in log.entries:
            if row.name and row.system:
                yield fact(
                    "system_training",
                    subject=f"person:{person_key(row.name)}",
                    name=row.name,
                    system=row.system,
                    trained_on=row.training_date,
                    access=row.access_granted_date,
                    path=doc.path,
                )
    for doc, label in binder.of(IpLabel):
        yield fact("ip_label", path=doc.path, caution=bool(label.caution_statement))


def sponsor_matrix_records(binder: Binder, ctx: AuditContext) -> Iterator[Record]:
    matrices = binder.of(DelegationTaskMatrix)
    allowed = sponsor_task_roles([matrix for _, matrix in matrices])
    if not allowed or not binder.delegation_log:
        return
    for entry in binder.delegated(ctx.activation_date):
        if codes := tasks_outside_sponsor_matrix(entry, allowed):
            yield fact(
                "sponsor_task_violation",
                subject=f"person:{person_key(entry.name)}",
                name=entry.name,
                role=entry.role,
                tasks=", ".join(codes),
                path=binder.delegation_log[0].path,
                matrix=matrices[0][0].path,
            )


def accountability_records(binder: Binder) -> Iterator[Record]:
    shipments = [shipment for _, shipment in binder.of(ShipmentRecord)]
    for doc, log in binder.of(IpAccountabilityLog):
        if broken := ledger_break(log):
            yield fact("ledger_break", path=doc.path, on=broken.on, recorded=broken.recorded, expected=broken.expected)
        if gap := receipt_gap(log, shipments):
            yield fact("receipt_gap", path=doc.path, recorded=gap[0], shipped=gap[1])


def deviation_records(binder: Binder, ctx: AuditContext) -> Iterator[Record]:
    window = deviation_window(binder.documents)
    logs = binder.of(DeviationLog)
    if not window or not logs:
        return
    correspondence = binder.of(IrbCorrespondenceLog)
    for late in late_deviation_reports([log for _, log in logs], [log for _, log in correspondence], window, ctx.as_of):
        yield fact(
            "late_deviation_report",
            subject=f"deviation:{late.reference}",
            reference=late.reference,
            message=late.message,
            path=logs[0][0].path,
            related=(correspondence[0][0] if correspondence else logs[0][0]).path,
        )


def credential_records(binder: Binder, ctx: AuditContext) -> Iterator[Record]:
    if not binder.delegation_log:
        return
    for gap in credential_gaps(binder.documents, credential_requirements(binder.documents), ctx.activation_date):
        yield fact(
            "task_credential_gap",
            subject=f"person:{gap.key}",
            message=gap.message,
            path=binder.delegation_log[0].path,
            related=gap.path or binder.delegation_log[0].path,
        )


def activity_log_records(binder: Binder) -> Iterator[Record]:
    logs = binder.of(ActivityLog)
    if not logs or not binder.delegation_log:
        return
    matrices = [matrix for _, matrix in binder.of(DelegationTaskMatrix)]
    for found in undelegated_entries(logs, binder.delegation_log[1], matrices, known_people(binder.documents)):
        yield fact(
            "undelegated_log_entry",
            subject=f"person:{found.key}",
            message=found.message,
            on=found.first,
            path=found.log_path,
            related=binder.delegation_log[0].path,
        )


def project(documents: list[Document], ctx: AuditContext) -> list[Record]:
    ctx = apply_sponsor(documents, ctx)
    binder = Binder(documents)
    cutoff = months_before(ctx.activation_date, ctx.cv_max_age_months) if ctx.cv_max_age_months else None
    return [
        fact(
            "dates",
            activation=ctx.activation_date,
            warning=ctx.activation_date + timedelta(days=ctx.warning_days),
            warning_days=ctx.warning_days,
            cv_cutoff=cutoff,
            cv_months=ctx.cv_max_age_months,
        ),
        *study_records(binder),
        *qualification_records(binder),
        *staff_records(binder, ctx),
        *laboratory_records(binder),
        *equipment_records(binder),
        *start_up_records(binder, ctx),
        *sponsor_matrix_records(binder, ctx),
        *accountability_records(binder),
        *deviation_records(binder, ctx),
        *credential_records(binder, ctx),
        *activity_log_records(binder),
    ]

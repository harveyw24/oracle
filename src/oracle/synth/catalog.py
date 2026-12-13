"""Expected findings derived from the manifest, independently of the audit checks.

Facts come from the manifest. Documents are consulted only for what the record layer can break: whether a
required record exists, whether it is signed, and whether it contradicts the manifest. If these findings
disagree with `oracle.checks.audit` on the truth documents, either a check or a defect declaration is wrong.
"""

from datetime import date

from oracle.binder import (
    lab_key,
    names_conflict,
    person_key,
    protocol_key,
    same_lab_name,
    same_site_name,
    version_key,
    version_text,
)
from oracle.clia import NONWAIVED
from oracle.clia import key as clia_key
from oracle.context import AuditContext, months_before
from oracle.documents import (
    INVESTIGATOR_TASKS,
    SYSTEM_TASKS,
    Advertisement,
    Agreement,
    ConsentForm,
    CurriculumVitae,
    DelegationLog,
    Document,
    EquipmentCalibration,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    InvestigatorBrochure,
    IpLabel,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    IrbRoster,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    Protocol,
    ProtocolSignaturePage,
    Role,
    SystemTrainingLog,
    TrainingLog,
    UnblindingProcedure,
)
from oracle.synth.world import Person, World

STUDY = "study"
Key = tuple[str, str]


def who(p: Person) -> str:
    return f"person:{person_key(p.name)}"


def expected_findings(world: World, documents: list[Document], ctx: AuditContext) -> set[Key]:
    w = world
    ctx = ctx.model_copy(update=w.sponsor_policy or {})
    found: set[Key] = set()
    facts = [d.facts for d in documents]

    def of[T](model: type[T]) -> list[T]:
        return [f for f in facts if isinstance(f, model)]

    def named[T](model: type[T], p: Person, field: str = "person_name") -> list[T]:
        return [f for f in of(model) if getattr(f, field) and person_key(getattr(f, field)) == person_key(p.name)]

    def flag(check: str, subject: str = STUDY) -> None:
        found.add((check, subject))

    def lapse(expires: date | None, lapsed: str, soon: str, subject: str) -> None:
        if finding := ctx.lapse(expires, lapsed=lapsed, soon=soon, subject=subject, what="", evidence=[]):
            flag(finding.check, subject)

    current_protocol, current_consent = w.protocol_versions[-1][0], w.consent_versions[-1][0]
    ind = w.ind_number is not None

    if not of(IrbLetter):
        flag("irb.approval_missing")
    else:
        if not any(a.approved and a.protocol_version == current_protocol for a in w.approvals):
            flag("irb.protocol_version_not_approved")
        if w.consent_stamp(current_consent) is None:
            flag("irb.consent_version_not_approved")
        approved = [f for f in of(IrbLetter) if f.determination == IrbDetermination.APPROVED]
        if (
            approved
            and all(f.site_name for f in approved)
            and not any(same_site_name(w.site_name, f.site_name) for f in approved)
        ):
            flag("irb.site_mismatch")
        lapse(
            max((a.expires for a in w.approvals if a.approved and a.expires), default=None),
            "irb.approval_expired",
            "irb.approval_expiring_soon",
            STUDY,
        )
    if not of(Protocol):
        flag("protocol.missing")
    signed_pages = {f.protocol_version for f in of(ProtocolSignaturePage) if f.signature.signed}
    if current_protocol not in w.protocol_signed or current_protocol not in signed_pages:
        flag("protocol.signature_missing")

    investigators = [p for p in w.people if p.role in (Role.PRINCIPAL_INVESTIGATOR, Role.SUB_INVESTIGATOR)]
    if ind:
        if not of(InvestigatorBrochure):
            flag("ib.missing")
        forms = of(Form1572)
        if not forms:
            flag("form1572.missing")
        else:
            form = next((f for f in forms if f.signature.signed), forms[0])
            if not form.signature.signed:
                flag("form1572.unsigned")
            claims = [form.investigator_name] + [f.investigator_name for f in of(ProtocolSignaturePage)]
            claims += [f.investigator_name for f in of(IrbLetter)]
            if len({person_key(name) for name in claims if name}) > 1:
                flag("pi.identity_mismatch")
            listed = {person_key(n) for n in form.sub_investigators}
            for p in investigators:
                if p.role == Role.SUB_INVESTIGATOR and person_key(p.name) not in listed:
                    flag("form1572.subinvestigator_not_listed", who(p))
            listed_labs = {lab_key(site.name) for site in form.laboratories}
            for lab in w.labs:
                if lab_key(lab.name) not in listed_labs:
                    flag("form1572.lab_not_listed", f"lab:{lab_key(lab.name)}")
            if form.irb and lab_key(form.irb.name) != lab_key(w.irb_name):
                flag("form1572.irb_mismatch")
            if form.signature.signed and form.signature.signer and form.investigator_name:
                if person_key(form.signature.signer) != person_key(form.investigator_name):
                    flag("form1572.signer_mismatch")
            if form.protocol_number and protocol_key(form.protocol_number) != protocol_key(w.protocol_number):
                flag("form1572.protocol_mismatch")

    for p in investigators:
        cvs = named(CurriculumVitae, p)
        if not cvs:
            flag("cv.missing", who(p))
        elif not any(cv.signature.signed for cv in cvs):
            flag("cv.unsigned", who(p))
        elif p.cv_signed < months_before(ctx.activation_date, ctx.cv_max_age_months):
            flag("cv.stale", who(p))
        if not named(MedicalLicense, p):
            flag("license.missing", who(p))
        elif p.license_state != w.site_address.state:
            flag("license.state_mismatch", who(p))
        else:
            lapse(p.license_expires, "license.expired", "license.expiring_soon", who(p))
        if ind and not named(FinancialDisclosure, p):
            flag("financial_disclosure.missing", who(p))

    if not of(DelegationLog):
        flag("delegation.log_missing")
    else:
        trained_rows = {person_key(row.name) for log in of(TrainingLog) for row in log.entries}
        for p in w.people:
            if p.delegation_end and p.delegation_end < ctx.activation_date:
                continue
            if p.pi_authorized_on is None:
                pending = ctx.authorization_pending(p.delegation_start)
                flag(
                    "delegation.pi_authorization_pending" if pending else "delegation.pi_authorization_missing", who(p)
                )
            elif p.delegation_start < p.pi_authorized_on:
                flag("delegation.authorized_after_start", who(p))
            if p.role not in (Role.PRINCIPAL_INVESTIGATOR, Role.SUB_INVESTIGATOR) and INVESTIGATOR_TASKS & set(p.tasks):
                flag("delegation.task_outside_role", who(p))
            if not named(GcpCertificate, p):
                flag("training.gcp_missing", who(p))
            else:
                valid_until = p.gcp_expires or months_before(p.gcp_completed, -ctx.gcp_validity_months)
                lapse(valid_until, "training.gcp_expired", "training.gcp_expiring_soon", who(p))
            if not p.trainings or person_key(p.name) not in trained_rows:
                flag("training.protocol_missing", who(p))
                continue
            if not any(version == current_protocol for version, _ in p.trainings):
                flag("training.protocol_version_outdated", who(p))
            if min(day for _, day in p.trainings) > p.delegation_start:
                flag("training.after_delegation_start", who(p))
            for version, day in p.trainings:
                approvals = sorted(
                    (a.letter_date, a.review) for a in w.approvals if a.approved and a.protocol_version == version
                )
                if approvals and approvals[0][1] == IrbReview.AMENDMENT and day < approvals[0][0]:
                    flag("training.before_irb_approval", who(p))
                    break

    for f in of(LabNormalRanges):
        if f.laboratory_name and not any(same_lab_name(f.laboratory_name, lab.name) for lab in w.labs):
            flag("lab.normal_ranges_wrong_lab", f"lab:{lab_key(f.laboratory_name)}")

    claimed = [
        f.person_name
        for model in (CurriculumVitae, MedicalLicense, GcpCertificate, FinancialDisclosure)
        for f in of(model)
    ]
    claimed += [row.name for log in of(TrainingLog) for row in log.entries]
    people = {person_key(p.name) for p in w.people}
    for name in claimed:
        if name and person_key(name) not in people:
            for p in w.people:
                if names_conflict(p.name, name):
                    flag("identity.staff_name_mismatch", who(p))

    for kind, docs in (
        ("protocol", [(f.version, f.version_date) for f in of(Protocol)]),
        ("consent", [(f.version, f.version_date) for f in of(ConsentForm)]),
        ("ib", [(f.edition, f.edition_date) for f in of(InvestigatorBrochure)]),
    ):
        for version, day in docs:
            if not (version_key(version) and day):
                flag("document.version_missing", f"document:{kind}-{version_text(version)}")

    for lab in w.labs:
        subject = f"lab:{lab_key(lab.name)}"
        certs = [f for f in of(LabCertificate) if lab_key(f.laboratory.name) == lab_key(lab.name)]
        if not certs:
            flag("lab.certificate_missing", subject)
        else:
            # Only a 1572 prints the lab's own address, so without one a moved certificate is not observable.
            if w.ind_number and any(cert.laboratory.address != lab.address for cert in certs):
                flag("lab.identity_mismatch", subject)
            lapse(lab.clia_expires, "lab.certificate_expired", "lab.certificate_expiring_soon", subject)
        sheets = [f for f in of(LabNormalRanges) if lab_key(f.laboratory_name) == lab_key(lab.name)]
        if not sheets:
            flag("lab.normal_ranges_missing", subject)
        else:
            covered = {clia_key(a) for f in sheets for a in f.analytes}
            central = lab is w.labs[1]
            wanted = w.protocol_tests["central" if central else "local"] if lab in w.labs[:2] else []
            if any(clia_key(t) not in covered for t in wanted):
                flag("lab.normal_ranges_incomplete", subject)
            if (
                certs
                and all(c.certificate_type == "waiver" for c in certs if c.certifier == "CLIA")
                and any(c.certifier == "CLIA" for c in certs)
                and covered & NONWAIVED & {clia_key(t) for t in sum(w.protocol_tests.values(), [])}
            ):
                flag("lab.certificate_type_insufficient", subject)

    inventoried = {a.asset_id for a in w.assets}
    calibrations = of(EquipmentCalibration)
    for asset in w.assets:
        if not [c for c in calibrations if c.kind == asset.kind]:
            flag("equipment.calibration_missing", f"equipment:{asset.kind}")
        elif asset.asset_id in {c.asset_id for c in calibrations}:
            lapse(
                asset.next_due,
                "equipment.calibration_overdue",
                "equipment.calibration_due_soon",
                f"equipment:{asset.asset_id}",
            )
    for cal in calibrations:
        if cal.asset_id not in inventoried:
            flag("equipment.id_mismatch", f"equipment:{cal.asset_id}")

    if w.records:
        rosters = sorted(of(IrbRoster), key=lambda f: f.effective_date)
        if rosters:
            voting = [m for m in rosters[-1].members if m.voting is not False]
            if (
                len(voting) < 5
                or not any(m.scientific is True for m in voting)
                or not any(m.scientific is False for m in voting)
                or not any(m.affiliated is False for m in voting)
            ):
                flag("irb.composition_invalid")
        if any(not f.irb_approval_stamp_date or f.irb_approval_stamp_date < f.version_date for f in of(Advertisement)):
            flag("advertisement.not_irb_approved")
        ctas = [f for f in of(Agreement) if f.kind == "clinical_trial_agreement"]
        if not ctas:
            flag("agreement.cta_missing")
        elif not any(f.institution_signature.signed and f.counterparty_signature.signed for f in ctas):
            flag("agreement.cta_not_executed")
        if "blind" in w.title.lower() and not of(UnblindingProcedure):
            flag("blinding.emergency_procedure_missing")
        rows = [row for log in of(SystemTrainingLog) for row in log.entries]
        for p in w.people:
            if p.delegation_end and p.delegation_end < ctx.activation_date:
                continue
            for system, codes in SYSTEM_TASKS.items():
                if not set(codes) & set(p.tasks):
                    continue
                mine = [r for r in rows if r.system == system and person_key(r.name) == person_key(p.name)]
                if not mine:
                    flag("training.system_missing", who(p))
                elif any(r.access_granted_date < r.training_date for r in mine):
                    flag("training.system_after_access", who(p))
        if ind and any(not f.caution_statement for f in of(IpLabel)):
            flag("ip_label.caution_statement_missing")
    return found

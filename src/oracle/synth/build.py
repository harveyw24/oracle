"""Derive the clean set of binder documents (as ground-truth facts) from a world."""

import random
from datetime import timedelta

from oracle.documents import (
    SYSTEM_TASKS,
    Advertisement,
    Agreement,
    CertificateOfAnalysis,
    ConsentForm,
    CurriculumVitae,
    DataToolSample,
    DelegationEntry,
    DelegationLog,
    Document,
    EquipmentCalibration,
    EquipmentInventory,
    EquipmentKind,
    FinancialArrangement,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    IndAcknowledgment,
    InsuranceStatement,
    InventoryItem,
    InvestigatorBrochure,
    IpHandlingInstructions,
    IpLabel,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    IrbRoster,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    MonitoringReport,
    NamedSite,
    Other,
    ParticipantMaterial,
    Protocol,
    ProtocolSignaturePage,
    Role,
    ShipmentLine,
    ShipmentRecord,
    Signature,
    SponsorRequirements,
    SystemManual,
    SystemTrainingEntry,
    SystemTrainingLog,
    TrainingEntry,
    TrainingLog,
    UnblindingProcedure,
)
from oracle.synth.layouts import LAYOUTS, slug
from oracle.synth.longform import schedule
from oracle.synth.world import ROLE_CREDENTIAL, World

DEGREES = {"MD": ["MD"], "CCRC": ["BS"], "RN": ["BSN", "RN"], "PharmD": ["PharmD"], "MLS(ASCP)": ["BS", "MLS(ASCP)"]}
NOISE: dict[str, list[str]] = {
    "SIV Agenda": ["SIV_Agenda", "Site_Initiation_Visit_Agenda", "Agenda_SIV"],
    "SIV Report": ["SIV_Report", "Site_Initiation_Visit_Report", "SIV_Monitoring_Report"],
    "Sponsor Welcome Letter": ["Sponsor_Welcome_Letter", "Welcome_Letter", "Study_Welcome_Letter"],
    "IRB Registration and Roster": ["IRB_Registration_and_Roster", "IRB_Roster", "IRB_Membership_Roster"],
    "Monitoring Visit Schedule": ["Monitoring_Visit_Schedule", "Monitoring_Plan_Summary"],
    "Note to File - Electronic Records": ["Note_to_File_-_Electronic_Records", "NTF_Electronic_Binder"],
    "IP Shipment Notice": ["IP_Shipment_Notice", "Drug_Shipment_Notice"],
    "Screening and Enrollment Log": ["Screening_and_Enrollment_Log", "Screening_Log"],
    "Protocol Deviation Log": ["Protocol_Deviation_Log", "Deviation_Log"],
    "Site Contact List": ["Site_Contact_List", "Study_Team_Contacts"],
    "Confidentiality Agreement": ["Confidentiality_Agreement", "CDA_Signed"],
    "SIV Confirmation Letter": ["SIV_Confirmation_Letter", "Visit_Confirmation"],
}
TYPED_NOISE = ("SIV Report", "IRB Registration and Roster", "IP Shipment Notice")
CORE_NOISE = ["SIV Report", "IRB Registration and Roster", "Sponsor Welcome Letter"]


def noise_documents(w: World) -> list[tuple[str, str]]:
    """Which correspondence a sponsor's start-up kit puts in this binder, and what each file is called."""
    pick = random.Random(f"{w.seed}:noise")
    optional = [name for name in NOISE if name not in CORE_NOISE]
    chosen = CORE_NOISE + pick.sample(optional, k=pick.randint(3, 6))
    typed = TYPED_NOISE if w.records else ()
    return [(name, pick.choice(NOISE[name])) for name in NOISE if name in chosen and name not in typed]


def signed(name: str, day) -> Signature:
    return Signature(signed=True, signer=name, signed_date=day)


IRB_DOC = {
    IrbReview.INITIAL: "Initial",
    IrbReview.AMENDMENT: "Amendment",
    IrbReview.CONTINUING_REVIEW: "Continuing_Review",
}


def irb_history(w: World) -> list[tuple[str, IrbLetter]]:
    letters, amendments = [], 0
    for a in w.approvals:
        name = IRB_DOC[a.review]
        if a.review == IrbReview.AMENDMENT:
            amendments += 1
            name += f"_{amendments}" if amendments > 1 else ""
        name += (
            "_Approval"
            if a.approved
            else "_Conditional"
            if a.determination == IrbDetermination.MODIFICATIONS_REQUIRED
            else "_Submission"
        )
        letter = IrbLetter(
            irb_name=w.irb_name,
            determination=a.determination,
            review=a.review,
            protocol_number=w.protocol_number,
            approved_protocol_version=a.protocol_version,
            approved_consent_versions=a.consent_versions,
            investigator_name=(w.former_pi if w.irb_names_former_pi else w.pi_on(a.letter_date)).formal,
            site_name=w.site_name,
            letter_date=a.letter_date,
            approval_date=a.letter_date if a.approved else None,
            expiration_date=a.expires,
            signature=signed(a.signer, a.letter_date),
        )
        letters.append((name, letter))
    return letters


def build(world: World, layout: str) -> list[Document]:
    paths = LAYOUTS[layout]
    w = world
    docs: list[Document] = []

    def add(slot: str, facts, **fields) -> None:
        docs.append(Document(path=paths[slot].format(**fields), facts=facts))

    def person_fields(p) -> dict:
        return {"first": p.first, "last": p.last}

    for version, version_date in w.protocol_versions:
        add(
            "protocol",
            Protocol(
                protocol_number=w.protocol_number,
                title=w.title,
                version=version,
                version_date=version_date,
                sponsor=w.sponsor,
                ind_number=w.ind_number,
                phase=w.phase,
                central_laboratory=w.labs[1].name,
                local_lab_tests=w.protocol_tests["local"],
                central_lab_tests=w.protocol_tests["central"],
                required_equipment=w.required_equipment,
            ),
            protocol=w.protocol_number,
            version=version,
        )
    for version, day in w.protocol_signed.items():
        add(
            "protocol_sig",
            ProtocolSignaturePage(
                protocol_number=w.protocol_number,
                protocol_version=version,
                investigator_name=w.pi_on(day).formal,
                signature=signed(w.pi_on(day).name, day),
            ),
            version=version,
        )
    if w.ind_number:
        edition, edition_date = w.ib_edition
        add("ib", InvestigatorBrochure(product=w.product, edition=edition, edition_date=edition_date), edition=edition)

    for name, letter in irb_history(w):
        add("irb", letter, irb_doc=name, day=letter.letter_date.isoformat())
    for consent_version, consent_date in w.consent_versions:
        add(
            "icf",
            ConsentForm(
                protocol_number=w.protocol_number,
                version=consent_version,
                version_date=consent_date,
                irb_approval_stamp_date=w.consent_stamp(consent_version),
            ),
            version=consent_version,
        )

    investigators = w.investigators
    if w.ind_number:
        add(
            "1572",
            Form1572(
                investigator_name=w.pi.formal,
                investigator_address=w.site_address,
                facility=NamedSite(name=w.site_name, address=w.site_address),
                laboratories=[NamedSite(name=lab.name, address=lab.address) for lab in w.labs],
                irb=NamedSite(name=w.irb_name, address=w.irb_address),
                sub_investigators=[p.formal for p in investigators if p.role == Role.SUB_INVESTIGATOR],
                protocol_number=w.protocol_number,
                signature=signed(w.pi.name, w.form1572_signed),
            ),
            last=w.pi.last,
        )
        for p in investigators:
            add(
                "fd",
                FinancialDisclosure(
                    person_name=p.formal,
                    protocol_number=w.protocol_number,
                    has_disclosable_interest=False,
                    signature=signed(p.name, w.disclosures_signed),
                ),
                **person_fields(p),
            )

    for p in w.people:
        credential = ROLE_CREDENTIAL[p.role]
        add(
            "cv",
            CurriculumVitae(
                person_name=f"{p.first} {p.middle[0]}. {p.last}",
                degrees=DEGREES[credential],
                current_position=p.role.value.replace("_", " ").title(),
                signature=signed(p.name, p.cv_signed),
            ),
            **person_fields(p),
        )
        if p.license_number:
            add(
                "license",
                MedicalLicense(
                    person_name=p.formal,
                    license_number=p.license_number,
                    state=p.license_state,
                    status="Active",
                    issue_date=p.license_issued,
                    expiration_date=p.license_expires,
                ),
                **person_fields(p),
            )
        add(
            "gcp",
            GcpCertificate(
                person_name=p.name,
                course=p.gcp_course,
                provider=p.gcp_provider,
                completion_date=p.gcp_completed,
                expiration_date=p.gcp_expires,
            ),
            **person_fields(p),
        )

    add(
        "doa",
        DelegationLog(
            protocol_number=w.protocol_number,
            site=NamedSite(name=w.site_name, address=w.site_address),
            principal_investigator=w.pi.formal,
            entries=[
                DelegationEntry(
                    name=p.formal,
                    role=p.role,
                    tasks=p.tasks,
                    start_date=p.delegation_start,
                    end_date=p.delegation_end,
                    staff_signed=True,
                    pi_authorized=p.pi_authorized_on is not None,
                    pi_authorized_on=p.pi_authorized_on,
                )
                for p in w.people
            ],
        ),
    )
    add(
        "training",
        TrainingLog(
            protocol_number=w.protocol_number,
            entries=[
                TrainingEntry(name=p.name, protocol_version=version, training_date=day)
                for _, p, (version, day) in sorted(
                    ((i, p, t) for p in w.people for i, t in enumerate(p.trainings)), key=lambda row: row[0]
                )
            ],
        ),
    )

    for lab in w.labs:
        site = NamedSite(name=lab.name, address=lab.address)
        add(
            "lab_cert",
            LabCertificate(
                laboratory=site,
                certifier="CLIA",
                certificate_type=lab.clia_type,
                certificate_number=lab.clia_number,
                effective_date=lab.clia_effective,
                expiration_date=lab.clia_expires,
            ),
            lab=slug(lab.name),
            certifier="CLIA",
        )
        if lab.cap_number:
            add(
                "lab_cert",
                LabCertificate(
                    laboratory=site,
                    certifier="CAP",
                    certificate_number=lab.cap_number,
                    effective_date=lab.cap_effective,
                    expiration_date=lab.cap_effective + timedelta(days=729),
                ),
                lab=slug(lab.name),
                certifier="CAP",
            )
        add(
            "normals",
            LabNormalRanges(
                laboratory_name=lab.name,
                effective_date=lab.normals_effective,
                analytes=lab.analytes,
            ),
            lab=slug(lab.name),
        )

    add(
        "inventory",
        EquipmentInventory(
            items=[
                InventoryItem(asset_id=a.asset_id, kind=a.kind, description=a.description, serial_number=a.serial)
                for a in w.assets
            ]
        ),
    )
    for a in w.assets:
        add(
            "cal",
            EquipmentCalibration(
                asset_id=a.asset_id,
                kind=a.kind,
                serial_number=a.serial,
                calibration_date=a.calibrated,
                next_due_date=a.next_due,
                passed=True,
            ),
            asset=a.asset_id,
        )
    logs = {EquipmentKind.REFRIGERATOR: "Temperature_Log", EquipmentKind.FREEZER: "Freezer_Temperature_Log"}
    if w.sponsor_policy:
        add(
            "other",
            SponsorRequirements(
                sponsor=w.sponsor,
                protocol_number=w.protocol_number,
                cv_max_age_months=w.sponsor_policy.get("cv_max_age_months"),
                gcp_validity_months=w.sponsor_policy.get("gcp_validity_months"),
            ),
            name="Sponsor_Site_Activation_Requirements",
        )
    for description, name in noise_documents(w):
        add("other", Other(description=description), name=name)
    for kind in sorted(logs.keys() & {a.kind for a in w.assets}):
        name = logs[kind]
        add("other", Other(description=name.replace("_", " ")), name=name)
    if w.records:
        docs += startup_documents(w, layout)
    return docs


def startup_documents(w: World, layout: str) -> list[Document]:
    """The Appendix C start-up records. Staff-dependent facts are read from the world as it stands after defects."""
    paths, plan = LAYOUTS[layout], w.records
    docs: list[Document] = []
    rng = random.Random(f"{w.seed}:startup-records")

    def add(slot: str, name: str, facts) -> None:
        docs.append(Document(path=paths[slot].format(name=name), facts=facts))

    initial = w.approval(IrbReview.INITIAL).letter_date
    number = w.protocol_number
    manager = w.sponsor_contacts["clinical_operations_manager"]
    monitor = w.sponsor_contacts["clinical_research_associate"]

    add(
        "roster",
        "IRB_Membership_Roster",
        IrbRoster(irb_name=w.irb_name, effective_date=plan.roster_effective, members=plan.irb_members),
    )
    not_on_crf = {
        "Informed consent",
        "Dispense study drug",
        "Symptom questionnaire",
        "Sample storage",
        "Study drug storage",
    }
    crf_forms = ["Demographics", *(row[0] for row in schedule(w.required_equipment) if row[0] not in not_on_crf)]
    crf_forms.append("Study drug administration")
    first_protocol = w.protocol_versions[0][0]
    for kind, name, forms, matches, dated in (
        ("Case report form", "Sample_CRF", crf_forms, plan.crf_protocol_version, plan.crf_date),
        # The IRB approves participant-facing questionnaires with the first submission.
        (
            "Participant questionnaire",
            "Sample_Symptom_Questionnaire",
            ["Symptom questionnaire"],
            first_protocol,
            plan.material_date,
        ),
    ):
        add(
            "tool",
            name,
            DataToolSample(
                protocol_number=number,
                tool_kind=kind,
                protocol_version=matches,
                version="1.0",
                version_date=dated,
                forms=forms,
            ),
        )
    add(
        "pmat",
        "Participant_Study_Drug_Instructions",
        ParticipantMaterial(
            protocol_number=number,
            title="Instructions for Taking and Storing Your Study Drug",
            version="1.0",
            version_date=plan.material_date,
            irb_approval_stamp_date=initial,
        ),
    )
    add(
        "ad",
        f"Recruitment_{plan.ad_medium.replace(' ', '_')}_v1.0",
        Advertisement(
            protocol_number=number,
            medium=plan.ad_medium,
            version="1.0",
            version_date=plan.ad_version_date,
            irb_approval_stamp_date=initial if plan.ad_submitted else None,
        ),
    )
    add(
        "budget",
        "Study_Budget_and_Payment_Terms",
        FinancialArrangement(
            protocol_number=number,
            sponsor=w.sponsor,
            institution=w.site_name,
            budget_date=plan.budget_date,
            per_participant_usd=plan.per_participant_usd,
            startup_fee_usd=plan.startup_fee_usd,
            payment_terms="Net 45 days from receipt of invoice",
        ),
    )
    add(
        "insurance",
        "Clinical_Trial_Insurance_Certificate",
        InsuranceStatement(
            protocol_number=number,
            insured=w.sponsor,
            insurer=plan.insurer,
            policy_number=plan.policy_number,
            issued_date=plan.insurance_issued,
            coverage_start=plan.insurance_start,
            coverage_end=plan.insurance_end,
            per_occurrence_limit_usd=plan.insurance_limit_usd,
        ),
    )
    official = f"{w.faker.first_name()} {w.faker.last_name()}"
    add(
        "agreement",
        "Clinical_Trial_Agreement_Executed",
        Agreement(
            kind="clinical_trial_agreement",
            title="Clinical Trial Agreement",
            protocol_number=number,
            parties=[w.sponsor, w.site_name],
            effective_date=plan.cta_executed,
            institution_signature=signed(official, plan.cta_executed),
            counterparty_signature=signed(manager, plan.cta_executed),
        ),
    )
    add(
        "agreement",
        "IRB_Services_Agreement",
        Agreement(
            kind="service_provider_agreement",
            title="IRB Services and Reliance Agreement",
            protocol_number=number,
            parties=[w.site_name, w.irb_name],
            effective_date=plan.service_agreement,
            institution_signature=signed(official, plan.service_agreement),
            counterparty_signature=signed(f"{w.faker.first_name()} {w.faker.last_name()}", plan.service_agreement),
        ),
    )
    refrigerated = EquipmentKind.REFRIGERATOR in w.required_equipment
    add(
        "pharmacy",
        "Pharmacy_Manual",
        IpHandlingInstructions(
            protocol_number=number,
            version="1.0",
            version_date=plan.pharmacy_manual_date,
            storage="2-8 °C, refrigerated" if refrigerated else "15-25 °C, controlled room temperature",
        ),
    )
    add(
        "unblind",
        "Emergency_Unblinding_Procedure",
        UnblindingProcedure(
            protocol_number=number,
            version="1.0",
            version_date=plan.unblinding_date,
            method="Emergency unblinding in the IRT",
            emergency_phone=f"1-800-555-{rng.randint(1000, 9999)}",
        ),
    )
    for system in SYSTEM_TASKS:
        add(
            "sysmanual",
            f"{system}_User_Manual",
            SystemManual(protocol_number=number, system=system, version="1.0", version_date=plan.system_manual_date),
        )
    rows = []
    for p in w.people:
        for system, tasks in SYSTEM_TASKS.items():
            if set(tasks) & set(p.tasks):
                rows.append(
                    SystemTrainingEntry(
                        name=p.name,
                        system=system,
                        training_date=min(p.delegation_start, *(day for _, day in p.trainings)),
                        access_granted_date=p.delegation_start,
                    )
                )
    add("systrain", "System_Training_Log", SystemTrainingLog(protocol_number=number, entries=rows))

    def received(ship, task) -> tuple:
        day = ship + timedelta(days=1)
        while day <= w.as_of:
            if holders := w.on_duty(day, task):
                return day, holders[0].formal
            day += timedelta(days=1)
        return None, None

    shipments = (
        ("investigational_product", "IP_Shipment_Receipt", plan.ip_ship_date, "M", "Study drug kits"),
        (
            "trial_materials",
            "Study_Supplies_Shipment_Receipt",
            plan.materials_ship_date,
            "I",
            "Laboratory kits and supplies",
        ),
    )
    for kind, name, ship, task, item in shipments:
        day, who = received(ship, task)
        add(
            "shipment",
            name,
            ShipmentRecord(
                kind=kind,
                protocol_number=number,
                shipment_id=f"SHP-{rng.randint(100000, 999999)}",
                carrier=plan.carrier,
                ship_date=ship,
                received_date=day,
                received_by=who,
                temperature_within_range=True,
                lines=[
                    ShipmentLine(
                        item=item,
                        lot=plan.lot if kind == "investigational_product" else None,
                        quantity=rng.choice([24, 36, 48]),
                        expiry_date=plan.lot_expiry,
                    )
                ],
            ),
        )
    add(
        "coa",
        "Certificate_of_Analysis",
        CertificateOfAnalysis(lot=plan.lot, release_date=plan.coa_release, expiry_date=plan.lot_expiry),
    )
    add(
        "label",
        "IP_Container_Label_Sample",
        IpLabel(protocol_number=number, version_date=plan.label_date, caution_statement=bool(w.ind_number)),
    )
    if w.ind_number:
        add(
            "indack",
            "FDA_IND_Acknowledgment",
            IndAcknowledgment(
                ind_number=w.ind_number,
                received_date=plan.ind_received,
                letter_date=plan.ind_letter,
                may_proceed_date=plan.ind_may_proceed,
            ),
        )
    add(
        "monrep",
        "Site_Selection_Visit_Report",
        MonitoringReport(
            kind="site_selection",
            protocol_number=number,
            visit_date=plan.site_selection_visit,
            report_date=plan.site_selection_report,
            monitor=monitor,
            attendees=[w.pi_on(plan.site_selection_visit).formal, w.person(Role.COORDINATOR).formal],
        ),
    )
    add(
        "monrep",
        "Site_Initiation_Visit_Report",
        MonitoringReport(
            kind="initiation",
            protocol_number=number,
            visit_date=w.siv_date,
            report_date=plan.initiation_report,
            monitor=monitor,
            attendees=[p.formal for p in w.people if any(day == w.siv_date for _, day in p.trainings)],
        ),
    )
    return docs

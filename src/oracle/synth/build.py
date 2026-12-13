"""Derive the clean set of binder documents (as ground-truth facts) from a world."""

from datetime import timedelta

from oracle.documents import (
    ConsentForm,
    CurriculumVitae,
    DelegationEntry,
    DelegationLog,
    Document,
    EquipmentCalibration,
    EquipmentInventory,
    EquipmentKind,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    InventoryItem,
    InvestigatorBrochure,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    NamedSite,
    Other,
    Protocol,
    ProtocolSignaturePage,
    Role,
    Signature,
    TrainingEntry,
    TrainingLog,
)
from oracle.synth.layouts import LAYOUTS, slug
from oracle.synth.world import ROLE_CREDENTIAL, World

DEGREES = {"MD": ["MD"], "CCRC": ["BS"], "RN": ["BSN", "RN"], "PharmD": ["PharmD"], "MLS(ASCP)": ["BS", "MLS(ASCP)"]}
DISTRACTORS = [
    "SIV_Agenda",
    "SIV_Report",
    "Sponsor_Welcome_Letter",
    "IRB_Registration_and_Roster",
    "Monitoring_Visit_Schedule",
    "Note_to_File_-_Electronic_Records",
    "IP_Shipment_Notice",
    "Screening_and_Enrollment_Log",
    "Protocol_Deviation_Log",
]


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
            investigator_name=w.pi.formal,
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
                investigator_name=w.pi.formal,
                signature=signed(w.pi.name, day),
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
    for name in DISTRACTORS + [logs[a.kind] for a in w.assets if a.kind in logs]:
        add("other", Other(description=name.replace("_", " ").replace(" - ", " - ")), name=name)
    return docs

"""Derive the clean set of binder documents (as ground-truth facts) from a world."""

import random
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
from oracle.synth.world import ROLE_CREDENTIAL, ROLE_TASKS, World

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
GCP_PROVIDERS = [
    ("CITI Program", "Good Clinical Practice (ICH E6) - Basic", True),
    ("CITI Program", "GCP Refresher Course", True),
    ("NIDA Clinical Trials Network", "Good Clinical Practice", False),
    ("ACRP", "Introduction to ICH GCP E6(R3)", False),
]


def signed(name: str, day) -> Signature:
    return Signature(signed=True, signer=name, signed_date=day)


IRB_DOC = {
    IrbReview.INITIAL: "Initial_Approval",
    IrbReview.AMENDMENT: "Amendment_Approval",
    IrbReview.CONTINUING_REVIEW: "Continuing_Review_Approval",
}


def irb_history(w: World) -> list[IrbLetter]:
    def letter(review: IrbReview, day, expires) -> IrbLetter:
        return IrbLetter(
            irb_name=w.irb_name,
            determination=IrbDetermination.APPROVED,
            review=review,
            protocol_number=w.protocol_number,
            approved_protocol_version=w.version_on(w.protocol_versions, day),
            approved_consent_versions=[w.version_on(w.consent_versions, day)],
            investigator_name=w.pi.formal,
            site_name=w.site_name,
            letter_date=day,
            approval_date=day,
            expiration_date=expires,
            signature=signed("IRB Chair", day),
        )

    letters = [
        letter(IrbReview.INITIAL, w.irb_initial_date, w.irb_initial_date + timedelta(days=364)),
        letter(IrbReview.AMENDMENT, w.irb_approval_date, None),
    ]
    if w.irb_continuing_review_date:
        letters.append(letter(IrbReview.CONTINUING_REVIEW, w.irb_continuing_review_date, w.irb_expires))
    return sorted(letters, key=lambda letter: letter.letter_date)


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
    first_signed = w.irb_initial_date - timedelta(days=10)
    for (version, _), day in zip(w.protocol_versions, [first_signed, w.siv_date - timedelta(days=3)], strict=True):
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

    for letter in irb_history(w):
        add("irb", letter, irb_doc=IRB_DOC[letter.review], day=letter.letter_date.isoformat())
    stamps = [w.irb_initial_date, w.irb_approval_date]
    for (consent_version, consent_date), stamp in zip(w.consent_versions, stamps, strict=True):
        add(
            "icf",
            ConsentForm(
                protocol_number=w.protocol_number,
                version=consent_version,
                version_date=consent_date,
                irb_approval_stamp_date=stamp,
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
                signature=signed(w.pi.name, w.irb_approval_date + timedelta(days=5)),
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
                    signature=signed(p.name, w.irb_approval_date + timedelta(days=7)),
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
                    state=w.site_address.state,
                    status="Active",
                    issue_date=p.license_expires - timedelta(days=365 * random.Random(p.name).randint(10, 22)),
                    expiration_date=p.license_expires,
                ),
                **person_fields(p),
            )
        provider, course, prints_expiry = random.Random(f"{w.seed}:{p.name}").choice(GCP_PROVIDERS)
        add(
            "gcp",
            GcpCertificate(
                person_name=p.name,
                course=course,
                provider=provider,
                completion_date=p.gcp_completed,
                expiration_date=p.gcp_completed + timedelta(days=3 * 365) if prints_expiry else None,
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
                    tasks=ROLE_TASKS[p.role],
                    start_date=p.delegation_start,
                    staff_signed=True,
                    pi_authorized=True,
                    pi_authorized_on=p.delegation_start,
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
                TrainingEntry(name=p.name, protocol_version=w.current_protocol[0], training_date=w.siv_date)
                for p in w.people
            ],
        ),
    )

    for index, lab in enumerate(w.labs):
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
                    effective_date=lab.clia_effective + timedelta(days=30),
                    expiration_date=lab.clia_effective + timedelta(days=30 + 730 - 1),
                ),
                lab=slug(lab.name),
                certifier="CAP",
            )
        add(
            "normals",
            LabNormalRanges(
                laboratory_name=lab.name,
                effective_date=lab.clia_effective + timedelta(days=60 * (index + 1)),
                analytes=lab.analytes,
            ),
            lab=slug(lab.name),
        )

    add(
        "inventory",
        EquipmentInventory(
            items=[InventoryItem(asset_id=a.asset_id, kind=a.kind, description=a.description) for a in w.assets]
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
                next_due_date=a.calibrated + timedelta(days=365),
                passed=True,
            ),
            asset=a.asset_id,
        )
    logs = {EquipmentKind.REFRIGERATOR: "Temperature_Log", EquipmentKind.FREEZER: "Freezer_Temperature_Log"}
    for name in DISTRACTORS + [logs[a.kind] for a in w.assets if a.kind in logs]:
        add("other", Other(description=name.replace("_", " ").replace(" - ", " - ")), name=name)
    return docs

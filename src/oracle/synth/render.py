"""Render truth documents to PDFs. Checked facts come only from Document.facts."""

import random
from datetime import date
from pathlib import Path

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from oracle.documents import (
    Address,
    ConsentForm,
    CurriculumVitae,
    DelegationLog,
    Document,
    EquipmentCalibration,
    EquipmentInventory,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    InvestigatorBrochure,
    IrbDetermination,
    IrbLetter,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    NamedSite,
    Other,
    Protocol,
    ProtocolSignaturePage,
    Signature,
    TrainingLog,
)
from oracle.synth.world import World

rl_config.invariant = 1

STYLES = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=STYLES["Heading1"], fontSize=15, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=STYLES["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("body", parent=STYLES["BodyText"], fontSize=9.5, leading=12.5)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=7.5, leading=9, textColor=colors.grey)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8, leading=10)

TASK_LEGEND = {
    "A": "Obtain informed consent",
    "B": "Determine eligibility",
    "C": "Medical history / physical exam",
    "D": "AE assessment and causality",
    "E": "Prescribe / dispense study drug",
    "F": "Review lab results",
    "G": "CRF completion",
    "H": "Query resolution",
    "I": "Regulatory file maintenance",
    "J": "Vital signs",
    "K": "Specimen collection / processing",
    "L": "Study drug administration",
    "M": "IP receipt, storage and accountability",
    "N": "Randomization / IWRS",
    "O": "Specimen shipping",
}
ANALYTE_RANGES = {
    "Hemoglobin": ("g/dL", "12.0-15.5 (F); 13.5-17.5 (M)"),
    "Hematocrit": ("%", "36-46 (F); 41-53 (M)"),
    "WBC": ("10^3/uL", "4.5-11.0"),
    "Platelets": ("10^3/uL", "150-400"),
    "Sodium": ("mmol/L", "136-145"),
    "Potassium": ("mmol/L", "3.5-5.1"),
    "Creatinine": ("mg/dL", "0.6-1.2"),
    "ALT": ("U/L", "7-56"),
    "AST": ("U/L", "10-40"),
    "Total bilirubin": ("mg/dL", "0.1-1.2"),
    "Glucose": ("mg/dL", "70-99"),
    "HbA1c": ("%", "4.0-5.6"),
    "Lipid panel": ("mg/dL", "see report"),
    "hs-CRP": ("mg/L", "<3.0"),
    "PK plasma concentration": ("ng/mL", "assay LLOQ 0.5"),
    "Anti-drug antibodies": ("titer", "negative"),
}


class Renderer:
    def __init__(self, world: World, doc: Document):
        self.w = world
        self.doc = doc
        self.rng = random.Random(f"{world.seed}:{doc.path}")

    def d(self, day: date | None) -> str:
        if day is None:
            return "________"
        return {
            "iso": day.isoformat(),
            "us": day.strftime("%m/%d/%Y"),
            "long": day.strftime("%B %-d, %Y"),
            "dmy": day.strftime("%d-%b-%Y"),
        }[self.w.date_style]

    def address(self, a: Address | None) -> str:
        return f"{a.line}, {a.city}, {a.state} {a.zip}" if a else ""

    def site(self, s: NamedSite | None) -> str:
        return f"{s.name}<br/>{self.address(s.address)}" if s else ""

    def signature(self, sig: Signature | None, label: str = "Signature") -> list:
        if sig and sig.signed:
            style = self.rng.choice(["slash", "esign", "wet"])
            mark = {
                "slash": f"/s/ {sig.signer}",
                "esign": f"Electronically signed by {sig.signer} on {self.d(sig.signed_date)} "
                f"(Signature ID {self.rng.randrange(16**8):08X})",
                "wet": f"<font name='Times-Italic' size='13'>{sig.signer}</font>",
            }[style]
            return [kv([(label, mark), ("Date", self.d(sig.signed_date))])]
        return [kv([(label, "_______________________________"), ("Date", "______________")])]


def para(text: str, style=BODY) -> Paragraph:
    return Paragraph(text, style)


def kv(rows: list[tuple[str, str]], widths=(1.9 * inch, 4.9 * inch)) -> Table:
    table = Table([[para(f"<b>{k}</b>", CELL), para(v, CELL)] for k, v in rows], colWidths=widths)
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return table


def grid(header: list[str], rows: list[list[str]], widths=None) -> Table:
    data = [[para(f"<b>{h}</b>", CELL) for h in header]] + [[para(str(c), CELL) for c in row] for row in rows]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def protocol(r: Renderer, f: Protocol) -> list:
    w = r.w
    equipment = ", ".join(k.value.replace("_", " ") for k in f.required_equipment)
    major = int(float(f.version)) if f.version else 1
    amendment = f"Amendment {major - 1}" if major > 1 else "Original"
    body = [
        para(f.sponsor or "", H2),
        para("CLINICAL STUDY PROTOCOL", H1),
        para(f.title or "", H2),
        kv(
            [
                ("Protocol Number", f.protocol_number or ""),
                (
                    "Version",
                    f"{f.version} ({amendment})",
                ),
                ("Version Date", r.d(f.version_date)),
                ("Investigational Product", w.product),
                ("Phase", f.phase or ""),
                ("IND Number", f.ind_number or "Not applicable (study not conducted under an IND)"),
                ("Sponsor", f.sponsor or ""),
            ]
        ),
        Spacer(1, 10),
        para("CONFIDENTIAL: This document contains confidential information belonging to the sponsor.", SMALL),
        PageBreak(),
        para("1. Synopsis", H2),
        para(
            f"This multicenter study evaluates the safety and efficacy of {w.product} compared with placebo in "
            f"adults with {w.indication}. Participants are randomized 2:1 and treated for 24 weeks."
        ),
        para("8. Study Procedures", H2),
        para(
            "Safety laboratory tests (hematology and chemistry) are performed by the site's local laboratory. "
            f"Pharmacokinetic and biomarker samples are shipped to the central laboratory, {f.central_laboratory}."
        ),
        para(
            f"Site equipment required for protocol procedures: {equipment}. Equipment must be maintained and "
            "calibrated per manufacturer specifications, with records filed in the investigator site file."
        ),
        para("9. Schedule of Assessments", H2),
        grid(
            ["Assessment", "Screening", "Baseline", "Wk 4", "Wk 12", "Wk 24"],
            [
                ["Informed consent", "X", "", "", "", ""],
                ["Vital signs / weight", "X", "X", "X", "X", "X"],
                ["Safety labs", "X", "X", "X", "X", "X"],
                ["PK sample", "", "X", "X", "X", "X"],
            ],
        ),
    ]
    return body


def protocol_signature(r: Renderer, f: ProtocolSignaturePage) -> list:
    return [
        para("INVESTIGATOR'S AGREEMENT", H1),
        kv([("Protocol Number", f.protocol_number or ""), ("Protocol Version", f.protocol_version or "")]),
        Spacer(1, 6),
        para(
            "I have read this protocol and agree to conduct the study as outlined herein, in accordance with "
            "ICH E6 Good Clinical Practice and all applicable regulatory requirements."
        ),
        Spacer(1, 10),
        kv([("Investigator Name", f.investigator_name or "")]),
        *r.signature(f.signature, "Investigator Signature"),
    ]


def investigator_brochure(r: Renderer, f: InvestigatorBrochure) -> list:
    return [
        para(r.w.sponsor, H2),
        para("INVESTIGATOR'S BROCHURE", H1),
        para(f.product or "", H2),
        kv(
            [
                ("Edition Number", f.edition or ""),
                ("Release Date", r.d(f.edition_date)),
                ("Supersedes", f"Edition {int(f.edition) - 1}" if f.edition and f.edition.isdigit() else ""),
            ]
        ),
        para("This brochure summarizes nonclinical and clinical data relevant to the investigational product."),
    ]


def irb_letter(r: Renderer, f: IrbLetter) -> list:
    w = r.w
    header = [
        para(f.irb_name or "", H2),
        para(r.address(w.irb_address), SMALL),
        Spacer(1, 8),
        kv(
            [
                ("Date", r.d(f.letter_date)),
                ("Investigator", f.investigator_name or ""),
                ("Institution", f.site_name or ""),
                ("Protocol", f"{f.protocol_number}: {w.title}"),
            ]
        ),
    ]
    if f.determination == IrbDetermination.APPROVED:
        body = [
            para("NOTICE OF IRB APPROVAL", H1),
            para(
                f"The IRB reviewed and <b>approved</b> the research and the materials listed below on "
                f"{r.d(f.approval_date)}."
            ),
            grid(
                ["Document", "Version"],
                [
                    ["Protocol", f.approved_protocol_version or ""],
                    *[["Informed Consent Form", v] for v in f.approved_consent_versions],
                ],
            ),
            kv(
                [
                    ("Approval Date", r.d(f.approval_date)),
                    ("Approval Expires / Continuing Review Due", r.d(f.expiration_date)),
                ]
            ),
        ]
    else:
        body = [
            para("ACKNOWLEDGEMENT OF SUBMISSION", H1),
            para(
                "This letter confirms receipt of your submission. The submission has been assigned to a convened "
                "board meeting. <b>This is not an approval.</b> Research may not begin until written approval "
                "is issued."
            ),
        ]
    return header + body + r.signature(f.signature, "IRB Chair / Designee")


def consent(r: Renderer, f: ConsentForm) -> list:
    stamp = (
        f"<b>{r.w.irb_name.upper()} APPROVED {r.d(f.irb_approval_stamp_date)}</b>" if f.irb_approval_stamp_date else ""
    )
    return [
        para(stamp, SMALL),
        para("CONSENT TO PARTICIPATE IN A RESEARCH STUDY", H1),
        kv(
            [
                ("Protocol", f.protocol_number or ""),
                ("Consent Version", f.version or ""),
                ("Version Date", r.d(f.version_date)),
            ]
        ),
        para("You are being asked to take part in a research study. Taking part is voluntary."),
        para(f"The purpose of this study is to learn whether {r.w.product} is safe and effective."),
        kv([("Participant signature", "_______________________"), ("Date", "__________")]),
    ]


def form_1572(r: Renderer, f: Form1572) -> list:
    labs = "<br/><br/>".join(r.site(lab) for lab in f.laboratories)
    subs = "<br/>".join(f.sub_investigators) or "None"
    return [
        para("DEPARTMENT OF HEALTH AND HUMAN SERVICES — FOOD AND DRUG ADMINISTRATION", SMALL),
        para("STATEMENT OF INVESTIGATOR (TITLE 21, CODE OF FEDERAL REGULATIONS (CFR) PART 312)", H2),
        para(
            "Form Approved: OMB No. 0910-0014. Expiration Date: September 30, 2029. See OMB Statement on Reverse.",
            SMALL,
        ),
        kv(
            [
                (
                    "1. Name and address of investigator",
                    f"{f.investigator_name}<br/>{r.address(f.investigator_address)}",
                ),
                ("2. Education, training and experience", "Curriculum Vitae attached"),
                ("3. Research facility where the clinical investigation(s) will be conducted", r.site(f.facility)),
                ("4. Clinical laboratory facilities to be used in the study", labs),
                ("5. Institutional Review Board responsible for review and approval", r.site(f.irb)),
                ("6. Names of sub-investigators", subs),
                ("7. Name and code number of the protocol(s)", f"{f.protocol_number}: {r.w.title}"),
                ("8. Clinical protocol information", f"Phase {r.w.phase}: protocol attached"),
            ]
        ),
        para(
            "9. Commitments: I agree to conduct the study in accordance with the relevant, current protocol; to "
            "personally conduct or supervise the investigation; to inform subjects that the drugs are being used "
            "for investigational purposes; and to ensure IRB review in compliance with 21 CFR Part 56.",
            BODY,
        ),
        *r.signature(f.signature, "10. Signature of Investigator"),
        para("FORM FDA 1572 (11/26)    PSC Publishing Services (301) 443-6740    EF", SMALL),
    ]


def cv(r: Renderer, f: CurriculumVitae) -> list:
    rng, fake = r.rng, r.w.faker
    history = [
        [
            f"{y}-{y + rng.randint(2, 6)}",
            fake.company() + " Hospital",
            rng.choice(["Attending Physician", "Fellow", "Clinical Research Associate", "Staff Nurse", "Resident"]),
        ]
        for y in sorted(rng.sample(range(1998, 2020), 3))
    ]
    return [
        para("CURRICULUM VITAE", H1),
        para(f.person_name or "", H2),
        kv([("Current Position", f"{f.current_position}, {r.w.site_name}"), ("Degrees", ", ".join(f.degrees))]),
        para("Professional Experience", H2),
        grid(["Years", "Institution", "Position"], history),
        para("Publications", H2),
        para(f"{rng.randint(3, 60)} peer-reviewed publications; list available on request."),
        Spacer(1, 10),
        *r.signature(f.signature),
    ]


def medical_license(r: Renderer, f: MedicalLicense) -> list:
    return [
        para(f"STATE OF {f.state} — BOARD OF MEDICINE", H2),
        para("LICENSE VERIFICATION", H1),
        kv(
            [
                ("Licensee", f.person_name or ""),
                ("License Type", "Physician and Surgeon (MD)"),
                ("License Number", f.license_number or ""),
                ("License State", f.state or ""),
                ("Status", f.status or ""),
                ("Original Issue Date", r.d(f.issue_date)),
                ("Expiration Date", r.d(f.expiration_date)),
                ("Disciplinary Actions", "None on record"),
            ]
        ),
        para(f"Verification generated {r.d(r.w.as_of)} from the Board's online licensee lookup.", SMALL),
    ]


def gcp_certificate(r: Renderer, f: GcpCertificate) -> list:
    rows = [
        ("Name", f.person_name or ""),
        ("Course", f.course or ""),
        ("Provider", f.provider or ""),
        ("Completion Date", r.d(f.completion_date)),
    ]
    if f.expiration_date:
        rows.append(("Expiration Date", r.d(f.expiration_date)))
    return [
        para(f.provider or "", H2),
        para("CERTIFICATE OF COMPLETION", H1),
        para("This is to certify that the individual named below has completed the course listed."),
        kv(rows),
        para(f"Record ID {r.rng.randint(10_000_000, 99_999_999)}. Verify at the provider's website.", SMALL),
    ]


def financial_disclosure(r: Renderer, f: FinancialDisclosure) -> list:
    answer = "Yes" if f.has_disclosable_interest else "No"
    return [
        para(r.w.sponsor, H2),
        para("CLINICAL INVESTIGATOR FINANCIAL DISCLOSURE FORM", H1),
        para("Per 21 CFR Part 54, complete for yourself, your spouse and dependent children.", SMALL),
        kv(
            [
                ("Investigator Name", f.person_name or ""),
                ("Protocol Number", f.protocol_number or ""),
                ("Any disclosable financial interest or arrangement?", answer),
            ]
        ),
        para("I agree to update this information during the study and for one year after completion."),
        *r.signature(f.signature),
    ]


def delegation_log(r: Renderer, f: DelegationLog) -> list:
    rows = [
        [
            e.name or "",
            (e.role or "").replace("_", " ").title(),
            ", ".join(e.tasks),
            r.d(e.start_date),
            r.d(e.end_date) if e.end_date else "",
            e.name.split(",")[0] if e.staff_signed else "",
            initials(f.principal_investigator) + " " + r.d(e.start_date) if e.pi_authorized else "",
        ]
        for e in f.entries
    ]
    legend = "; ".join(f"{k} = {v}" for k, v in TASK_LEGEND.items())
    return [
        para("SITE SIGNATURE AND DELEGATION OF AUTHORITY LOG", H1),
        kv(
            [
                ("Protocol", f.protocol_number or ""),
                ("Site", r.site(f.site)),
                ("Principal Investigator", f.principal_investigator or ""),
            ]
        ),
        Spacer(1, 6),
        grid(
            ["Name", "Role", "Delegated Tasks", "Start", "End", "Staff Signature", "PI Initials / Date"],
            rows,
            widths=[1.35 * inch, 0.95 * inch, 0.9 * inch, 0.8 * inch, 0.6 * inch, 1.0 * inch, 1.0 * inch],
        ),
        Spacer(1, 6),
        para(f"Task codes: {legend}", SMALL),
    ]


def initials(name: str | None) -> str:
    parts = (name or "").split(",")[0].split()
    return "".join(p[0] for p in parts if p[0].isalpha()).upper()


def training_log(r: Renderer, f: TrainingLog) -> list:
    rows = [
        [e.name or "", f"Protocol v{e.protocol_version} training (SIV)", r.d(e.training_date), e.name or ""]
        for e in f.entries
    ]
    return [
        para("PROTOCOL TRAINING LOG", H1),
        kv([("Protocol", f.protocol_number or "")]),
        grid(["Trainee", "Training Topic", "Date", "Trainee Signature"], rows),
    ]


def lab_certificate(r: Renderer, f: LabCertificate) -> list:
    lab = f.laboratory
    if f.certifier == "CAP":
        return [
            para("COLLEGE OF AMERICAN PATHOLOGISTS", H2),
            para("CERTIFICATE OF ACCREDITATION", H1),
            kv(
                [
                    ("Laboratory", r.site(lab)),
                    ("CAP Number", f.certificate_number or ""),
                    ("Accreditation Period Begins", r.d(f.effective_date)),
                    ("Reinspection should occur prior to", r.d(f.expiration_date)),
                ]
            ),
        ]
    return [
        para("DEPARTMENT OF HEALTH AND HUMAN SERVICES — CENTERS FOR MEDICARE &amp; MEDICAID SERVICES", SMALL),
        para("CLINICAL LABORATORY IMPROVEMENT AMENDMENTS", H2),
        para("CERTIFICATE OF ACCREDITATION", H1),
        kv(
            [
                ("Laboratory Name and Address", r.site(lab)),
                ("CLIA ID Number", f.certificate_number or ""),
                ("Effective Date", r.d(f.effective_date)),
                ("Expiration Date", r.d(f.expiration_date)),
                ("Laboratory Director", f"{r.w.faker.name()}, MD"),
            ]
        ),
        para(
            "This certificate is issued under 42 U.S.C. 263a and authorizes the laboratory to perform testing.", SMALL
        ),
    ]


def lab_normals(r: Renderer, f: LabNormalRanges) -> list:
    rows = [[a, *ANALYTE_RANGES.get(a, ("", ""))] for a in f.analytes]
    return [
        para(f.laboratory_name or "", H2),
        para("LABORATORY REFERENCE (NORMAL) RANGES", H1),
        kv([("Effective Date", r.d(f.effective_date))]),
        grid(["Analyte", "Units", "Reference Range"], rows),
    ]


def equipment_inventory(r: Renderer, f: EquipmentInventory) -> list:
    rows = [
        [i.asset_id or "", i.description or "", (i.kind or "").replace("_", " "), "Research clinic"] for i in f.items
    ]
    return [
        para("STUDY EQUIPMENT INVENTORY", H1),
        para(r.w.site_name, H2),
        grid(["Asset ID", "Description", "Type", "Location"], rows),
    ]


def equipment_calibration(r: Renderer, f: EquipmentCalibration) -> list:
    vendor = r.rng.choice(["BioCal Services", "Precision Metrology Inc.", "MedTech Calibration Group"])
    return [
        para(vendor, H2),
        para("CERTIFICATE OF CALIBRATION", H1),
        kv(
            [
                ("Customer", r.w.site_name),
                ("Asset ID", f.asset_id or ""),
                ("Equipment Type", f.kind or ""),
                ("Serial Number", f.serial_number or ""),
                ("Calibration Date", r.d(f.calibration_date)),
                ("Next Calibration Due", r.d(f.next_due_date)),
                ("Result", "PASS — within tolerance" if f.passed else "FAIL — out of tolerance"),
            ]
        ),
        para("Calibration performed with NIST-traceable standards.", SMALL),
        kv([("Technician", r.w.faker.name())]),
    ]


def other(r: Renderer, f: Other) -> list:
    w = r.w
    text = {
        "SIV Agenda": f"Site initiation visit for protocol {w.protocol_number} held on {r.d(w.siv_date)}. "
        "Agenda: protocol overview, IP handling, safety reporting, EDC training.",
        "Sponsor Welcome Letter": f"Thank you for participating in the {w.product} program. Your study "
        "manager will contact you regarding next steps.",
        "IRB Registration and Roster": f"{w.irb_name} is registered with OHRP (IORG{r.rng.randint(1000, 9999):07d}). "
        "Membership roster available on request.",
        "Monitoring Visit Schedule": "Interim monitoring visits are planned every 6-8 weeks after first enrollment.",
    }.get(f.description or "", f.description or "")
    return [para(f.description or "", H1), para(text)]


RENDERERS = {
    Protocol: protocol,
    ProtocolSignaturePage: protocol_signature,
    InvestigatorBrochure: investigator_brochure,
    IrbLetter: irb_letter,
    ConsentForm: consent,
    Form1572: form_1572,
    CurriculumVitae: cv,
    MedicalLicense: medical_license,
    GcpCertificate: gcp_certificate,
    FinancialDisclosure: financial_disclosure,
    DelegationLog: delegation_log,
    TrainingLog: training_log,
    LabCertificate: lab_certificate,
    LabNormalRanges: lab_normals,
    EquipmentInventory: equipment_inventory,
    EquipmentCalibration: equipment_calibration,
    Other: other,
}


def _footer(canvas, _doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.grey)
    canvas.drawRightString(7.75 * inch, 0.5 * inch, f"Page {canvas.getPageNumber()}")
    canvas.restoreState()


def render(world: World, doc: Document, root: Path) -> None:
    out = root / doc.path
    out.parent.mkdir(parents=True, exist_ok=True)
    flowables = RENDERERS[type(doc.facts)](Renderer(world, doc), doc.facts)
    pdf = SimpleDocTemplate(
        str(out),
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=out.stem,
        subject="Synthetic document generated for evaluation; not a real record",
    )
    pdf.build(flowables, onFirstPage=_footer, onLaterPages=_footer)

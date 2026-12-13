"""Render truth documents to PDFs. Checked facts come only from Document.facts."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    SimpleDocTemplate,
    Spacer,
)

from oracle.documents import (
    TASKS,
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
    IrbLetter,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    Other,
    Protocol,
    ProtocolSignaturePage,
    SponsorRequirements,
    TrainingLog,
)
from oracle.synth.longform import consent, cv, investigator_brochure, irb_letter, other, protocol
from oracle.synth.pdf import BODY, H1, H2, SMALL, Renderer, grid, kv, para
from oracle.synth.startup import RENDERERS as STARTUP_RENDERERS
from oracle.synth.world import World

CLIA_TITLES = {
    "waiver": "CERTIFICATE OF WAIVER",
    "compliance": "CERTIFICATE OF COMPLIANCE",
    "accreditation": "CERTIFICATE OF ACCREDITATION",
}
ANALYTE_RANGES = {
    "Urine pregnancy test": ("qualitative", "negative"),
    "Urine dipstick": ("qualitative", "negative"),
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


def form_1572(r: Renderer, f: Form1572) -> list:
    labs = "<br/><br/>".join(r.site(lab) for lab in f.laboratories)
    subs = "<br/>".join(f.sub_investigators) or "None"
    return [
        para("DEPARTMENT OF HEALTH AND HUMAN SERVICES — FOOD AND DRUG ADMINISTRATION", SMALL),
        para("STATEMENT OF INVESTIGATOR (TITLE 21, CODE OF FEDERAL REGULATIONS (CFR) PART 312)", H2),
        para(
            f"Form Approved: OMB No. 0910-0014. Expiration Date: {r.w.form1572_omb_expires:%B %-d, %Y}. "
            "See OMB Statement on Reverse.",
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
        para("FORM FDA 1572    PREVIOUS EDITION IS OBSOLETE    PSC Publishing Services (301) 443-6740    EF", SMALL),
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
            initials(r.w.pi_on(e.pi_authorized_on).formal) + " " + r.d(e.pi_authorized_on) if e.pi_authorized else "",
        ]
        for e in f.entries
    ]
    legend = "; ".join(f"{k} = {v}" for k, v in TASKS.items())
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
    def kind(e) -> str:
        return "SIV" if e.training_date == r.w.siv_date else "site training"

    rows = [
        [
            e.name or "",
            f"Protocol v{e.protocol_version} training ({kind(e)})",
            r.d(e.training_date),
            e.name or "",
        ]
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
        para(CLIA_TITLES[f.certificate_type or "accreditation"], H1),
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
        [
            i.asset_id or "",
            i.description or "",
            i.serial_number or "",
            (i.kind or "").replace("_", " "),
            "Research clinic",
        ]
        for i in f.items
    ]
    return [
        para("STUDY EQUIPMENT INVENTORY", H1),
        para(r.w.site_name, H2),
        grid(["Asset ID", "Description", "Serial", "Type", "Location"], rows),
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


def sponsor_requirements(r: Renderer, f: SponsorRequirements) -> list:
    w = r.w
    rows = [
        [
            "Investigator CV",
            f"Signed and dated by the investigator within {f.cv_max_age_months} months of the site activation date.",
        ],
        [
            "GCP training",
            f"A GCP certificate that prints no expiration date is valid for {f.gcp_validity_months} months from the "
            "completion date. A certificate that prints an expiration date is valid through that date.",
        ],
        ["Delegation of authority", "Every person who performs study tasks is on the delegation log."],
        ["Regulatory binder", "The binder is complete for the sponsor's activation review before IP is shipped."],
    ]
    return [
        para(f.sponsor or "", H2),
        para("SITE ACTIVATION REQUIREMENTS", H1),
        kv([("Protocol", f.protocol_number or ""), ("Issued to", w.site_name)]),
        para(
            "These requirements apply to this study and are stricter than, or in addition to, the minimum set by "
            "regulation. The sponsor reviews the regulatory binder against them before issuing the activation notice."
        ),
        grid(["Item", "Sponsor requirement"], rows),
    ]


RENDERERS = {
    SponsorRequirements: sponsor_requirements,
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
    **STARTUP_RENDERERS,
}


class NumberedCanvas(canvas.Canvas):
    """Prints "Page n of N" and a running header, which needs the page count before the first page is saved."""

    header = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved: list[dict] = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            self.setFont("Helvetica", 7)
            self.setFillColor(colors.grey)
            self.drawRightString(7.75 * inch, 0.5 * inch, f"Page {self._pageNumber} of {total}")
            if self.header:
                self.drawString(0.75 * inch, 10.5 * inch, self.header)
            super().showPage()
        super().save()


def running_header(facts) -> str:
    number = getattr(facts, "protocol_number", None) or ""
    if isinstance(facts, Protocol):
        return f"{number} | Clinical Study Protocol | Version {facts.version}"
    if isinstance(facts, ConsentForm):
        return f"{number} | Informed Consent Form | Version {facts.version}"
    if isinstance(facts, InvestigatorBrochure):
        return f"{facts.product} | Investigator's Brochure | Edition {facts.edition}"
    return ""


# Neutral on purpose: marks the file as not a real record and says nothing about the case (synth/leaks.py).
SYNTHETIC_NOTICE = "Synthetic record; not a real document"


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
        author="",
        subject=SYNTHETIC_NOTICE,
        creator="",
        keywords="",
    )
    header = running_header(doc.facts)
    pdf.build(flowables, canvasmaker=lambda *a, **k: type("Canvas", (NumberedCanvas,), {"header": header})(*a, **k))

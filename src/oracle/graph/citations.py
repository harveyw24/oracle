"""Primary sources for each requirement, so a reviewer can read the rule where it is written.

Kinds say how much weight a source carries: a regulation binds, a guideline is FDA-adopted or ICH guidance, a policy
binds a funder's or sponsor's trials, and practice is a published audit finding or convention with no rule behind it.
"""

from dataclasses import asdict, dataclass
from typing import Literal

type Kind = Literal["regulation", "guideline", "policy", "practice"]


@dataclass(frozen=True)
class Citation:
    kind: Kind
    title: str
    locator: str
    url: str


def cfr(title: int, section: str, locator: str = "") -> Citation:
    part = section.split("(")[0]
    return Citation(
        "regulation", f"{title} CFR {section}", locator, f"https://www.law.cornell.edu/cfr/text/{title}/{part}"
    )


E6 = "https://database.ich.org/sites/default/files/ICH%20E6(R3)_Step4_FinalConsolidatedGuideline_2026_0616_.pdf"


def e6(locator: str) -> Citation:
    return Citation("guideline", "ICH E6(R3) Good Clinical Practice (consolidated, 16 Jun 2026)", locator, E6)


def appendix_c(record: str) -> Citation:
    return e6(f'Appendix C, Essential Records Table, pp. 79-81: "{record}"')


FAQ_1572 = "https://www.fda.gov/media/78830/download"


FAQ_TITLE = "FDA Information Sheet Guidance: FAQ, Statement of Investigator (Form FDA 1572)"


def faq_1572(locator: str) -> Citation:
    return Citation("guideline", FAQ_TITLE, locator, FAQ_1572)


FINANCIAL = Citation(
    "guideline",
    "FDA Guidance: Financial Disclosure by Clinical Investigators",
    "",
    "https://www.fda.gov/media/85293/download",
)
NCI_AUDIT = Citation(
    "policy",
    "NCI CTMB, NCTN Auditing Guidelines (15 Aug 2025)",
    "sections 5.1-5.2.6, delegation of tasks log",
    "https://dctd.cancer.gov/research/ctep-trials/for-sites/nctn-auditing.pdf",
)
NIH_GCP = Citation(
    "policy",
    "NIH NOT-OD-16-148, Policy on Good Clinical Practice Training",
    "refresher at least every three years",
    "https://grants.nih.gov/grants/guide/notice-files/NOT-OD-16-148.html",
)
TRANSCELERATE = Citation(
    "practice",
    "TransCelerate GCP mutual recognition (CTTI GCP meeting slides)",
    "",
    "https://ctti-clinicaltrials.org/wp-content/uploads/2021/07/CTTI_GCP_Meeting_Jacobsen.pdf",
)
ADVARRA = Citation(
    "practice",
    "Advarra, Key Items Auditors Look for When Reviewing an Investigator Site File (2024)",
    "",
    "https://www.advarra.com/?p=14705",
)
ACRP = Citation(
    "practice",
    "ACRP, Revisiting the Form FDA 1572 (2019)",
    "",
    "https://acrpnet.org/2019/04/revisiting-the-form-fda-1572/",
)
CV_POLICY = Citation(
    "practice",
    "USDM, Do regulations require a CV to be updated every two years? (2022)",
    "FDA does not require CV updates or signatures; sponsors often do",
    "https://www.usdm.com/resources/blogs/gcp-investigators-do-regulations-require-a-cv-to-be-updated-every-two-years",
)
CLIA = Citation(
    "regulation",
    "CMS, CLIA Certification Quick Start Guide (42 CFR 493)",
    "certificates are valid for two years",
    "https://www.cms.gov/files/document/clia-certification-quick-start-guide.pdf",
)
EMA_FINDINGS = Citation(
    "practice",
    "EMA GCP Inspectors Working Group annual report (2013)",
    'document control findings: "lack of version/date on the document"',
    "https://www.ema.europa.eu/en/documents/report/annual-report-good-clinical-practice-inspectors-working-group-2013_en.pdf",
)

IRB_APPROVAL = cfr(21, "312.66", "investigator assures IRB review and approval; no changes without IRB approval")
E6_IRB = e6("Annex 1, section 2.4.2: dated IRB approval before initiating the trial")
E6_QUALIFIED = e6("Annex 1, section 2.3: investigator ensures delegated persons are qualified and trained")
FORM_1572 = cfr(21, "312.53(c)(1)", "sponsor obtains a signed Form FDA 1572 before the investigator participates")
LICENSE = (ADVARRA, ACRP)

QUALIFICATIONS = appendix_c("Relevant documents evidencing qualifications of investigator(s) and sub-investigator(s)")
DELEGATION = appendix_c("Documentation of delegation of trial-related activities by the investigator")
TRAINING = appendix_c("Trial-specific training records")
LAB_CERT = appendix_c(
    "Certification or accreditation or other documentation ... to confirm the suitability of ... tests"
)
RANGES = appendix_c("Normal value(s)/range(s) for medical/laboratory/technical procedure(s) and/or test(s)")
EQUIPMENT = appendix_c("Records demonstrating fitness for purpose (e.g., maintenance and calibration) for equipment")
SUB_I = faq_1572("sub-investigators: individuals who make a direct and significant contribution to the data")
SECTION_4 = faq_1572('Section 4: labs "directly contributing to or supporting the clinical study"')

CITATIONS: dict[str, tuple[Citation, ...]] = {
    "cv.missing": (
        cfr(21, "312.53(c)(2)", "curriculum vitae showing the investigator's qualifications"),
        QUALIFICATIONS,
    ),
    "cv.unsigned": (CV_POLICY, ACRP),
    "cv.stale": (CV_POLICY, ACRP),
    "license.missing": LICENSE,
    "license.state_mismatch": LICENSE,
    "license.expired": LICENSE,
    "financial_disclosure.missing": (cfr(21, "54.4"), cfr(21, "312.53(c)(4)"), FINANCIAL),
    "training.gcp_missing": (NIH_GCP, TRANSCELERATE),
    "training.gcp_expired": (NIH_GCP, TRANSCELERATE),
    "training.protocol_missing": (TRAINING, E6_QUALIFIED),
    "training.protocol_version_outdated": (TRAINING, ADVARRA),
    "training.after_delegation_start": (E6_QUALIFIED, NCI_AUDIT),
    "training.before_irb_approval": (IRB_APPROVAL, ADVARRA),
    "delegation.log_missing": (DELEGATION, e6("Annex 1, section 2.3.3: documentation of delegation")),
    "delegation.pi_authorization_missing": (DELEGATION, NCI_AUDIT),
    "delegation.authorized_after_start": (NCI_AUDIT, E6_QUALIFIED),
    "delegation.task_outside_role": (SUB_I, E6_QUALIFIED),
    "planned.log_resignature": (NCI_AUDIT,),
    "planned.licensed_task_license": LICENSE,
    "planned.investigator_tasks_on_1572": (faq_1572("Section 6, sub-investigators"), FORM_1572),
    "form1572.missing": (FORM_1572, faq_1572("who must sign a 1572")),
    "form1572.unsigned": (faq_1572('Section 10: "must be signed and dated by the investigator"'), FORM_1572),
    "form1572.signer_mismatch": (faq_1572("Section 1 names the investigator who signs Section 10"), ACRP),
    "form1572.protocol_mismatch": (faq_1572("a new 1572 for each protocol"), FORM_1572),
    "form1572.irb_mismatch": (faq_1572("Section 5, the IRB responsible for review"), FORM_1572),
    "form1572.lab_not_listed": (SECTION_4, FORM_1572),
    "form1572.subinvestigator_not_listed": (faq_1572("Section 6, sub-investigators"), FORM_1572),
    "identity.staff_name_mismatch": (faq_1572("Section 1 uses the investigator's full legal name"), ACRP),
    "pi.identity_mismatch": (faq_1572("Section 1 uses the investigator's full legal name"), ACRP),
    "ib.missing": (
        cfr(21, "312.55", "sponsor gives each investigator the Investigator's Brochure"),
        appendix_c("Investigator's Brochure or basic product information brochure"),
    ),
    "protocol.missing": (appendix_c("Signed protocol and subsequent amendments during the trial"),),
    "protocol.signature_missing": (
        e6("Annex 1, section 2.5.1: the investigator signs the protocol"),
        appendix_c("Signed protocol and subsequent amendments during the trial"),
    ),
    "document.version_missing": (EMA_FINDINGS,),
    "irb.approval_missing": (
        IRB_APPROVAL,
        cfr(21, "56.103(a)"),
        E6_IRB,
        appendix_c("Dated, documented approval/favourable opinion of IRB/IEC"),
    ),
    "irb.protocol_version_not_approved": (IRB_APPROVAL, E6_IRB),
    "irb.approval_expired": (cfr(21, "56.109(f)", "continuing review at least once per year"), IRB_APPROVAL),
    "irb.site_mismatch": (E6_IRB, IRB_APPROVAL),
    "irb.consent_version_not_approved": (
        cfr(21, "50.27(a)", "consent documented on the IRB-approved written form"),
        appendix_c("Sample of information given to trial participants"),
    ),
    "lab.certificate_missing": (LAB_CERT, CLIA),
    "lab.certificate_expired": (CLIA, LAB_CERT),
    "lab.identity_mismatch": (faq_1572("Section 4, name and address of each clinical laboratory"),),
    "lab.normal_ranges_missing": (RANGES,),
    "lab.normal_ranges_wrong_lab": (RANGES, faq_1572("Section 4, clinical laboratories")),
    "planned.ranges_not_superseded": (ADVARRA,),
    "planned.lab_director_qualification": (cfr(42, "493.1443", "laboratory director qualifications"),),
    "planned.lab_director_signature": (CLIA,),
    "equipment.calibration_missing": (EQUIPMENT,),
    "equipment.calibration_overdue": (EQUIPMENT,),
    "equipment.id_mismatch": (EQUIPMENT,),
}
FAMILY = {
    "irb": "irb.approval_missing",
    "protocol": "protocol.missing",
    "form1572": "form1572.missing",
    "pi": "pi.identity_mismatch",
    "ib": "ib.missing",
    "cv": "cv.missing",
    "license": "license.missing",
    "financial_disclosure": "financial_disclosure.missing",
    "delegation": "delegation.log_missing",
    "training": "training.protocol_missing",
    "lab": "lab.certificate_missing",
    "document": "document.version_missing",
    "identity": "identity.staff_name_mismatch",
    "equipment": "equipment.calibration_missing",
}
ALIASES = {"_expiring_soon": "_expired", "_due_soon": "_overdue"}


def citations(key: str) -> tuple[Citation, ...]:
    for short, long in ALIASES.items():
        key = key.replace(short, long)
    if key in CITATIONS:
        return CITATIONS[key]
    return CITATIONS[FAMILY[key.split(".", 1)[0]]]


def citation_payload(key: str) -> list[dict]:
    return [asdict(c) for c in citations(key)]


def citation_text(key: str) -> str:
    return "; ".join(f"{c.title}{f', {c.locator}' if c.locator else ''} <{c.url}>" for c in citations(key))

"""Primary sources that requirements cite, so a reviewer can read the rule where it is written.

Kinds say how much weight a source carries: a regulation binds, a guideline is FDA-adopted or ICH guidance, a policy
binds a funder's or sponsor's trials, and practice is a published audit finding or convention with no rule behind it.
"""

from dataclasses import dataclass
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

IRB_COMPOSITION = cfr(
    21,
    "56.107",
    "at least five members; at least one scientific and one nonscientific member; at least one member not "
    "otherwise affiliated with the institution",
)
RECRUITING = Citation(
    "guideline",
    "FDA Information Sheet: Recruiting Study Subjects",
    '"Advertisements should be reviewed and approved by the IRB as part of the package for initial review"',
    "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/recruiting-study-subjects",
)
LABEL_STATEMENT = cfr(
    21, "312.6(a)", '"Caution: New Drug--Limited by Federal (or United States) law to investigational use."'
)
E6_UNBLINDING = e6(
    "Annex 1, section 2.11: the investigator should be prepared and capable from the start of the trial to perform "
    "unblinding without undue delay"
)
E6_AGREEMENTS = e6(
    "Annex 1, section 3.6.1: agreements with the investigator/institution documented prior to initiating"
)
E6_SYSTEM_TRAINING = e6(
    "Annex 1, section 4.3.2: those using computerised systems are appropriately trained in their use"
)
SITE_ACTIVATION_POLICY = Citation(
    "practice",
    "NCI CCR, Clinical Site Activation Policy 206 R5",
    "a site is activated after all pertinent agreements have been fully executed",
    "https://ccrod.cancer.gov/confluence/download/attachments/195297678/206%20R5%20Clinical%20Site%20Activation%20Policy.pdf",
)
SYSTEM_ACCESS_PRACTICE = Citation(
    "practice",
    "Oracle InForm User Management Tool: regulatory requirements",
    "a user is marked trained before account details are distributed",
    "https://docs.oracle.com/en/industries/life-sciences/user-management-tool/user-guide/regulatory-requirements-umt.html",
)
NCI_TASK_LOG = Citation(
    "policy",
    "NCI DCP CP-CTNet Delegation of Tasks Log (master task list)",
    "task codes with the registration types each may be delegated to; tasks are held only by the roles listed",
    "https://www.prevention.cancer.gov/sites/default/files/2023-02/CP-CTNet-Delegation-Tasks-Log.docx",
)
IP_DISPOSITION = cfr(
    21,
    "312.62(a)",
    "investigator keeps adequate records of the disposition of the drug, including dates, quantity and use by subjects",
)
CTMB_DARF = Citation(
    "policy",
    "NCI CTMB, NCTN Auditing Guidelines, summary of changes (25 Aug 2025)",
    "DARFs completely and correctly filled out, protocol- and agent-specific, kept as the primary transaction record",
    "https://dctd.cancer.gov/research/ctep-trials/for-sites/quality-assurance/nctn-auditing-guidelines-changes.pdf",
)
IP_ACCOUNTABILITY = appendix_c("Investigational product(s) accountability at investigator site")
PROMPT_IRB_REPORT = cfr(
    21,
    "312.66",
    "investigator promptly reports to the IRB all changes in the research activity and all unanticipated problems",
)
IRB_NONCOMPLIANCE = cfr(
    21,
    "56.108(b)",
    "IRB procedures for prompt reporting of unanticipated problems and serious or continuing noncompliance",
)
E6_PROMPT_REPORT = e6(
    "1.4.8 and 2.5.3: the investigator documents all protocol deviations and promptly reports those the IRB/IEC names"
)
FDA_INVESTIGATOR_RESPONSIBILITIES = "FDA Guidance for Industry: Investigator Responsibilities (Oct 2009)"
FDA_INVESTIGATOR_URL = "https://www.fda.gov/media/77765/download"
DELEGATE_QUALIFIED = Citation(
    "guideline",
    FDA_INVESTIGATOR_RESPONSIBILITIES,
    "III.A.1: the investigator ensures any individual to whom a task is delegated is qualified by education, training "
    "and experience to perform it",
    FDA_INVESTIGATOR_URL,
)
SPONSOR_TRAINING_RECEIVED = Citation(
    "guideline",
    FDA_INVESTIGATOR_RESPONSIBILITIES,
    "III.A.2: the investigator ensures staff receive the sponsor's training pertinent to their role",
    FDA_INVESTIGATOR_URL,
)
E6_DELEGATED_QUALIFIED = e6(
    "2.3.2: persons delegated trial-related activities are appropriately qualified and adequately informed"
)
E6_DELEGATION_RECORD = e6("2.3.3: a record is maintained of the persons to whom trial-related activities are delegated")
E6_IP_MANAGEMENT = e6("2.10.1: responsibility for investigational product management rests with the investigator")
SUPERVISED_DRUG_USE = cfr(
    21,
    "312.61",
    "the drug is administered only under the investigator's supervision and supplied only to persons authorized",
)

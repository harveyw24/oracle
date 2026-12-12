import re
from enum import StrEnum

from pydantic import BaseModel

from oracle.binder import Binder, protocol_key
from oracle.documents import DocType, Document, Form1572, Protocol
from oracle.graph.contract import Rule
from oracle.graph.requirements import RULES

TAXONOMY_VERSION = "oracle-binder-v1"
TAXONOMY_SOURCE = "https://evs.nci.nih.gov/ftp1/CDISC/TMF/TMF%20Terminology.txt"
TMF_TERMS: dict[DocType, tuple[str, ...]] = {
    DocType.PROTOCOL: ("C25320",),
    DocType.PROTOCOL_SIGNATURE_PAGE: ("C115719", "C115718"),
    DocType.INVESTIGATOR_BROCHURE: ("C115526",),
    DocType.FORM_1572: ("C54623",),
    DocType.CV: ("C115487", "C115488", "C207183"),
    DocType.FINANCIAL_DISCLOSURE: ("C207185",),
    DocType.DELEGATION_LOG: ("C115673",),
    DocType.TRAINING_LOG: ("C115674",),
    DocType.GCP_CERTIFICATE: ("C115674",),
    DocType.LAB_CERTIFICATE: ("C207194",),
    DocType.LAB_NORMAL_RANGES: ("C71474",),
}

STRUCTURE = "docs/research/verified/ebinder-structure.md"
FAILURES = "docs/research/verified/failure-modes.md"
FDA_1572 = "https://www.fda.gov/media/78830/download"
IND_NUMBER = re.compile(r"(?:IND(?:\s+(?:no\.?|number))?\s*[#:\-]?\s*)?(\d+|\d{1,3}(?:,\d{3})+)", re.I)
SOURCES = {
    "irb": f"{STRUCTURE}#35-irb-approval-central-irb",
    "protocol": f"{STRUCTURE}#37-protocol-title-page-and-investigator-signature-page",
    "form1572": FDA_1572,
    "pi": f"{STRUCTURE}#31-form-fda-1572-s2--form-s3--faq-s9--31253c",
    "ib": f"{STRUCTURE}#38-investigators-brochure-acknowledgement",
    "cv": f"{STRUCTURE}#33-investigator-cv",
    "license": f"{STRUCTURE}#34-state-medical-license-and-verification-printout",
    "financial_disclosure": "https://www.fda.gov/media/85293/download",
    "delegation": f"{STRUCTURE}#311-delegation-of-authority-log-nidcr-dor-v50-s20",
    "training": f"{STRUCTURE}#319-validity-quick-table",
    "lab": f"{FAILURES}#1-ranked-taxonomy-of-failure-modes",
    "document": f"{FAILURES}#1-ranked-taxonomy-of-failure-modes",
    "identity": f"{FAILURES}#1-ranked-taxonomy-of-failure-modes",
    "equipment": f"{STRUCTURE}#316-equipment-calibration-and-maintenance",
}


class ProfileId(StrEnum):
    AUTO = "auto"
    US_IND = "us-ind"
    US_NON_IND = "us-non-ind"


class Profile(BaseModel, frozen=True):
    id: ProfileId
    version: int
    description: str
    under_ind: bool
    checks: tuple[str, ...]

    @property
    def rules(self) -> tuple[Rule, ...]:
        return tuple(rule for rule in RULES if rule.check in self.checks)


PROFILES = {
    ProfileId.US_IND: Profile(
        id=ProfileId.US_IND,
        version=1,
        description="US single-site, sponsor-led interventional drug study under an IND",
        under_ind=True,
        checks=tuple(sorted({rule.check for rule in RULES})),
    ),
    ProfileId.US_NON_IND: Profile(
        id=ProfileId.US_NON_IND,
        version=1,
        description="US single-site interventional drug study confirmed to run without an IND",
        under_ind=False,
        checks=tuple(sorted({rule.check for rule in RULES if not rule.requires_ind})),
    ),
}


class ProfileSelection(BaseModel):
    profile: Profile | None = None
    evidence: list[str] = []
    issue: str | None = None


def select_profile(documents: list[Document], choice: ProfileId) -> ProfileSelection:
    binder = Binder(documents)
    protocols = binder.of(Protocol)
    protocol_claims = {
        doc.path: protocol_key(number)
        for doc in documents
        if not isinstance(doc.facts, Form1572)
        and (number := (getattr(doc.facts, "protocol_number", None) or "").strip())
    }
    if len(set(protocol_claims.values())) > 1:
        return ProfileSelection(
            evidence=sorted(protocol_claims),
            issue="The binder contains multiple protocol numbers. Confirm the study and audit its binder separately.",
        )

    ind_evidence = []
    for doc, protocol in protocols:
        number = IND_NUMBER.fullmatch((protocol.ind_number or "").strip())
        if number and number[1].replace(",", "").strip("0"):
            ind_evidence.append(doc.path)
    if choice == ProfileId.US_NON_IND and ind_evidence:
        return ProfileSelection(
            evidence=ind_evidence,
            issue="A protocol identifies an IND. Confirm the study classification before using the non-IND profile.",
        )
    if choice != ProfileId.AUTO:
        return ProfileSelection(profile=PROFILES[choice], evidence=ind_evidence)
    if ind_evidence:
        return ProfileSelection(profile=PROFILES[ProfileId.US_IND], evidence=ind_evidence)
    return ProfileSelection(
        evidence=[doc.path for doc, _ in protocols],
        issue="The protocol does not establish the profile. Confirm the study scope and select us-ind or us-non-ind.",
    )


def requirement_source(check: str) -> str:
    return SOURCES[check.split(".", 1)[0]]

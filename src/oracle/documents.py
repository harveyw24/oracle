"""Typed facts for each eBinder document type.

The generator renders these facts into PDFs and keeps them as ground truth.
The extractor asks an LLM to fill the same models from PDF text.
"""

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field


class DocType(StrEnum):
    PROTOCOL = "protocol"
    PROTOCOL_SIGNATURE_PAGE = "protocol_signature_page"
    INVESTIGATOR_BROCHURE = "investigator_brochure"
    IRB_LETTER = "irb_letter"
    CONSENT_FORM = "consent_form"
    FORM_1572 = "form_1572"
    CV = "cv"
    MEDICAL_LICENSE = "medical_license"
    GCP_CERTIFICATE = "gcp_certificate"
    FINANCIAL_DISCLOSURE = "financial_disclosure"
    DELEGATION_LOG = "delegation_log"
    TRAINING_LOG = "training_log"
    LAB_CERTIFICATE = "lab_certificate"
    LAB_NORMAL_RANGES = "lab_normal_ranges"
    EQUIPMENT_INVENTORY = "equipment_inventory"
    EQUIPMENT_CALIBRATION = "equipment_calibration"
    SPONSOR_REQUIREMENTS = "sponsor_requirements"
    OTHER = "other"


class Role(StrEnum):
    PRINCIPAL_INVESTIGATOR = "principal_investigator"
    SUB_INVESTIGATOR = "sub_investigator"
    COORDINATOR = "coordinator"
    NURSE = "nurse"
    PHARMACIST = "pharmacist"
    LAB_TECHNICIAN = "lab_technician"
    OTHER = "other"


INVESTIGATOR_ROLES = {Role.PRINCIPAL_INVESTIGATOR, Role.SUB_INVESTIGATOR}
TASKS = {
    "A": "Obtain informed consent",
    "B": "Determine eligibility",
    "C": "Medical history / physical exam",
    "D": "AE assessment and causality",
    "E": "Prescribe study drug",
    "F": "Review lab and ECG results",
    "G": "CRF completion",
    "H": "Query resolution",
    "I": "Regulatory file maintenance",
    "J": "Vital signs and bedside measurements",
    "K": "Specimen collection, processing and storage",
    "L": "Study drug administration",
    "M": "IP receipt, storage and accountability",
    "N": "Randomization / IWRS",
    "O": "Specimen shipping",
}
INVESTIGATOR_TASKS = {"D", "E"}


class EquipmentKind(StrEnum):
    ECG = "ecg"
    CENTRIFUGE = "centrifuge"
    FREEZER = "freezer"
    REFRIGERATOR = "refrigerator"
    SCALE = "scale"
    BP_MONITOR = "bp_monitor"
    INFUSION_PUMP = "infusion_pump"
    OTHER = "other"


class IrbReview(StrEnum):
    INITIAL = "initial"
    AMENDMENT = "amendment"
    CONTINUING_REVIEW = "continuing_review"


class IrbDetermination(StrEnum):
    APPROVED = "approved"
    SUBMISSION_ACKNOWLEDGED = "submission_acknowledged"
    MODIFICATIONS_REQUIRED = "modifications_required"
    OTHER = "other"


class Signature(BaseModel):
    signed: bool = Field(
        description="True only if a signature is present (handwritten mark, /s/ name, or an "
        "electronic-signature statement). A blank signature line is False."
    )
    signer: str | None = None
    signed_date: date | None = None


class Address(BaseModel):
    line: str | None = None
    city: str | None = None
    state: str | None = Field(None, description="Two-letter US state code")
    zip: str | None = None


class NamedSite(BaseModel):
    name: str | None = None
    address: Address | None = None


class Protocol(BaseModel):
    doc_type: Literal[DocType.PROTOCOL] = DocType.PROTOCOL
    protocol_number: str | None = None
    title: str | None = None
    version: str | None = Field(None, description="Version number only, e.g. '2.0'")
    version_date: date | None = None
    sponsor: str | None = None
    ind_number: str | None = Field(None, description="IND number if the study is under an IND, else null")
    phase: str | None = None
    central_laboratory: str | None = None
    local_lab_tests: list[str] = Field(
        default_factory=list,
        description="Tests the protocol assigns to the site's local laboratory (eligibility and safety), as named",
    )
    central_lab_tests: list[str] = Field(
        default_factory=list, description="Tests the protocol assigns to the central laboratory, as named"
    )
    required_equipment: list[EquipmentKind] = Field(
        default_factory=list, description="Equipment the protocol procedures require at the site"
    )


class ProtocolSignaturePage(BaseModel):
    doc_type: Literal[DocType.PROTOCOL_SIGNATURE_PAGE] = DocType.PROTOCOL_SIGNATURE_PAGE
    protocol_number: str | None = None
    protocol_version: str | None = None
    investigator_name: str | None = None
    signature: Signature | None = None


class InvestigatorBrochure(BaseModel):
    doc_type: Literal[DocType.INVESTIGATOR_BROCHURE] = DocType.INVESTIGATOR_BROCHURE
    product: str | None = None
    edition: str | None = None
    edition_date: date | None = None


class IrbLetter(BaseModel):
    doc_type: Literal[DocType.IRB_LETTER] = DocType.IRB_LETTER
    irb_name: str | None = None
    determination: IrbDetermination | None = None
    review: IrbReview | None = None
    protocol_number: str | None = None
    approved_protocol_version: str | None = None
    approved_consent_versions: list[str] = Field(default_factory=list)
    investigator_name: str | None = None
    site_name: str | None = None
    letter_date: date | None = None
    approval_date: date | None = None
    expiration_date: date | None = Field(
        None, description="Approval expiration or continuing review due date, if this letter states one"
    )
    signature: Signature | None = None


class ConsentForm(BaseModel):
    doc_type: Literal[DocType.CONSENT_FORM] = DocType.CONSENT_FORM
    protocol_number: str | None = None
    version: str | None = None
    version_date: date | None = None
    irb_approval_stamp_date: date | None = None


class Form1572(BaseModel):
    doc_type: Literal[DocType.FORM_1572] = DocType.FORM_1572
    investigator_name: str | None = None
    investigator_address: Address | None = None
    facility: NamedSite | None = None
    laboratories: list[NamedSite] = Field(default_factory=list, description="Section 4 laboratories")
    irb: NamedSite | None = None
    sub_investigators: list[str] = Field(default_factory=list, description="Section 6 names")
    protocol_number: str | None = None
    signature: Signature | None = None


class CurriculumVitae(BaseModel):
    doc_type: Literal[DocType.CV] = DocType.CV
    person_name: str | None = None
    degrees: list[str] = Field(default_factory=list)
    current_position: str | None = None
    signature: Signature | None = None


class MedicalLicense(BaseModel):
    doc_type: Literal[DocType.MEDICAL_LICENSE] = DocType.MEDICAL_LICENSE
    person_name: str | None = None
    license_number: str | None = None
    state: str | None = Field(None, description="Two-letter US state code")
    status: str | None = None
    issue_date: date | None = None
    expiration_date: date | None = None


class GcpCertificate(BaseModel):
    doc_type: Literal[DocType.GCP_CERTIFICATE] = DocType.GCP_CERTIFICATE
    person_name: str | None = None
    course: str | None = None
    provider: str | None = None
    completion_date: date | None = None
    expiration_date: date | None = None


class FinancialDisclosure(BaseModel):
    doc_type: Literal[DocType.FINANCIAL_DISCLOSURE] = DocType.FINANCIAL_DISCLOSURE
    person_name: str | None = None
    protocol_number: str | None = None
    has_disclosable_interest: bool | None = None
    signature: Signature | None = None


class DelegationEntry(BaseModel):
    name: str | None = None
    role: Role | None = None
    tasks: list[str] = Field(default_factory=list)
    start_date: date | None = None
    end_date: date | None = None
    staff_signed: bool | None = None
    pi_authorized: bool | None = Field(None, description="PI initials or authorization date present for this row")
    pi_authorized_on: date | None = Field(None, description="Date beside the PI's initials, if any")


class DelegationLog(BaseModel):
    doc_type: Literal[DocType.DELEGATION_LOG] = DocType.DELEGATION_LOG
    protocol_number: str | None = None
    site: NamedSite | None = None
    principal_investigator: str | None = None
    entries: list[DelegationEntry] = Field(default_factory=list)


class TrainingEntry(BaseModel):
    name: str | None = None
    protocol_version: str | None = None
    training_date: date | None = None


class TrainingLog(BaseModel):
    doc_type: Literal[DocType.TRAINING_LOG] = DocType.TRAINING_LOG
    protocol_number: str | None = None
    entries: list[TrainingEntry] = Field(default_factory=list)


class LabCertificate(BaseModel):
    doc_type: Literal[DocType.LAB_CERTIFICATE] = DocType.LAB_CERTIFICATE
    laboratory: NamedSite | None = None
    certifier: Literal["CLIA", "CAP"] | None = None
    certificate_type: Literal["waiver", "compliance", "accreditation"] | None = Field(
        None, description="CLIA certificate type printed on a CLIA certificate; null for a CAP certificate"
    )
    certificate_number: str | None = None
    effective_date: date | None = None
    expiration_date: date | None = None


class LabNormalRanges(BaseModel):
    doc_type: Literal[DocType.LAB_NORMAL_RANGES] = DocType.LAB_NORMAL_RANGES
    laboratory_name: str | None = None
    effective_date: date | None = None
    analytes: list[str] = Field(default_factory=list)


class InventoryItem(BaseModel):
    asset_id: str | None = None
    kind: EquipmentKind | None = None
    description: str | None = None
    serial_number: str | None = None


class EquipmentInventory(BaseModel):
    doc_type: Literal[DocType.EQUIPMENT_INVENTORY] = DocType.EQUIPMENT_INVENTORY
    items: list[InventoryItem] = Field(default_factory=list)


class EquipmentCalibration(BaseModel):
    doc_type: Literal[DocType.EQUIPMENT_CALIBRATION] = DocType.EQUIPMENT_CALIBRATION
    asset_id: str | None = None
    kind: EquipmentKind | None = None
    serial_number: str | None = None
    calibration_date: date | None = None
    next_due_date: date | None = None
    passed: bool | None = None


class SponsorRequirements(BaseModel):
    doc_type: Literal[DocType.SPONSOR_REQUIREMENTS] = DocType.SPONSOR_REQUIREMENTS
    sponsor: str | None = None
    protocol_number: str | None = None
    cv_max_age_months: int | None = Field(
        None, description="Months before site activation within which an investigator CV must be signed and dated"
    )
    gcp_validity_months: int | None = Field(
        None, description="Months a GCP certificate with no printed expiration stays valid from completion"
    )


class Other(BaseModel):
    doc_type: Literal[DocType.OTHER] = DocType.OTHER
    description: str | None = None


Facts = Annotated[
    Protocol
    | ProtocolSignaturePage
    | InvestigatorBrochure
    | IrbLetter
    | ConsentForm
    | Form1572
    | CurriculumVitae
    | MedicalLicense
    | GcpCertificate
    | FinancialDisclosure
    | DelegationLog
    | TrainingLog
    | LabCertificate
    | LabNormalRanges
    | EquipmentInventory
    | EquipmentCalibration
    | SponsorRequirements
    | Other,
    Field(discriminator="doc_type"),
]

FACT_MODELS: dict[DocType, type[BaseModel]] = {
    model.model_fields["doc_type"].default: model for model in Facts.__origin__.__args__
}


class Document(BaseModel):
    path: str = Field(description="Path relative to the binder root")
    facts: Facts

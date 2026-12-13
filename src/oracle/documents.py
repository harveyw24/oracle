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
    IRB_ROSTER = "irb_roster"
    DATA_TOOL_SAMPLE = "data_tool_sample"
    PARTICIPANT_MATERIAL = "participant_material"
    ADVERTISEMENT = "advertisement"
    FINANCIAL_ARRANGEMENT = "financial_arrangement"
    INSURANCE_STATEMENT = "insurance_statement"
    AGREEMENT = "agreement"
    IP_HANDLING_INSTRUCTIONS = "ip_handling_instructions"
    SHIPMENT_RECORD = "shipment_record"
    UNBLINDING_PROCEDURE = "unblinding_procedure"
    SYSTEM_MANUAL = "system_manual"
    SYSTEM_TRAINING_LOG = "system_training_log"
    MONITORING_REPORT = "monitoring_report"
    IP_LABEL = "ip_label"
    IND_ACKNOWLEDGMENT = "ind_acknowledgment"
    CERTIFICATE_OF_ANALYSIS = "certificate_of_analysis"
    OTHER = "other"
    DELEGATION_TASK_MATRIX = "delegation_task_matrix"
    IP_ACCOUNTABILITY_LOG = "ip_accountability_log"
    DEVIATION_LOG = "deviation_log"
    IRB_CORRESPONDENCE_LOG = "irb_correspondence_log"
    TASK_CREDENTIAL = "task_credential"
    ACTIVITY_LOG = "activity_log"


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
SYSTEM_TASKS = {"IRT": ("N",), "EDC": ("G", "H")}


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
    component: Literal["main", "assent", "parental_permission", "translation", "short_form"] | None = Field(
        None,
        description="Which part of a consent version this document is: main (the full adult informed consent form), "
        "assent (a form for a child or minor), parental_permission (the parent or guardian's permission form or its "
        "signature page), translation (the consent in another language) or short_form; null when unclear",
    )
    language: str | None = Field(None, description="Language the document is written in, e.g. English or Spanish")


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


class CredentialRule(BaseModel):
    credential: str | None = Field(
        None,
        description="Credential the sponsor requires for staff, as the document names it, e.g. central laboratory "
        "processing certificate",
    )
    task: str | None = Field(
        None, description="The delegated task or role the credential is required for, as worded; null when not stated"
    )
    reissue_months: int | None = Field(None, description="Months after which the credential is reissued; null if none")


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
    deviation_report_days: int | None = Field(
        None, description="Days within which the site must report protocol deviations of the category below to the IRB"
    )
    deviation_report_day_basis: Literal["working", "calendar"] | None = Field(
        None, description="working for working or business days, calendar for calendar days or when unstated"
    )
    deviation_report_category: str | None = Field(
        None, description="Category of deviation the window covers, as the document words it, e.g. major, important"
    )
    deviation_report_from: Literal["awareness", "occurrence"] | None = Field(
        None, description="Whether the window runs from the site becoming aware of the deviation or from its occurrence"
    )
    credential_rules: list[CredentialRule] = Field(
        default_factory=list,
        description="Credentials the sponsor requires of staff who perform a task, each with the months after which it "
        "is reissued",
    )


class IrbMember(BaseModel):
    name: str | None = None
    degrees: str | None = None
    capacity: str | None = Field(None, description="Representative capacity, e.g. Chair, Physician, Community member")
    scientific: bool | None = Field(
        None, description="True if the member's primary concerns are scientific, False if nonscientific"
    )
    affiliated: bool | None = Field(None, description="True if affiliated with the IRB's institution")
    voting: bool | None = Field(None, description="True for a voting member, False for an alternate")


class IrbRoster(BaseModel):
    doc_type: Literal[DocType.IRB_ROSTER] = DocType.IRB_ROSTER
    irb_name: str | None = None
    effective_date: date | None = None
    members: list[IrbMember] = Field(default_factory=list)


class DataToolSample(BaseModel):
    doc_type: Literal[DocType.DATA_TOOL_SAMPLE] = DocType.DATA_TOOL_SAMPLE
    protocol_number: str | None = None
    tool_kind: str | None = Field(None, description="Case report form, participant diary or questionnaire")
    protocol_version: str | None = None
    version: str | None = None
    version_date: date | None = None
    forms: list[str] = Field(default_factory=list)


class ParticipantMaterial(BaseModel):
    doc_type: Literal[DocType.PARTICIPANT_MATERIAL] = DocType.PARTICIPANT_MATERIAL
    protocol_number: str | None = None
    title: str | None = None
    version: str | None = None
    version_date: date | None = None
    irb_approval_stamp_date: date | None = None


class Advertisement(BaseModel):
    doc_type: Literal[DocType.ADVERTISEMENT] = DocType.ADVERTISEMENT
    protocol_number: str | None = None
    medium: str | None = Field(None, description="Flyer, web posting or radio script")
    version: str | None = None
    version_date: date | None = None
    irb_approval_stamp_date: date | None = Field(
        None, description="Date of the IRB approval stamp printed on the advertisement, if any"
    )


class FinancialArrangement(BaseModel):
    doc_type: Literal[DocType.FINANCIAL_ARRANGEMENT] = DocType.FINANCIAL_ARRANGEMENT
    protocol_number: str | None = None
    sponsor: str | None = None
    institution: str | None = None
    budget_date: date | None = None
    per_participant_usd: int | None = None
    startup_fee_usd: int | None = None
    payment_terms: str | None = None


class InsuranceStatement(BaseModel):
    doc_type: Literal[DocType.INSURANCE_STATEMENT] = DocType.INSURANCE_STATEMENT
    protocol_number: str | None = None
    insured: str | None = None
    insurer: str | None = None
    policy_number: str | None = None
    issued_date: date | None = None
    coverage_start: date | None = None
    coverage_end: date | None = None
    per_occurrence_limit_usd: int | None = None


class Agreement(BaseModel):
    doc_type: Literal[DocType.AGREEMENT] = DocType.AGREEMENT
    kind: Literal["clinical_trial_agreement", "service_provider_agreement"] | None = None
    title: str | None = None
    protocol_number: str | None = None
    parties: list[str] = Field(default_factory=list)
    effective_date: date | None = None
    institution_signature: Signature | None = None
    counterparty_signature: Signature | None = None


class IpHandlingInstructions(BaseModel):
    doc_type: Literal[DocType.IP_HANDLING_INSTRUCTIONS] = DocType.IP_HANDLING_INSTRUCTIONS
    protocol_number: str | None = None
    version: str | None = None
    version_date: date | None = None
    storage: str | None = Field(None, description="Storage condition as written, e.g. 2-8 C refrigerated")


class ShipmentLine(BaseModel):
    item: str | None = None
    lot: str | None = None
    quantity: int | None = None
    expiry_date: date | None = None


class ShipmentRecord(BaseModel):
    doc_type: Literal[DocType.SHIPMENT_RECORD] = DocType.SHIPMENT_RECORD
    kind: Literal["investigational_product", "trial_materials"] | None = None
    protocol_number: str | None = None
    shipment_id: str | None = None
    carrier: str | None = None
    ship_date: date | None = None
    received_date: date | None = None
    received_by: str | None = None
    temperature_within_range: bool | None = None
    lines: list[ShipmentLine] = Field(default_factory=list)


class UnblindingProcedure(BaseModel):
    doc_type: Literal[DocType.UNBLINDING_PROCEDURE] = DocType.UNBLINDING_PROCEDURE
    protocol_number: str | None = None
    version: str | None = None
    version_date: date | None = None
    method: str | None = None
    emergency_phone: str | None = None


class SystemManual(BaseModel):
    doc_type: Literal[DocType.SYSTEM_MANUAL] = DocType.SYSTEM_MANUAL
    protocol_number: str | None = None
    system: Literal["IRT", "EDC"] | None = None
    version: str | None = None
    version_date: date | None = None


class SystemTrainingEntry(BaseModel):
    name: str | None = None
    system: Literal["IRT", "EDC"] | None = None
    training_date: date | None = None
    access_granted_date: date | None = None


class SystemTrainingLog(BaseModel):
    doc_type: Literal[DocType.SYSTEM_TRAINING_LOG] = DocType.SYSTEM_TRAINING_LOG
    protocol_number: str | None = None
    entries: list[SystemTrainingEntry] = Field(default_factory=list)


class MonitoringReport(BaseModel):
    doc_type: Literal[DocType.MONITORING_REPORT] = DocType.MONITORING_REPORT
    kind: Literal["site_selection", "initiation"] | None = None
    protocol_number: str | None = None
    visit_date: date | None = None
    report_date: date | None = None
    monitor: str | None = None
    attendees: list[str] = Field(default_factory=list)


class IpLabel(BaseModel):
    doc_type: Literal[DocType.IP_LABEL] = DocType.IP_LABEL
    protocol_number: str | None = None
    version_date: date | None = None
    caution_statement: bool | None = Field(
        None, description="True if the label prints the federal investigational-use caution statement"
    )


class IndAcknowledgment(BaseModel):
    doc_type: Literal[DocType.IND_ACKNOWLEDGMENT] = DocType.IND_ACKNOWLEDGMENT
    ind_number: str | None = None
    received_date: date | None = None
    letter_date: date | None = None
    may_proceed_date: date | None = None


class CertificateOfAnalysis(BaseModel):
    doc_type: Literal[DocType.CERTIFICATE_OF_ANALYSIS] = DocType.CERTIFICATE_OF_ANALYSIS
    lot: str | None = None
    release_date: date | None = None
    expiry_date: date | None = None


class TaskEligibility(BaseModel):
    code: str | None = Field(None, description="Task code as printed, e.g. A")
    task: str | None = None
    roles: list[Role] = Field(
        default_factory=list,
        description="Every role the task may be delegated to. Investigators means principal_investigator and "
        "sub_investigator; research coordinators means coordinator",
    )
    any_role: bool | None = Field(None, description="True if any delegated staff member may hold the task")


class DelegationTaskMatrix(BaseModel):
    doc_type: Literal[DocType.DELEGATION_TASK_MATRIX] = DocType.DELEGATION_TASK_MATRIX
    sponsor: str | None = None
    protocol_number: str | None = None
    tasks: list[TaskEligibility] = Field(default_factory=list)


class AccountabilityEntry(BaseModel):
    entry_date: date | None = None
    transaction: str | None = Field(None, description="Transaction as written, e.g. received, dispensed, returned")
    lot: str | None = None
    quantity_in: int | None = Field(None, description="Units added to stock on this row; null if blank")
    quantity_out: int | None = Field(None, description="Units removed from stock on this row; null if blank")
    balance: int | None = Field(None, description="Balance on hand printed on this row")
    reference: str | None = Field(None, description="Shipment, return or other reference id on the row")


class IpAccountabilityLog(BaseModel):
    doc_type: Literal[DocType.IP_ACCOUNTABILITY_LOG] = DocType.IP_ACCOUNTABILITY_LOG
    protocol_number: str | None = None
    agent: str | None = None
    entries: list[AccountabilityEntry] = Field(default_factory=list)


class DeviationEntry(BaseModel):
    reference: str | None = Field(None, description="Deviation reference as printed, e.g. DV-001")
    occurred: date | None = None
    aware: date | None = Field(None, description="Date the site became aware of the deviation")
    description: str | None = None
    category: str | None = Field(None, description="Classification as printed, e.g. Major or Minor")
    irb_reference: str | None = Field(
        None, description="Reference of the IRB submission that reported it; null when blank or a dash"
    )


class DeviationLog(BaseModel):
    doc_type: Literal[DocType.DEVIATION_LOG] = DocType.DEVIATION_LOG
    protocol_number: str | None = None
    entries: list[DeviationEntry] = Field(default_factory=list)


class IrbSubmission(BaseModel):
    reference: str | None = Field(None, description="Submission reference as printed, e.g. IRB-S1140")
    submitted: date | None = None
    type: str | None = Field(None, description="Type of submission as printed, e.g. Protocol deviation report")
    summary: str | None = Field(None, description="Summary as printed, including any deviation reference it names")


class IrbCorrespondenceLog(BaseModel):
    doc_type: Literal[DocType.IRB_CORRESPONDENCE_LOG] = DocType.IRB_CORRESPONDENCE_LOG
    protocol_number: str | None = None
    entries: list[IrbSubmission] = Field(default_factory=list)


class TaskCredential(BaseModel):
    doc_type: Literal[DocType.TASK_CREDENTIAL] = DocType.TASK_CREDENTIAL
    person_name: str | None = None
    credential: str | None = Field(None, description="Credential or certification title as printed")
    scope: str | None = Field(None, description="Task, module or procedure the credential covers, as printed")
    issuer: str | None = None
    issued_date: date | None = None
    expiration_date: date | None = Field(None, description="Date it expires, if one is printed; otherwise null")


class ActivityEntry(BaseModel):
    entry_date: date | None = None
    performed_by: str | None = Field(
        None, description="Who did it, as printed: initials or a name. Not the verifier or reviewer"
    )
    activity: str | None = None


class ActivityLog(BaseModel):
    doc_type: Literal[DocType.ACTIVITY_LOG] = DocType.ACTIVITY_LOG
    log_kind: str | None = Field(None, description="What the log records, from its title, e.g. IP handling log")
    task: str | None = Field(None, description="The study task the log records, when it names one")
    protocol_number: str | None = None
    entries: list[ActivityEntry] = Field(default_factory=list)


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
    | IrbRoster
    | DataToolSample
    | ParticipantMaterial
    | Advertisement
    | FinancialArrangement
    | InsuranceStatement
    | Agreement
    | IpHandlingInstructions
    | ShipmentRecord
    | UnblindingProcedure
    | SystemManual
    | SystemTrainingLog
    | MonitoringReport
    | IpLabel
    | IndAcknowledgment
    | CertificateOfAnalysis
    | Other
    | DelegationTaskMatrix
    | IpAccountabilityLog
    | DeviationLog
    | IrbCorrespondenceLog
    | TaskCredential
    | ActivityLog,
    Field(discriminator="doc_type"),
]

START_UP_RECORDS = (
    IrbRoster,
    DataToolSample,
    ParticipantMaterial,
    Advertisement,
    FinancialArrangement,
    InsuranceStatement,
    Agreement,
    IpHandlingInstructions,
    ShipmentRecord,
    UnblindingProcedure,
    SystemManual,
    SystemTrainingLog,
    MonitoringReport,
    IpLabel,
    IndAcknowledgment,
    CertificateOfAnalysis,
)

FACT_MODELS: dict[DocType, type[BaseModel]] = {
    model.model_fields["doc_type"].default: model for model in Facts.__origin__.__args__
}


class Document(BaseModel):
    path: str = Field(description="Path relative to the binder root")
    facts: Facts

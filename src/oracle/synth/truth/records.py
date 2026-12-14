"""Records that only held-out issue types read. They live in the manifest (`World.held_out`), render as plain
`Other` documents and carry no typed facts, so the auditor's fact model never learns their fields."""

from datetime import date

from pydantic import BaseModel, Field


class DarfRow(BaseModel):
    day: date
    transaction: str
    lot: str
    quantity_in: int = 0
    quantity_out: int = 0
    balance: int
    initials: str
    reference: str = ""


class Darf(BaseModel):
    protocol_number: str
    agent: str
    rows: list[DarfRow]


class HazmatTraining(BaseModel):
    person_name: str
    provider: str
    course: str
    trained_on: date
    tested: bool = True
    certificate_id: str


class SitePlan(BaseModel):
    """Parameters the sponsor's site management plan sets; the plan page prints them."""

    deviation_window_days: int
    temperature_low: float
    temperature_high: float
    certification_months: int


class HandlingRow(BaseModel):
    day: date
    activity: str
    performed_by: str
    verified_by: str


class LoggerReport(BaseModel):
    shipment_id: str
    lot: str
    low: float
    high: float
    minutes_outside: int
    disposition: str | None = None
    disposition_date: date | None = None


class Deviation(BaseModel):
    ref: str
    day: date
    description: str
    major: bool
    irb_ref: str | None = None
    occurred: date | None = Field(None, exclude_if=lambda v: v is None)


class IrbSubmission(BaseModel):
    ref: str
    day: date
    kind: str
    summary: str


class Certification(BaseModel):
    person_name: str
    issued_on: date
    certificate_id: str


class StudyConfig(BaseModel):
    """What the trial is: the product, who it enrolls and in which languages. Requirements follow from it."""

    product_kind: str  # antibody, opioid, benzodiazepine, small_molecule
    pediatric: bool
    spanish: bool
    risk_category: str | None = None  # 21 CFR 50.51-50.53, for pediatric studies
    short_form: bool = False
    protocol_version: str
    consent_version: str


class DeaRegistration(BaseModel):
    registrant: str
    number: str
    schedules: str
    expires: date
    other_location: str | None = None


class TranslatedConsent(BaseModel):
    language: str
    kind: str = "full"  # full translation, or the 50.27(b)(2) short form
    consent_version: str
    approved_on: date


class HeldOutRecords(BaseModel):
    darf: Darf | None = None
    hazmat: list[HazmatTraining] = []
    plan: SitePlan | None = Field(None, exclude_if=lambda v: v is None)
    handling: list[HandlingRow] = Field([], exclude_if=lambda v: not v)
    loggers: list[LoggerReport] = Field([], exclude_if=lambda v: not v)
    deviations: list[Deviation] = Field([], exclude_if=lambda v: not v)
    irb_log: list[IrbSubmission] = Field([], exclude_if=lambda v: not v)
    certifications: list[Certification] = Field([], exclude_if=lambda v: not v)
    config: StudyConfig | None = Field(None, exclude_if=lambda v: v is None)
    dea: DeaRegistration | None = Field(None, exclude_if=lambda v: v is None)
    assent_approved_on: date | None = Field(None, exclude_if=lambda v: v is None)
    translations: list[TranslatedConsent] = Field([], exclude_if=lambda v: not v)
    short_form_summary_on: date | None = Field(None, exclude_if=lambda v: v is None)
    permission_approved_on: date | None = Field(None, exclude_if=lambda v: v is None)
    permission_signers: int | None = Field(None, exclude_if=lambda v: v is None)

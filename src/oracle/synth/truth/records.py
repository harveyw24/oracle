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


class IrbSubmission(BaseModel):
    ref: str
    day: date
    kind: str
    summary: str


class Certification(BaseModel):
    person_name: str
    issued_on: date
    certificate_id: str


class HeldOutRecords(BaseModel):
    darf: Darf | None = None
    hazmat: list[HazmatTraining] = []
    plan: SitePlan | None = Field(None, exclude_if=lambda v: v is None)
    handling: list[HandlingRow] = Field([], exclude_if=lambda v: not v)
    loggers: list[LoggerReport] = Field([], exclude_if=lambda v: not v)
    deviations: list[Deviation] = Field([], exclude_if=lambda v: not v)
    irb_log: list[IrbSubmission] = Field([], exclude_if=lambda v: not v)
    certifications: list[Certification] = Field([], exclude_if=lambda v: not v)

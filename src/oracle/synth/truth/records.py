"""Records that only held-out issue types read. They live in the manifest (`World.held_out`), render as plain
`Other` documents and carry no typed facts, so the auditor's fact model never learns their fields."""

from datetime import date

from pydantic import BaseModel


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


class HeldOutRecords(BaseModel):
    darf: Darf | None = None
    hazmat: list[HazmatTraining] = []

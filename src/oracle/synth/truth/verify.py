"""Generator-side verifiers for held-out issue types. The auditor has no check for these; truth replay runs them
beside the auditor's rules so that both together reproduce every expected finding."""

from dataclasses import dataclass
from datetime import date

from oracle.binder import person_key
from oracle.definitions import Tier
from oracle.documents import INVESTIGATOR_ROLES, DelegationLog, Document, Other, ShipmentRecord
from oracle.findings import CHECKS, Finding
from oracle.synth.world import World

MATRIX = "Sponsor Delegation Task Matrix"
DARF = "Investigational Product Accountability Record"
HAZMAT = "DOT Hazardous Materials Training"
MATRIX_INVESTIGATOR_TASKS = {"B", "C", "D", "E", "F"}
SHARED_INVESTIGATOR_TASKS = {"D", "E"}
SHIPPING_TASK = "O"
HAZMAT_YEARS = 3


@dataclass(frozen=True)
class HeldOutCheck:
    title: str
    tier: Tier
    source: str


HELD_OUT: dict[str, HeldOutCheck] = {
    "delegation.sponsor_matrix_task": HeldOutCheck(
        "Non-investigator delegated a task the sponsor's task matrix limits to investigators",
        Tier.P1,
        "NCI DCP CP-CTNet Delegation of Tasks Log, master task list (eligibility, history and physical, toxicity "
        "assessment, prescribing: investigator registrants only)",
    ),
    "ip.accountability_discrepancy": HeldOutCheck(
        "Investigational product accountability record does not reconcile",
        Tier.P2,
        "21 CFR 312.62(a); CTMB auditing guidelines (DARF completely and correctly filled out)",
    ),
    "shipping.hazmat_training_lapsed": HeldOutCheck(
        "Specimen shipper's hazardous materials training is more than three years old",
        Tier.P2,
        "49 CFR 172.704(c)(2) recurrent training at least once every three years; 172.704(d) record",
    ),
}


def check_tier(check: str) -> Tier:
    return HELD_OUT[check].tier if check in HELD_OUT else CHECKS[check].tier


def check_title(check: str) -> str:
    return HELD_OUT[check].title if check in HELD_OUT else CHECKS[check].title


def plus_years(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def _has(docs: list[Document], description: str) -> bool:
    return any(isinstance(d.facts, Other) and (d.facts.description or "") == description for d in docs)


def _current_entries(docs: list[Document], as_of: date):
    seen = set()
    for doc in docs:
        if not isinstance(doc.facts, DelegationLog):
            continue
        for entry in doc.facts.entries:
            key = person_key(entry.name or "")
            if key in seen or (entry.end_date and entry.end_date <= as_of):
                continue
            seen.add(key)
            yield doc, entry, f"person:{key}"


def matrix_tasks(world: World, docs: list[Document]) -> list[Finding]:
    if not _has(docs, MATRIX):
        return []
    found = []
    for doc, entry, subject in _current_entries(docs, world.as_of):
        held = sorted(set(entry.tasks) & (MATRIX_INVESTIGATOR_TASKS - SHARED_INVESTIGATOR_TASKS))
        if entry.role not in INVESTIGATOR_ROLES and held:
            found.append(
                Finding(
                    check="delegation.sponsor_matrix_task",
                    subject=subject,
                    message=f"{entry.name} ({entry.role}) is delegated task(s) {', '.join(held)}, which the sponsor "
                    "task matrix limits to investigators",
                    evidence=[doc.path],
                )
            )
    return found


def hazmat(world: World, docs: list[Document]) -> list[Finding]:
    records = world.held_out.hazmat if world.held_out else []
    filed = {person_key(r.person_name): r for r in records if _has(docs, f"{HAZMAT}: {r.person_name}")}
    found = []
    for doc, entry, subject in _current_entries(docs, world.as_of):
        if SHIPPING_TASK not in entry.tasks or not world.held_out:
            continue
        record = filed.get(person_key(entry.name or ""))
        if record is None or not record.tested or plus_years(record.trained_on, HAZMAT_YEARS) <= world.activation_date:
            found.append(
                Finding(
                    check="shipping.hazmat_training_lapsed",
                    subject=subject,
                    message=f"{entry.name} ships specimens (task {SHIPPING_TASK}) but hazardous materials training "
                    + (f"dates from {record.trained_on}" if record else "is not on file"),
                    evidence=[doc.path],
                )
            )
    return found


def darf(world: World, docs: list[Document]) -> list[Finding]:
    record = world.held_out.darf if world.held_out else None
    if record is None or not _has(docs, DARF):
        return []
    problems, balance = [], 0
    for row in record.rows:
        balance += row.quantity_in - row.quantity_out
        if row.balance != balance:
            problems.append(f"{row.day} balance {row.balance}, expected {balance}")
            balance = row.balance
    shipped = sum(
        line.quantity or 0
        for d in docs
        if isinstance(d.facts, ShipmentRecord) and d.facts.kind == "investigational_product" and d.facts.received_date
        for line in d.facts.lines
    )
    received = sum(row.quantity_in for row in record.rows)
    if shipped != received:
        problems.append(f"received {received} on the record, {shipped} on the shipment receipts")
    if not problems:
        return []
    return [
        Finding(
            check="ip.accountability_discrepancy",
            subject="study",
            message="IP accountability record does not reconcile: " + "; ".join(problems),
            evidence=[d.path for d in docs if isinstance(d.facts, Other) and d.facts.description == DARF],
        )
    ]


VERIFIERS = (matrix_tasks, hazmat, darf)


def held_out_findings(world: World | None, docs: list[Document]) -> list[Finding]:
    if world is None or world.held_out is None:
        return []
    return [finding for verify in VERIFIERS for finding in verify(world, docs)]

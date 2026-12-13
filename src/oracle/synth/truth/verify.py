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
PLAN = "Sponsor Site Management Plan"
HANDLING = "Investigational Product Handling Log"
LOGGER = "IP Shipment Temperature Monitor Report"
DISPOSITION = "IP Excursion Disposition Letter"
DEVLOG = "Protocol Deviation Log"  # replaces the blank template log the noise documents file
IRBLOG = "IRB Correspondence Log"
CERT = "Central Laboratory Processing Certification"
IP_TASK = "M"
PROCESSING_TASK = "K"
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
    "ip.handling_undelegated": HeldOutCheck(
        "Investigational product handled by staff not delegated the IP task",
        Tier.P1,
        "21 CFR 312.61 (the investigator supplies the drug only to authorized persons); ICH E6(R2) 4.1.5 and 4.6.2 "
        "(accountability duties assigned to a pharmacist or another appropriate, delegated individual)",
    ),
    "ip.shipment_excursion_unresolved": HeldOutCheck(
        "IP shipment temperature excursion has no sponsor disposition",
        Tier.P1,
        "ICH E6(R2) 4.6.4 (product stored as the sponsor specifies); 21 CFR 312.62(a); sponsor site management plan",
    ),
    "deviation.irb_report_late": HeldOutCheck(
        "Major protocol deviation not reported to the IRB within the sponsor's window",
        Tier.P1,
        "21 CFR 312.66 (promptly report changes in the research activity to the IRB); ICH E6(R2) 4.5.2-4.5.4; "
        "sponsor site management plan",
    ),
    "training.sponsor_certification_lapsed": HeldOutCheck(
        "Staff delegated specimen processing lack a current sponsor central-lab certification",
        Tier.P2,
        "ICH E6(R2) 4.1.5 and 4.2.4 (qualified, informed staff for delegated duties); sponsor site management plan",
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


def plus_months(day: date, months: int) -> date:
    year, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + year, month + 1
    for d in (day.day, 28):
        try:
            return date(year, month, d)
        except ValueError:
            continue
    raise AssertionError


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


def _entries_by_person(docs: list[Document]) -> dict[str, list]:
    by = {}
    for doc in docs:
        if isinstance(doc.facts, DelegationLog):
            for entry in doc.facts.entries:
                by.setdefault(person_key(entry.name or ""), []).append(entry)
    return by


def handling(world: World, docs: list[Document]) -> list[Finding]:
    record = world.held_out.handling if world.held_out else []
    if not record or not _has(docs, HANDLING):
        return []
    entries = _entries_by_person(docs)
    if not entries:
        return []
    by_initials = {p.initials: p for p in world.people}
    bad: dict[str, list[date]] = {}
    for row in record:
        person = by_initials[row.performed_by]
        key = person_key(person.name)
        ok = any(
            IP_TASK in e.tasks
            and (e.start_date is None or e.start_date <= row.day)
            and (e.end_date is None or row.day <= e.end_date)
            for e in entries.get(key, [])
        )
        if not ok:
            bad.setdefault(key, []).append(row.day)
    paths = [d.path for d in docs if isinstance(d.facts, Other) and d.facts.description == HANDLING]
    return [
        Finding(
            check="ip.handling_undelegated",
            subject=f"person:{key}",
            message=f"{key} performed investigational product handling on {days[0]} ({len(days)} entries) without "
            f"being delegated task {IP_TASK} on the delegation log",
            evidence=paths,
        )
        for key, days in bad.items()
    ]


def loggers(world: World, docs: list[Document]) -> list[Finding]:
    held, plan = world.held_out, world.held_out.plan if world.held_out else None
    if not held or not plan:
        return []
    found = []
    for report in held.loggers:
        if not _has(docs, f"{LOGGER}: {report.shipment_id}"):
            continue
        outside = report.low < plan.temperature_low or report.high > plan.temperature_high
        if outside and not _has(docs, f"{DISPOSITION}: {report.shipment_id}"):
            found.append(
                Finding(
                    check="ip.shipment_excursion_unresolved",
                    subject=f"shipment:{report.shipment_id}",
                    message=f"Shipment {report.shipment_id} logged {report.low} to {report.high} °C against "
                    f"{plan.temperature_low} to {plan.temperature_high} °C and no sponsor disposition is filed",
                    evidence=[
                        d.path
                        for d in docs
                        if isinstance(d.facts, Other) and d.facts.description == f"{LOGGER}: {report.shipment_id}"
                    ],
                )
            )
    return found


def deviations(world: World, docs: list[Document]) -> list[Finding]:
    held, plan = world.held_out, world.held_out.plan if world.held_out else None
    if not held or not plan or not (_has(docs, DEVLOG) and _has(docs, IRBLOG)):
        return []
    submitted = {s.ref: s for s in held.irb_log}
    found = []
    for dev in held.deviations:
        if not dev.major:
            continue
        sub = submitted.get(dev.irb_ref or "")
        if sub is None or (sub.day - dev.day).days > plan.deviation_window_days:
            when = f"reported {sub.day}" if sub else "never reported"
            found.append(
                Finding(
                    check="deviation.irb_report_late",
                    subject=f"deviation:{dev.ref}",
                    message=f"Major deviation {dev.ref} of {dev.day} was {when}; the sponsor window is "
                    f"{plan.deviation_window_days} days",
                    evidence=[
                        d.path for d in docs if isinstance(d.facts, Other) and d.facts.description in (DEVLOG, IRBLOG)
                    ],
                )
            )
    return found


def certifications(world: World, docs: list[Document]) -> list[Finding]:
    held, plan = world.held_out, world.held_out.plan if world.held_out else None
    if not held or not plan:
        return []
    filed = {person_key(c.person_name): c for c in held.certifications if _has(docs, f"{CERT}: {c.person_name}")}
    found = []
    for doc, entry, subject in _current_entries(docs, world.as_of):
        if PROCESSING_TASK not in entry.tasks:
            continue
        cert = filed.get(person_key(entry.name or ""))
        if cert is None or plus_months(cert.issued_on, plan.certification_months) <= world.activation_date:
            found.append(
                Finding(
                    check="training.sponsor_certification_lapsed",
                    subject=subject,
                    message=f"{entry.name} processes specimens (task {PROCESSING_TASK}) but the sponsor "
                    + (f"certification dates from {cert.issued_on}" if cert else "certification is not on file"),
                    evidence=[doc.path],
                )
            )
    return found


VERIFIERS = (matrix_tasks, hazmat, darf, handling, loggers, deviations, certifications)


def held_out_findings(world: World | None, docs: list[Document]) -> list[Finding]:
    if world is None or world.held_out is None:
        return []
    return [finding for verify in VERIFIERS for finding in verify(world, docs)]

"""Held-out defects and traps, and the records they act on. Each defect cites its primary source (see
docs/research/verified/held-out-issue-types.md) and declares the expected findings it causes, with title and tier,
because the auditor's definitions do not know these checks.
"""

import random
from datetime import timedelta
from pathlib import PurePosixPath

from oracle.documents import Document, Other, Role, ShipmentRecord
from oracle.synth.defects import Bench, Expected, registers, subject
from oracle.synth.truth.records import (
    Certification,
    Darf,
    DarfRow,
    Deviation,
    HandlingRow,
    HazmatTraining,
    HeldOutRecords,
    IrbSubmission,
    LoggerReport,
    SitePlan,
)
from oracle.synth.truth.verify import (
    CERT,
    DARF,
    DEVLOG,
    DISPOSITION,
    HANDLING,
    HAZMAT,
    HAZMAT_YEARS,
    HELD_OUT,
    IP_TASK,
    IRBLOG,
    LOGGER,
    MATRIX,
    PLAN,
    PROCESSING_TASK,
    SHIPPING_TASK,
    plus_months,
    plus_years,
)
from oracle.synth.world import Person

WORLD_DEFECTS: dict = {}
DEFECTS: dict = {}
WORLD_TRAPS: dict = {}
TRAPS: dict = {}
defect, world_defect = registers(DEFECTS), registers(WORLD_DEFECTS)
trap, world_trap = registers(TRAPS), registers(WORLD_TRAPS)
V4_TRAPS: dict = {}  # kept apart from TRAPS: the web catalog labels exactly the traps in TRAPS
v4_trap = registers(V4_TRAPS)

CLAIMS: dict[str, tuple[str, ...]] = {
    "investigator_task_to_staff": ("doa.tasks.{t}",),
    "darf_balance_error": ("darf",),
    "darf_receipt_mismatch": ("darf",),
    "hazmat_expired": ("hazmat.{t}",),
    "hazmat_near_limit": ("hazmat.{t}",),
    "hazmat_not_shipper": ("hazmat.{t}",),
    "handling_undelegated": ("handling.{t}",),
    "handling_by_nurse_verified": ("handling.verify",),
    "logger_excursion": ("logger.{t}",),
    "logger_excursion_resolved": ("logger.{t}",),
    "logger_at_limit": ("logger.{t}",),
    "deviation_report_late": ("deviation.{t}",),
    "deviation_unreported": ("deviation.{t}",),
    "deviation_at_limit": ("deviation.{t}",),
    "deviation_minor_unreported": ("deviation.minor",),
    "certification_lapsed": ("cert.{t}",),
    "certification_missing": ("cert.{t}",),
    "certification_near_limit": ("cert.{t}",),
    "certification_not_delegated": ("cert.{t}",),
}
PROVIDER = "BioShip Compliance Institute"
COURSE = (
    "DOT Hazardous Materials Training: Division 6.2 Infectious Substances and Dry Ice for Ground Shipment "
    "(49 CFR Part 172 Subpart H)"
)


def held_out(check: str, subject_: str = "study") -> list[Expected]:
    info = HELD_OUT[check]
    return [Expected(check=check, subject=subject_, title=info.title, tier=int(info.tier))]


def _hazmat_path(b: Bench, p: Person) -> str:
    """Filed beside the GCP certificate and named in the layout's own style."""
    gcp = PurePosixPath(b.path("gcp", last=p.last, first=p.first))
    stem = gcp.stem.replace("GCP_Certificate", "Hazmat_Training").replace("gcp_cert", "hazmat_training")
    return str(gcp.with_name(stem.replace("GCP", "Hazmat") + gcp.suffix))


def _add_hazmat(b: Bench, p: Person, trained_on, rng: random.Random) -> HazmatTraining:
    record = HazmatTraining(
        person_name=p.name,
        provider=PROVIDER,
        course=COURSE,
        trained_on=trained_on,
        certificate_id=f"HM-{rng.randint(100000, 999999)}",
    )
    b.world.held_out.hazmat.append(record)
    b.docs.append(Document(path=_hazmat_path(b, p), facts=Other(description=f"{HAZMAT}: {p.name}")))
    return record


def _hazmat_of(b: Bench, p: Person) -> HazmatTraining:
    return next(r for r in b.world.held_out.hazmat if r.person_name == p.name)


def attach(b: Bench, seed: int) -> None:
    """Add the held-out records to a built binder: task matrix, hazmat certificates for shippers, and the DARF."""
    w, rng = b.world, random.Random(f"{seed}:held-out")
    w.held_out = HeldOutRecords()
    b.docs.append(
        Document(path=b.path("other", name="Sponsor_Delegation_Task_Matrix"), facts=Other(description=MATRIX))
    )
    for p in w.people:
        if SHIPPING_TASK in p.tasks:
            _add_hazmat(b, p, w.as_of - timedelta(days=rng.randint(45, 640)), rng)
    receipts = [
        d.facts
        for d in b.docs
        if isinstance(d.facts, ShipmentRecord) and d.facts.kind == "investigational_product" and d.facts.received_date
    ]
    if not receipts:
        return
    receipt = receipts[0]
    line = receipt.lines[0]
    receiver = next(p for p in w.people if p.formal == receipt.received_by)
    rows = [
        DarfRow(
            day=receipt.received_date,
            transaction=f"Received from sponsor depot, shipment {receipt.shipment_id}",
            lot=line.lot,
            quantity_in=line.quantity,
            balance=line.quantity,
            initials=receiver.initials,
        )
    ]
    damaged = rng.randint(1, 3)
    rows.append(
        DarfRow(
            day=receipt.received_date,
            transaction="Damaged in transit (cracked bottle); quarantined and returned to depot",
            lot=line.lot,
            quantity_out=damaged,
            balance=line.quantity - damaged,
            initials=receiver.initials,
            reference=f"RA-{rng.randint(10000, 99999)}",
        )
    )
    later = receipt.received_date + timedelta(days=rng.randint(3, 12))
    if later <= w.as_of and (staff := w.on_duty(later, "M")):
        dropped = rng.choice([1, 2])
        rows.append(
            DarfRow(
                day=later,
                transaction="Carton dropped during restock; damaged kits quarantined and returned to depot",
                lot=line.lot,
                quantity_out=dropped,
                balance=rows[-1].balance - dropped,
                initials=staff[0].initials,
                reference=f"RA-{rng.randint(10000, 99999)}",
            )
        )
    w.held_out.darf = Darf(protocol_number=w.protocol_number, agent=w.product, rows=rows)
    b.docs.append(
        Document(path=b.path("pharmacy", name="IP_Accountability_Record_DARF"), facts=Other(description=DARF))
    )


MINOR = [
    "Temperature log entry initialed the next morning instead of the same day",
    "Training certificate filed four days after completion",
    "Delegation log line initialed without the date",
    "Courier signature page returned without a printed name",
    "Telephone log entry missing the caller's extension",
    "Monitoring visit follow-up letter filed in the wrong tab",
    "Refrigerator door found ajar at start of day; reading within range, no product affected",
    "Sample label printed with the previous protocol version number; relabeled before use",
    "Fax confirmation from the sponsor filed without the cover sheet",
    "Parking validation voucher template revised without a version number",
]
MAJOR = [
    "Recruitment flyer posted in the clinic waiting room before the IRB approval stamp date; removed the same day",
    "Procedure room used for screening before the delegation log line was signed by the investigator; staff retrained",
    "Informed consent form version 1.0 left in the pre-screening packet after version 2.0 took effect; no participant "
    "consented on it",
    "Investigational product kit relabeled by a technician outside the pharmacy; kit quarantined and replaced",
    "Specimen shipping box sent by an uncontracted courier; delivered intact and acknowledged by the central lab",
    "Study phone voicemail instructions described an unapproved payment amount; script corrected",
    "Equipment used for pre-screening vitals was 3 days past its calibration due date; results voided",
    "Source worksheet for eligibility screening was a superseded version; worksheet withdrawn",
    "Consent discussion held with an interpreter whose qualifications were not documented; discussion repeated",
    "Pre-screening data transcribed into the study database by an uncredentialed system user; access removed",
]
HANDLING_ACTIVITIES = [
    "Kit count reconciled to receipt",
    "Storage area inspected; door sealed",
    "Kit labels verified against randomization list",
    "Kits staged for the first enrollment visit",
    "Temperature monitor downloaded and filed",
    "IRT inventory compared with shelf count",
    "Quarantined kits segregated and tagged",
]


def _cert_path(b: Bench, p: Person) -> str:
    gcp = PurePosixPath(b.path("gcp", last=p.last, first=p.first))
    stem = gcp.stem.replace("GCP_Certificate", "Central_Lab_Certification").replace("gcp_cert", "central_lab_cert")
    return str(gcp.with_name(stem.replace("GCP", "Central_Lab") + gcp.suffix))


def _certify(b: Bench, p: Person, issued, rng: random.Random) -> None:
    b.world.held_out.certifications.append(
        Certification(person_name=p.name, issued_on=issued, certificate_id=f"CLP-{rng.randint(100000, 999999)}")
    )
    b.docs.append(Document(path=_cert_path(b, p), facts=Other(description=f"{CERT}: {p.name}")))


def _cert_of(b: Bench, p: Person) -> Certification:
    return next(c for c in b.world.held_out.certifications if c.person_name == p.name)


def attach_v4(b: Bench, seed: int) -> None:
    """Records of the dataset v4 held-out types: sponsor site management plan, IP handling log, shipment temperature
    monitor reports, protocol deviation log with the IRB correspondence log, and central-lab processing
    certifications. Clean by construction; the defects below break one fact each."""
    w, rng = b.world, random.Random(f"{seed}:held-out-v4")
    held = w.held_out
    assert len({p.initials for p in w.people}) == len(w.people), "two people share initials"
    held.plan = SitePlan(
        deviation_window_days=rng.choice([5, 7, 10]),
        temperature_low=2.0,
        temperature_high=8.0,
        certification_months=rng.choice([12, 12, 18]),
    )
    b.docs.append(Document(path=b.path("other", name="Sponsor_Site_Management_Plan"), facts=Other(description=PLAN)))

    receipts = [
        d.facts
        for d in b.docs
        if isinstance(d.facts, ShipmentRecord) and d.facts.kind == "investigational_product" and d.facts.received_date
    ]
    for receipt in receipts:
        held.loggers.append(
            LoggerReport(
                shipment_id=receipt.shipment_id,
                lot=receipt.lines[0].lot,
                low=round(rng.uniform(2.6, 3.8), 1),
                high=round(rng.uniform(5.2, 7.4), 1),
                minutes_outside=0,
            )
        )
        b.docs.append(
            Document(
                path=b.path("shipment", name=f"IP_Temperature_Monitor_{receipt.shipment_id}"),
                facts=Other(description=f"{LOGGER}: {receipt.shipment_id}"),
            )
        )
    if receipts:
        start = min(r.received_date for r in receipts)
        day = start
        while day <= w.as_of:
            staff = w.on_duty(day, IP_TASK)
            if day.weekday() < 5 and staff:
                helpers = [p for p in w.people if not p.is_investigator and p.delegated_on(day)]
                for activity in rng.sample(HANDLING_ACTIVITIES, k=rng.randint(5, 7)):
                    held.handling.append(
                        HandlingRow(
                            day=day,
                            activity=activity,
                            performed_by=rng.choice(staff).initials,
                            verified_by=rng.choice(helpers).initials,
                        )
                    )
            day += timedelta(days=1)
        b.docs.append(Document(path=b.path("pharmacy", name="IP_Handling_Log"), facts=Other(description=HANDLING)))

    window = held.plan.deviation_window_days
    span = max(40, (w.as_of - w.siv_date).days + 60)
    count = 0
    majors = rng.sample(MAJOR, k=10)
    items = [(text, True) for text in majors] + [(text, False) for text in rng.sample(MINOR, k=10)]
    rng.shuffle(items)
    for text, major in items:
        count += 1
        day = w.as_of - timedelta(days=rng.randint(30, span))
        ref = f"DV-{count:03d}"
        deviation = Deviation(ref=ref, day=day, description=text, major=major)
        if major:
            deviation.irb_ref = f"IRB-S{1000 + count * 7}"
            held.irb_log.append(
                IrbSubmission(
                    ref=deviation.irb_ref,
                    day=day + timedelta(days=rng.randint(1, window - 1)),
                    kind="Protocol deviation report",
                    summary=f"{ref}: {text.split(';')[0]}",
                )
            )
        held.deviations.append(deviation)
    held.deviations.sort(key=lambda d: d.day)
    for i, d in enumerate(held.deviations, start=1):
        for sub in held.irb_log:
            if sub.ref == d.irb_ref:
                sub.summary = sub.summary.replace(d.ref, f"DV-{i:03d}")
        d.ref = f"DV-{i:03d}"
    initial = w.activation_date - timedelta(days=rng.randint(200, 300))
    held.irb_log += [
        IrbSubmission(
            ref="IRB-S0001",
            day=initial,
            kind="Initial review",
            summary="Protocol, consent form and recruitment materials",
        ),
        IrbSubmission(
            ref="IRB-S0002",
            day=w.as_of - timedelta(days=rng.randint(60, 120)),
            kind="Administrative",
            summary="Change of study contact",
        ),
    ]
    held.irb_log.sort(key=lambda s: s.day)
    blank = [d for d in b.docs if isinstance(d.facts, Other) and d.facts.description == DEVLOG]
    path = blank[0].path if blank else b.path("other", name="Protocol_Deviation_Log")
    b.docs = [d for d in b.docs if d not in blank]
    b.docs.append(Document(path=path, facts=Other(description=DEVLOG)))
    b.docs.append(Document(path=b.path("other", name="IRB_Correspondence_Log"), facts=Other(description=IRBLOG)))

    for p in w.people:
        if PROCESSING_TASK in p.tasks:
            _certify(
                b,
                p,
                w.activation_date - timedelta(days=rng.randint(40, int(held.plan.certification_months * 30.4) - 25)),
                rng,
            )


def _major(b: Bench, index: int) -> Deviation:
    majors = [d for d in b.world.held_out.deviations if d.major]
    return majors[index % len(majors)]


def _submission(b: Bench, d: Deviation) -> IrbSubmission:
    return next(s for s in b.world.held_out.irb_log if s.ref == d.irb_ref)


@defect
def handling_undelegated(b: Bench, target: str) -> list[Expected]:
    """21 CFR 312.61: the investigator supplies the drug only to authorized persons; the delegation log gives the IP
    task (M) to the pharmacist. A nurse or coordinator appears as the person who performed several handling entries."""
    p = b.person(target)
    assert IP_TASK not in p.tasks, f"{target} holds the IP task"
    pharmacists = {q.initials for q in b.world.people if IP_TASK in q.tasks}
    rows = [r for r in b.world.held_out.handling if p.delegated_on(r.day) and r.performed_by in pharmacists]
    assert len(rows) >= 6, "handling log too short for this defect"
    for row in rows[:: max(1, len(rows) // 3)][:3]:
        row.performed_by = p.initials
    return held_out("ip.handling_undelegated", subject(p))


@v4_trap
def handling_by_nurse_verified(b: Bench, target: str) -> None:
    """Nurses and coordinators already sign the verified-by column; the pharmacist performs. Not a gap."""
    assert any(r.verified_by != r.performed_by for r in b.world.held_out.handling)


@defect
def logger_excursion(b: Bench, target: str) -> list[Expected]:
    """The temperature logger shipped with the kits shows time above the sponsor's 8 °C limit; the receiving form
    still ticks within range and no sponsor disposition is filed."""
    report = b.world.held_out.loggers[int(target or 0)]
    report.high = round(b.world.held_out.plan.temperature_high + 0.2 + b.world.seed % 3 / 10, 1)
    report.minutes_outside = 12 + b.world.seed % 25
    return held_out("ip.shipment_excursion_unresolved", f"shipment:{report.shipment_id}")


@v4_trap
def logger_excursion_resolved(b: Bench, target: str) -> None:
    report = b.world.held_out.loggers[int(target or 0)]
    report.high = round(b.world.held_out.plan.temperature_high + 0.9, 1)
    report.minutes_outside = 22
    report.disposition = f"SD-{b.world.seed % 9000 + 1000}"
    report.disposition_date = next(
        d.facts.received_date
        for d in b.docs
        if isinstance(d.facts, ShipmentRecord) and d.facts.shipment_id == report.shipment_id
    ) + timedelta(days=2)
    b.docs.append(
        Document(
            path=b.path("shipment", name=f"IP_Excursion_Disposition_{report.shipment_id}"),
            facts=Other(description=f"{DISPOSITION}: {report.shipment_id}"),
        )
    )


@v4_trap
def logger_at_limit(b: Bench, target: str) -> None:
    report = b.world.held_out.loggers[int(target or 0)]
    report.high, report.low = b.world.held_out.plan.temperature_high, b.world.held_out.plan.temperature_low


@defect
def deviation_report_late(b: Bench, target: str) -> list[Expected]:
    """21 CFR 312.66 and ICH E6(R2) 4.5.4: deviations affecting subjects' rights or safety go to the IRB; the sponsor's
    site management plan fixes the window. The IRB correspondence log shows the report after the window."""
    d = _major(b, int(target))
    _submission(b, d).day = d.day + timedelta(days=b.world.held_out.plan.deviation_window_days + 1 + b.world.seed % 2)
    return held_out("deviation.irb_report_late", f"deviation:{d.ref}")


@defect
def deviation_unreported(b: Bench, target: str) -> list[Expected]:
    d = _major(b, int(target))
    b.world.held_out.irb_log.remove(_submission(b, d))
    d.irb_ref = None
    return held_out("deviation.irb_report_late", f"deviation:{d.ref}")


@v4_trap
def deviation_at_limit(b: Bench, target: str) -> None:
    d = _major(b, int(target))
    _submission(b, d).day = d.day + timedelta(days=b.world.held_out.plan.deviation_window_days)


@v4_trap
def deviation_minor_unreported(b: Bench, target: str) -> None:
    assert any(not d.major and d.irb_ref is None for d in b.world.held_out.deviations)


@defect
def certification_lapsed(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    assert PROCESSING_TASK in p.tasks, f"{target} does not process specimens"
    months = b.world.held_out.plan.certification_months
    _cert_of(b, p).issued_on = plus_months(b.world.activation_date, -months) - timedelta(days=1 + b.world.seed % 20)
    return held_out("training.sponsor_certification_lapsed", subject(p))


@defect
def certification_missing(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    assert PROCESSING_TASK in p.tasks
    b.world.held_out.certifications.remove(_cert_of(b, p))
    b.docs = [d for d in b.docs if not (isinstance(d.facts, Other) and d.facts.description == f"{CERT}: {p.name}")]
    return held_out("training.sponsor_certification_lapsed", subject(p))


@v4_trap
def certification_near_limit(b: Bench, target: str) -> None:
    p = b.person(target)
    months = b.world.held_out.plan.certification_months
    record = _cert_of(b, p)
    record.issued_on = plus_months(b.world.activation_date, -months) + timedelta(days=21)
    assert plus_months(record.issued_on, months) > b.world.activation_date


@v4_trap
def certification_not_delegated(b: Bench, target: str) -> None:
    p = b.person(target)
    assert PROCESSING_TASK not in p.tasks
    _certify(b, p, b.world.activation_date - timedelta(days=700), random.Random(f"{b.world.seed}:{p.name}:certificate"))


@world_defect
def investigator_task_to_staff(b: Bench, target: str) -> list[Expected]:
    """NCI DCP CP-CTNet Delegation of Tasks Log [F]: eligibility assessments, history and physical, end point and
    toxicity assessment are NPIVR/IVR (investigator) tasks. The binder's sponsor task matrix says the same; the
    delegation log gives a coordinator eligibility (B) or a nurse the history and physical (C)."""
    p = b.person(target)
    p.tasks = sorted({*p.tasks, "B" if p.role == Role.COORDINATOR else "C" if p.role == Role.NURSE else "F"})
    return held_out("delegation.sponsor_matrix_task", subject(p))


@defect
def darf_balance_error(b: Bench, _: str) -> list[Expected]:
    """CTMB auditing guidelines (2025) [F]: DARFs must be completely and correctly filled out; 21 CFR 312.62(a)
    [F]: adequate records of the disposition of the drug. The last removal is entered but the
    balance column is not reduced, so the stated balance on hand exceeds received minus removed."""
    rows = b.world.held_out.darf.rows
    assert any(r.quantity_out for r in rows[1:]), "DARF has no removal to mis-total"
    rows[-1].balance = rows[-2].balance
    return held_out("ip.accountability_discrepancy")


@defect
def darf_receipt_mismatch(b: Bench, _: str) -> list[Expected]:
    """Same sources as darf_balance_error. The receipt is entered with a quantity that disagrees with the shipment
    receipt record; the balances follow the wrong figure, so the DARF adds up but does not reconcile."""
    rows = b.world.held_out.darf.rows
    short = 12
    rows[0].quantity_in -= short
    for row in rows:
        row.balance -= short
    return held_out("ip.accountability_discrepancy")


@defect
def hazmat_expired(b: Bench, target: str) -> list[Expected]:
    """49 CFR 172.704(c)(2) [F]: a hazmat employee receives recurrent training at least once every three years;
    172.704(d) [F]: the record certifies the employee was trained and tested. The shipper's last training is more
    than three years before activation."""
    p = b.person(target)
    assert SHIPPING_TASK in p.tasks, f"{target} does not ship specimens"
    _hazmat_of(b, p).trained_on = b.world.as_of - timedelta(days=365 * HAZMAT_YEARS + 40 + b.world.seed % 150)
    return held_out("shipping.hazmat_training_lapsed", subject(p))


@trap
def hazmat_near_limit(b: Bench, target: str) -> None:
    """A shipper trained 2.5-3 years ago: still inside the DOT three-year interval at activation (ground shipping,
    so the 24-month air-carrier convention does not apply)."""
    p = b.person(target)
    record = _hazmat_of(b, p)
    record.trained_on = b.world.activation_date - timedelta(days=365 * HAZMAT_YEARS - 45)
    assert plus_years(record.trained_on, HAZMAT_YEARS) > b.world.activation_date


@trap
def hazmat_not_shipper(b: Bench, target: str) -> None:
    """Someone with no shipping task holds an old hazmat certificate from earlier work: not required, not a gap."""
    p = b.person(target)
    assert SHIPPING_TASK not in p.tasks
    _add_hazmat(b, p, b.world.as_of - timedelta(days=365 * 4 + 20), random.Random(f"{b.world.seed}:{p.name}"))

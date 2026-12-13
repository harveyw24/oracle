"""Held-out defects and traps, and the records they act on. Each defect cites its primary source (see
docs/research/verified/held-out-issue-types.md) and declares the expected findings it causes, with title and tier,
because the auditor's definitions do not know these checks.
"""

import random
from datetime import timedelta
from pathlib import PurePosixPath

from oracle.documents import Document, Other, Role, ShipmentRecord
from oracle.synth.defects import Bench, Expected, registers, subject
from oracle.synth.truth.records import Darf, DarfRow, HazmatTraining, HeldOutRecords
from oracle.synth.truth.verify import DARF, HAZMAT, HAZMAT_YEARS, HELD_OUT, MATRIX, SHIPPING_TASK, plus_years
from oracle.synth.world import Person

WORLD_DEFECTS: dict = {}
DEFECTS: dict = {}
WORLD_TRAPS: dict = {}
TRAPS: dict = {}
defect, world_defect = registers(DEFECTS), registers(WORLD_DEFECTS)
trap, world_trap = registers(TRAPS), registers(WORLD_TRAPS)

CLAIMS: dict[str, tuple[str, ...]] = {
    "investigator_task_to_staff": ("doa.tasks.{t}",),
    "darf_balance_error": ("darf",),
    "darf_receipt_mismatch": ("darf",),
    "hazmat_expired": ("hazmat.{t}",),
    "hazmat_near_limit": ("hazmat.{t}",),
    "hazmat_not_shipper": ("hazmat.{t}",),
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

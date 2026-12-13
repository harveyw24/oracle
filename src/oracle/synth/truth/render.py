"""Pages for the held-out records."""

from oracle.documents import TASKS
from oracle.synth.pdf import H1, H2, SMALL, Renderer, grid, kv, para
from oracle.synth.truth.verify import DARF, HAZMAT, MATRIX

MATRIX_ROLES = {
    "A": "Investigators; research coordinators",
    "B": "Investigators only",
    "C": "Investigators only",
    "D": "Investigators only",
    "E": "Investigators only",
    "F": "Investigators only",
    "G": "Any delegated staff",
    "H": "Any delegated staff",
    "I": "Research coordinators; investigators",
    "J": "Nurses; investigators",
    "K": "Nurses; laboratory technicians; investigators",
    "L": "Nurses; investigators",
    "M": "Pharmacists",
    "N": "Pharmacists; research coordinators",
    "O": "Laboratory technicians with current DOT hazardous materials training (49 CFR 172.704)",
}


def _matrix(r: Renderer) -> list:
    w = r.w
    return [
        para(w.sponsor, H2),
        para("DELEGATION OF TASKS: ROLE ELIGIBILITY MATRIX", H1),
        kv([("Protocol", w.protocol_number), ("Applies to", "All participating sites")]),
        para(
            "Use these task codes on the site signature and delegation log. A task may be delegated only to the roles "
            "listed for it. Investigators means the principal investigator and sub-investigators listed as such on "
            "the delegation log. The minimum is that each task is held by at least one person at the site."
        ),
        grid(["Code", "Task", "May be delegated to"], [[k, v, MATRIX_ROLES[k]] for k, v in TASKS.items()]),
        para(
            "Adapted from the network master task list. Questions about delegation go to the study monitor before "
            "the log is signed.",
            SMALL,
        ),
    ]


def _hazmat(r: Renderer, name: str) -> list:
    record = next(h for h in r.w.held_out.hazmat if h.person_name == name)
    return [
        para(record.provider, H2),
        para("CERTIFICATE OF TRAINING", H1),
        kv(
            [
                ("Employee", record.person_name),
                ("Employer", r.w.site_name),
                ("Course", record.course),
                ("Training completed", r.d(record.trained_on)),
                ("Certificate", record.certificate_id),
            ]
        ),
        para(
            "Covers general awareness, function-specific, safety and security awareness training for packaging, "
            "marking, labeling and documenting UN2814, UN3373 Biological Substance, Category B and UN1845 dry ice "
            "shipments offered to ground couriers."
        ),
        para(
            "The employer certifies that the above employee has been trained and tested."
            if record.tested
            else "Completion of the training modules is recorded. Assessment: not taken."
        ),
    ]


def _darf(r: Renderer) -> list:
    w, record = r.w, r.w.held_out.darf
    rows = [
        [
            r.d(row.day),
            row.transaction,
            row.lot,
            str(row.quantity_in or ""),
            str(row.quantity_out or ""),
            str(row.balance),
            row.initials,
            row.reference,
        ]
        for row in record.rows
    ]
    return [
        para(w.sponsor, H2),
        para("INVESTIGATIONAL AGENT ACCOUNTABILITY RECORD (DARF)", H1),
        kv(
            [
                ("Protocol", record.protocol_number),
                ("Agent", f"{record.agent} kits (blinded)"),
                ("Site", w.site_name),
                ("Dispensing area", "Investigational drug pharmacy"),
            ]
        ),
        grid(["Date", "Transaction", "Lot", "Qty in", "Qty out", "Balance", "Initials", "Ref"], rows),
        para(f"Balance on hand carried to next page: {record.rows[-1].balance} kits.", SMALL),
    ]


def held_out_page(r: Renderer, description: str) -> list | None:
    if r.w.held_out is None:
        return None
    if description == MATRIX:
        return _matrix(r)
    if description == DARF:
        return _darf(r)
    if description.startswith(f"{HAZMAT}: "):
        return _hazmat(r, description.removeprefix(f"{HAZMAT}: "))
    return None

"""Pages for the held-out records."""

from oracle.documents import TASKS
from oracle.synth.pdf import H1, H2, SMALL, Renderer, grid, kv, para
from oracle.synth.truth.verify import (
    CERT,
    DARF,
    DEVLOG,
    DISPOSITION,
    HANDLING,
    HAZMAT,
    IRBLOG,
    LOGGER,
    MATRIX,
    PLAN,
)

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


def _plan(r: Renderer) -> list:
    w, plan = r.w, r.w.held_out.plan
    sections = [
        (
            "1. Purpose and scope",
            "This plan sets out how the sponsor and the site work together on protocol "
            f"{w.protocol_number} from site start-up to close-out. It supplements the protocol and does not replace "
            "it. Where this plan is stricter than a regulation or the protocol, the stricter requirement applies at "
            "this site.",
            "The site keeps this plan in the regulatory binder and records the date each person delegated study "
            "tasks has read it on the training log.",
        ),
        (
            "2. Roles",
            "The principal investigator holds overall responsibility for the conduct of the study at the site and "
            "may delegate tasks to qualified staff on the signature and delegation log. A task is delegated only "
            "after the person has been trained and the investigator has initialed the entry.",
            "The sponsor's clinical research associate is the site's first contact for questions on this plan. "
            "Escalations go to the sponsor's study manager.",
        ),
        (
            "3. Communication",
            "Routine questions are answered within two business days. Safety information is exchanged by telephone "
            "and confirmed in writing the same day. The sponsor sends protocol clarification letters to the "
            "investigator, who files them in the correspondence tab and forwards them to the IRB when they change "
            "participant procedures.",
        ),
        (
            "4. Monitoring",
            "Visits follow the schedule in the monitoring plan: site selection, initiation, interim monitoring "
            "and close-out. Source documents, the regulatory binder, investigational product accountability and "
            "delegation records are reviewed at every interim visit. Findings are answered in writing within "
            "fifteen business days.",
            "Source documents are original, attributable, legible, contemporaneous and accurate. Corrections are "
            "single-line strikethroughs with initials and date.",
        ),
        (
            "5. Investigational product",
            "The investigational product is received, stored and accounted for by the pharmacist or by a person "
            "delegated the investigational product task (code M). Other staff may witness or verify an entry "
            "but may not perform it.",
            f"Product is stored at {plan.temperature_low:g} to {plan.temperature_high:g} °C. Each shipment "
            "arrives with a temperature monitor. A reading outside this range, on the monitor or in storage, means "
            "the kits are quarantined and reported to the sponsor within one business day. The site may not use "
            "the product until the sponsor issues a written disposition, which the site files with the monitor "
            "report.",
            "Unused product is returned or destroyed only on written sponsor instruction, and the accountability "
            "record is reconciled before and after.",
        ),
        (
            "6. Protocol deviations",
            "A deviation is any departure from the protocol, the delegation log or an IRB-approved procedure. The "
            "site records every deviation on the deviation log on the day it becomes aware of it, and classifies "
            "it as major or minor. A major deviation is one that may affect participants' rights, safety or "
            "welfare or the integrity of the data.",
            f"The site reports every major deviation to the IRB within {plan.deviation_window_days} calendar days "
            "of becoming aware of it and records the IRB submission reference on the deviation log. Minor "
            "deviations are reported to the IRB only in the continuing review summary.",
        ),
        (
            "7. Training and certification",
            "All delegated staff complete protocol training before they start a delegated task and again after "
            "each amendment. Good clinical practice training is renewed under the sponsor's stated interval.",
            "Staff delegated specimen collection, processing and storage (code K) must also hold the sponsor's "
            "central laboratory processing certification, which is valid for "
            f"{plan.certification_months} months from the date of issue. A certificate that has lapsed by the "
            "activation date must be renewed before the person processes study specimens.",
        ),
        (
            "8. Safety reporting",
            "Serious adverse events are reported to the sponsor within 24 hours of the site becoming aware of them. "
            "The investigator assesses causality. Pregnancies are reported within the same period.",
        ),
        (
            "9. Records",
            "Essential documents are retained for the period in the clinical trial agreement and may not be "
            "destroyed without the sponsor's written release. The site notifies the sponsor before moving the "
            "regulatory binder.",
        ),
    ]
    out = [para(w.sponsor, H2), para("SITE MANAGEMENT PLAN", H1)]
    out.append(kv([("Protocol", w.protocol_number), ("Applies to", "All participating sites"), ("Version", "3.0")]))
    for heading, *paragraphs in sections:
        out.append(para(heading, H2))
        out += [para(p) for p in paragraphs]
    return out


def _handling(r: Renderer) -> list:
    w = r.w
    rows = [[r.d(row.day), row.activity, row.performed_by, row.verified_by] for row in w.held_out.handling]
    return [
        para(w.site_name, H2),
        para("INVESTIGATIONAL PRODUCT HANDLING LOG", H1),
        kv([("Protocol", w.protocol_number), ("Agent", w.product), ("Storage", "Investigational drug pharmacy")]),
        grid(["Date", "Activity", "Performed by (initials)", "Verified by (initials)"], rows),
    ]


def _logger(r: Renderer, shipment_id: str) -> list:
    w = r.w
    report = next(x for x in w.held_out.loggers if x.shipment_id == shipment_id)
    plan = w.held_out.plan
    return [
        para(w.sponsor, H2),
        para("SHIPMENT TEMPERATURE MONITOR REPORT", H1),
        kv(
            [
                ("Shipment", report.shipment_id),
                ("Lot", report.lot),
                ("Protocol", w.protocol_number),
                ("Specified range", f"{plan.temperature_low:g} to {plan.temperature_high:g} °C"),
                ("Lowest reading", f"{report.low:g} °C"),
                ("Highest reading", f"{report.high:g} °C"),
                ("Time outside range", f"{report.minutes_outside} minutes"),
                ("Logger alarm limits", "1.0 to 9.0 °C"),
                ("Monitor result", "Alarm not triggered" if report.high <= 9.0 else "ALARM"),
            ]
        ),
        para(
            "Printed by the receiving site. Attach the sponsor disposition if the result is an excursion.",
            SMALL,
        ),
    ]


def _disposition(r: Renderer, shipment_id: str) -> list:
    w = r.w
    report = next(x for x in w.held_out.loggers if x.shipment_id == shipment_id)
    return [
        para(w.sponsor, H2),
        para("INVESTIGATIONAL PRODUCT EXCURSION DISPOSITION", H1),
        kv(
            [
                ("Disposition reference", report.disposition or ""),
                ("Date", r.d(report.disposition_date)),
                ("Shipment", report.shipment_id),
                ("Lot", report.lot),
            ]
        ),
        para(
            f"The sponsor has reviewed the monitor data ({report.high:g} °C for {report.minutes_outside} minutes) "
            "against the stability data for the lot. The kits remain suitable for use. Quarantine may be lifted."
        ),
    ]


def _deviations(r: Renderer) -> list:
    w = r.w
    rows = [
        [d.ref, r.d(d.day), d.description, "Major" if d.major else "Minor", d.irb_ref or "n/a"]
        for d in w.held_out.deviations
    ]
    return [
        para(w.site_name, H2),
        para("PROTOCOL DEVIATION LOG", H1),
        kv([("Protocol", w.protocol_number), ("Principal investigator", w.pi.formal)]),
        grid(["Ref", "Date aware", "Description", "Category", "IRB submission"], rows),
    ]


def _irb_log(r: Renderer) -> list:
    w = r.w
    rows = [[s.ref, r.d(s.day), s.kind, s.summary] for s in w.held_out.irb_log]
    return [
        para(w.site_name, H2),
        para("IRB CORRESPONDENCE LOG", H1),
        kv([("Protocol", w.protocol_number), ("IRB", w.irb_name)]),
        grid(["Reference", "Date submitted", "Type", "Summary"], rows),
    ]


def _certification(r: Renderer, name: str) -> list:
    w = r.w
    cert = next(c for c in w.held_out.certifications if c.person_name == name)
    return [
        para(w.sponsor, H2),
        para("CENTRAL LABORATORY PROCESSING CERTIFICATION", H1),
        kv(
            [
                ("Employee", cert.person_name),
                ("Protocol", w.protocol_number),
                ("Module", "Specimen collection, processing, aliquoting and shipping for the central laboratory"),
                ("Issued", r.d(cert.issued_on)),
                ("Certificate", cert.certificate_id),
            ]
        ),
        para(
            "The named person completed the central laboratory's specimen processing module and passed the assessment."
        ),
    ]


def held_out_page(r: Renderer, description: str) -> list | None:
    if r.w.held_out is None:
        return None
    if description == MATRIX:
        return _matrix(r)
    if description == DARF:
        return _darf(r)
    held = r.w.held_out
    if description == PLAN and held.plan:
        return _plan(r)
    if description == HANDLING:
        return _handling(r)
    if description == DEVLOG and held.deviations:
        return _deviations(r)
    if description == IRBLOG:
        return _irb_log(r)
    if description.startswith(f"{LOGGER}: "):
        return _logger(r, description.removeprefix(f"{LOGGER}: "))
    if description.startswith(f"{DISPOSITION}: "):
        return _disposition(r, description.removeprefix(f"{DISPOSITION}: "))
    if description.startswith(f"{CERT}: "):
        return _certification(r, description.removeprefix(f"{CERT}: "))
    if description.startswith(f"{HAZMAT}: "):
        return _hazmat(r, description.removeprefix(f"{HAZMAT}: "))
    return None

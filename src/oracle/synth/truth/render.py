"""Pages for the held-out records."""

from oracle.documents import TASKS
from oracle.synth.pdf import H1, H2, SMALL, Renderer, grid, kv, para
from oracle.synth.truth.verify import (
    ASSENT,
    CERT,
    CHILDREN,
    DARF,
    DEA,
    DEVLOG,
    DISPOSITION,
    HANDLING,
    HAZMAT,
    IRBLOG,
    LOGGER,
    MATRIX,
    PERMISSION,
    PLAN,
    SHORT_SUMMARY,
    SYNOPSIS,
    TRANSLATED,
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
            "may delegate tasks to qualified staff on the signature and delegation log. The sponsor's clinical "
            "research associate is the site's first contact for questions on this plan; escalations go to the "
            "sponsor's study manager, and central laboratory processing certificates (reissued every "
            f"{plan.certification_months} months by the central laboratory) are requested through the same contact "
            "and filed with each person's training records.",
        ),
        (
            "3. Communication",
            "Routine questions are answered within two business days. Safety information is exchanged by telephone "
            "and confirmed in writing the same day. The sponsor sends protocol clarification letters to the "
            "investigator, who files them in the correspondence tab and forwards them to the IRB when they change "
            "participant procedures. Correspondence with the IRB, including the reports of major deviations that "
            f"the sponsor expects within {plan.deviation_window_days} working days of awareness, is entered on the "
            "IRB correspondence log with its reference.",
        ),
        (
            "4. Monitoring",
            "Visits follow the schedule in the monitoring plan: site selection, initiation, interim monitoring "
            "and close-out. Source documents, the regulatory binder, investigational product accountability, "
            "storage records against the labelled condition of "
            f"{plan.temperature_low:g} to {plan.temperature_high:g} °C, and delegation records are reviewed at every "
            "interim visit. Findings are answered in writing within fifteen business days.",
            "Source documents are original, attributable, legible, contemporaneous and accurate. Corrections are "
            "single-line strikethroughs with initials and date.",
        ),
        (
            "5. Investigational product",
            "Receipt, storage, dispensing, return and destruction follow the pharmacy manual. Unused product is "
            "returned or destroyed only on written sponsor instruction, and the accountability record is "
            "reconciled before and after.",
        ),
        (
            "6. Protocol deviations",
            "A deviation is any departure from the protocol, the delegation log or an IRB-approved procedure. The "
            "site records each deviation on the deviation log and classifies it as major or minor; the CRA reviews "
            "the log at each visit.",
        ),
        (
            "7. Training",
            "All delegated staff complete protocol training before they start a delegated task and again after "
            "each amendment. Good clinical practice training is renewed under the sponsor's stated interval.",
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
    return [
        para(w.sponsor, H2),
        para("SHIPMENT TEMPERATURE MONITOR REPORT", H1),
        kv(
            [
                ("Shipment", report.shipment_id),
                ("Lot", report.lot),
                ("Protocol", w.protocol_number),
                ("Lowest reading", f"{report.low:g} °C"),
                ("Highest reading", f"{report.high:g} °C"),
                ("Readings logged", f"{96 + report.minutes_outside // 15} at 15-minute intervals"),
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
        [d.ref, r.d(d.occurred or d.day), r.d(d.day), d.description, "Major" if d.major else "Minor", d.irb_ref or "-"]
        for d in w.held_out.deviations
    ]
    return [
        para(w.site_name, H2),
        para("PROTOCOL DEVIATION LOG", H1),
        kv([("Protocol", w.protocol_number), ("Principal investigator", w.pi.formal)]),
        grid(["Ref", "Date occurred", "Date aware", "Description", "Category", "IRB submission"], rows),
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


PRODUCT_TEXT = {
    "antibody": (
        "{p} is a recombinant humanized IgG1 monoclonal antibody produced in Chinese hamster ovary cells. It is given "
        "as a 150 mg subcutaneous injection every four weeks for 52 weeks.",
        "Prefilled syringes are stored refrigerated and allowed to reach room temperature for 30 minutes before use.",
    ),
    "opioid": (
        "{p} is an abuse-deterrent extended-release tablet of oxycodone hydrochloride (10, 20 and 40 mg) given twice "
        "daily, titrated over three weeks, compared with matching placebo.",
        "Bottles are counted at every dispensing and return visit and kept in a locked, substantially constructed "
        "cabinet in the investigational pharmacy.",
    ),
    "benzodiazepine": (
        "{p} is a fixed-dose oral combination of alprazolam extended-release 1 mg with the sponsor's investigational "
        "agent, given once daily for 12 weeks, compared with alprazolam alone.",
        "Bottles are counted at every dispensing and return visit and kept in a locked, substantially constructed "
        "cabinet in the investigational pharmacy.",
    ),
    "small_molecule": (
        "{p} is an oral small-molecule inhibitor supplied as 25 mg and 50 mg film-coated tablets, given once daily "
        "for 52 weeks, compared with matching placebo.",
        "Bottles are counted at every dispensing and return visit.",
    ),
}


def _synopsis(r: Renderer) -> list:
    w, c = r.w, r.w.held_out.config
    product, handling = (t.format(p=w.product) for t in PRODUCT_TEXT[c.product_kind])
    ages = (
        "8 to 17 years at screening, with the written permission of a parent or legal guardian"
        if c.pediatric
        else ("18 to 75 years at screening")
    )
    language = "English or Spanish" if c.spanish else "English"
    sections = [
        ("Title", f"A Phase {w.phase} randomized study of {w.product} in {w.indication}"),
        ("Protocol", f"{w.protocol_number}, version {c.protocol_version}"),
        ("Sponsor", w.sponsor),
        (
            "Objectives",
            "To evaluate the efficacy, safety and tolerability of the study treatment over the treatment "
            "period, and to characterize its pharmacokinetics.",
        ),
        (
            "Design",
            "Multicenter, randomized, double-blind, parallel-group study with a screening period of up to 28 "
            "days, a treatment period and a follow-up visit 30 days after the last dose.",
        ),
        ("Investigational product", product),
        ("Storage and dispensing", handling),
        (
            "Population",
            f"Approximately {w.planned_enrollment} participants aged {ages}, with a documented diagnosis "
            f"of {w.indication}.",
        ),
        (
            "Key inclusion criteria",
            f"Able to read and understand {language} and to give informed consent; stable "
            "background therapy for at least 8 weeks; adequate hepatic and renal function at screening.",
        ),
        (
            "Key exclusion criteria",
            "Participation in another interventional study within 30 days; pregnancy or "
            "breastfeeding; any condition that in the investigator's opinion makes participation unsafe.",
        ),
        (
            "Assessments",
            "Vital signs, physical examination, safety laboratory tests, pharmacokinetic sampling, "
            "questionnaires and adverse event review at each visit, as shown in the schedule of activities.",
        ),
        (
            "Statistics",
            "The primary endpoint is compared between groups with a mixed model for repeated measures; "
            "the sample size gives 90% power at a two-sided alpha of 0.05.",
        ),
    ]
    out = [para(w.sponsor, H2), para("PROTOCOL SYNOPSIS", H1)]
    for heading, text in sections:
        out += [para(heading, H2), para(text)]
    return out


def _dea(r: Renderer) -> list:
    w, dea = r.w, r.w.held_out.dea
    return [
        para("U.S. DEPARTMENT OF JUSTICE, DRUG ENFORCEMENT ADMINISTRATION", H2),
        para("CONTROLLED SUBSTANCE REGISTRATION CERTIFICATE", H1),
        kv(
            [
                ("DEA registration number", dea.number),
                ("Registrant", dea.registrant),
                ("Address", dea.other_location or f"{w.site_name}, {r.address(w.site_address)}"),
                ("Business activity", "PRACTITIONER"),
                ("Schedules", dea.schedules),
                ("Expiration date", r.d(dea.expires)),
                ("Fee paid", "$888"),
            ]
        ),
        para(
            "This certificate is not transferable on change of ownership, control, location or business activity, "
            "and it is not valid after the expiration date.",
            SMALL,
        ),
    ]


def _assent(r: Renderer) -> list:
    w = r.w
    return [
        para(w.site_name, H2),
        para("ASSENT FORM FOR CHILDREN AND TEENAGERS", H1),
        kv(
            [
                ("Protocol", w.protocol_number),
                ("Version", w.held_out.config.consent_version),
                ("IRB approved", r.d(w.held_out.assent_approved_on)),
            ]
        ),
        para(
            "We are doing a research study to learn whether a new medicine helps young people with your illness. "
            "You can say no, and no one will be upset with you. You can stop at any time."
        ),
        para("If you agree, write your name below. Your parent or guardian will also sign a form."),
        grid(["Child's name", "Signature", "Date"], [["", "", ""]]),
    ]


CATEGORY_TEXT = {
    "50.51": "clinical investigation not involving greater than minimal risk",
    "50.52": "clinical investigation involving greater than minimal risk but presenting the prospect of direct "
    "benefit to individual subjects",
    "50.53": "clinical investigation involving greater than minimal risk and no prospect of direct benefit to "
    "individual subjects, but likely to yield generalizable knowledge about the subjects' disorder or condition",
}


def _children(r: Renderer) -> list:
    w, c = r.w, r.w.held_out.config
    return [
        para(w.irb_name, H2),
        para("DETERMINATION: RESEARCH INVOLVING CHILDREN (21 CFR 50, SUBPART D)", H1),
        kv(
            [
                ("Protocol", f"{w.protocol_number} version {c.protocol_version}"),
                ("Principal investigator", w.pi.formal),
                ("Category", f"21 CFR {c.risk_category}"),
            ]
        ),
        para(
            f"The convened IRB reviewed the protocol for the inclusion of children aged 8 to 17 and finds it "
            f"approvable as a {CATEGORY_TEXT[c.risk_category]}. The board's findings are recorded in the minutes. "
            "Consent, permission and assent documents are approved as stamped."
        ),
    ]


def _permission(r: Renderer) -> list:
    w, held = r.w, r.w.held_out
    lines = [
        ["Parent or legal guardian" + (f" {i}" if held.permission_signers > 1 else ""), "", ""]
        for i in range(1, held.permission_signers + 1)
    ]
    return [
        para(w.site_name, H2),
        para("PARENTAL PERMISSION: SIGNATURE PAGE", H1),
        kv([("Protocol", w.protocol_number), ("Consent version", held.config.consent_version)]),
        para(
            "By signing below I give permission for my child to take part in this research study. I have read the "
            "consent form, my questions have been answered, and I will receive a signed copy."
        ),
        grid(["Signer", "Signature", "Date"], [*lines, ["Person obtaining consent", "", ""]]),
    ]


def _short_summary(r: Renderer) -> list:
    w, held = r.w, r.w.held_out
    return [
        para(w.site_name, H2),
        para("WRITTEN SUMMARY FOR SHORT FORM CONSENT", H1),
        kv(
            [
                ("Protocol", w.protocol_number),
                ("Consent version summarized", held.config.consent_version),
                ("IRB approved", r.d(held.short_form_summary_on)),
            ]
        ),
        para(
            "This summary is presented orally, in the participant's language, with a witness present. It covers "
            "every element of the English consent form."
        ),
        grid(["Signer", "Signature", "Date"], [["Witness", "", ""], ["Person obtaining consent", "", ""]]),
    ]


def _translation(r: Renderer, key: str) -> list:
    w = r.w
    t = next(x for x in w.held_out.translations if f"{x.language} {x.consent_version}" == key)
    if t.kind == "short":
        return [
            para(w.site_name, H2),
            para("DOCUMENTO CORTO DE CONSENTIMIENTO INFORMADO", H1),
            kv([("Protocolo", w.protocol_number), ("Idioma", t.language), ("Aprobado por el IRB", r.d(t.approved_on))]),
            para(
                "Se me ha explicado oralmente, en mi idioma y ante un testigo, la información sobre el estudio de "
                "investigación, incluidos sus riesgos, beneficios y alternativas."
            ),
            grid(["Firmante", "Firma", "Fecha"], [["Participante", "", ""], ["Testigo", "", ""]]),
        ]
    return [
        para(w.site_name, H2),
        para("FORMULARIO DE CONSENTIMIENTO INFORMADO", H1),
        kv(
            [
                ("Protocolo", w.protocol_number),
                ("Versión", t.consent_version),
                ("Idioma", t.language),
                ("Aprobado por el IRB", r.d(t.approved_on)),
            ]
        ),
        para(
            "Se le invita a participar en un estudio de investigación. Su participación es voluntaria y puede "
            "retirarse en cualquier momento sin perder los beneficios a los que tiene derecho."
        ),
        grid(["Nombre del participante", "Firma", "Fecha"], [["", "", ""]]),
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
    if description == SYNOPSIS and held.config:
        return _synopsis(r)
    if description == DEA and held.dea:
        return _dea(r)
    if description == ASSENT and held.assent_approved_on:
        return _assent(r)
    if description == CHILDREN and held.config:
        return _children(r)
    if description == PERMISSION and held.permission_signers:
        return _permission(r)
    if description == SHORT_SUMMARY and held.short_form_summary_on:
        return _short_summary(r)
    if description.startswith(f"{TRANSLATED}: "):
        return _translation(r, description.removeprefix(f"{TRANSLATED}: "))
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

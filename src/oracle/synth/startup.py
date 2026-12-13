"""Renderers for the Appendix C start-up records: roster, agreements, shipments, systems and monitoring reports."""

from reportlab.platypus import Spacer

from oracle.documents import (
    Advertisement,
    Agreement,
    CertificateOfAnalysis,
    DataToolSample,
    FinancialArrangement,
    IndAcknowledgment,
    InsuranceStatement,
    IpHandlingInstructions,
    IpLabel,
    IrbRoster,
    MonitoringReport,
    ParticipantMaterial,
    ShipmentRecord,
    SystemManual,
    SystemTrainingLog,
    UnblindingProcedure,
)
from oracle.synth.longform import scheduled_visits
from oracle.synth.pdf import BODY, H1, H2, SMALL, Renderer, grid, kv, para

FLYER_AGES = {False: "18 or older", True: "8 to 17 years old, with a parent or guardian's permission,"}
CAUTION = "Caution: New Drug--Limited by Federal (or United States) law to investigational use."


def yes_no(value: bool | None) -> str:
    return {True: "Yes", False: "No"}.get(value, "")


def irb_roster(r: Renderer, f: IrbRoster) -> list:
    rows = [
        [
            m.name or "",
            m.degrees or "",
            m.capacity or "",
            "Scientific" if m.scientific else "Nonscientific",
            yes_no(m.affiliated),
            "Voting" if m.voting else "Alternate",
        ]
        for m in f.members
    ]
    return [
        para(f.irb_name or "", H2),
        para(r.address(r.w.irb_address), SMALL),
        para("IRB MEMBERSHIP ROSTER", H1),
        kv([("Effective date", r.d(f.effective_date))]),
        grid(
            [
                "Member",
                "Degrees",
                "Representative capacity",
                "Primary concerns",
                "Affiliated with IRB institution",
                "Status",
            ],
            rows,
        ),
        para("Alternate members vote only when they substitute for an absent member of the same capacity.", SMALL),
    ]


def data_tool_sample(r: Renderer, f: DataToolSample) -> list:
    visits = scheduled_visits(r.w.required_equipment)
    visits |= {"Demographics": "Screening", "Study drug administration": visits["Dispense study drug"]}
    method = "Completed by the participant" if f.tool_kind == "Participant questionnaire" else "Entered in the eCRF"
    rows = [[form, visits.get(form, ""), method] for form in f.forms]
    return [
        para(r.w.sponsor, H2),
        para(f"SAMPLE {f.tool_kind or ''}".upper(), H1),
        kv(
            [
                ("Protocol", f.protocol_number or ""),
                ("Matches protocol version", f.protocol_version or ""),
                ("Version", f.version or ""),
                ("Version date", r.d(f.version_date)),
            ]
        ),
        grid(["Form", "Collected", "Method"], rows),
        para("Sample pages only. Blank forms; no participant data.", SMALL),
    ]


def participant_material(r: Renderer, f: ParticipantMaterial) -> list:
    w = r.w
    stamp = (
        f"<b>{w.irb_name.upper()} APPROVED {r.d(f.irb_approval_stamp_date)}</b>" if f.irb_approval_stamp_date else ""
    )
    return [
        para(stamp, SMALL),
        para((f.title or "").upper(), H1),
        kv(
            [("Protocol", f.protocol_number or ""), ("Version", f.version or ""), ("Version date", r.d(f.version_date))]
        ),
        para("Keep your study drug in its original package and store it as the label says."),
        para("Take the study drug exactly as the study team shows you. Do not share it with anyone."),
        para("Bring all study drug packages, used and unused, to every study visit."),
        para(f"If you have a problem or a question about your study drug, call the study team at {w.study_phone}."),
    ]


def advertisement(r: Renderer, f: Advertisement) -> list:
    w = r.w
    stamp = (
        f"<b>{w.irb_name.upper()} APPROVED {r.d(f.irb_approval_stamp_date)}</b>"
        if f.irb_approval_stamp_date
        else ("<b>DRAFT. NOT YET REVIEWED BY AN IRB.</b>")
    )
    return [
        para(stamp, SMALL),
        para(f"RESEARCH STUDY: {w.indication.upper()}", H1),
        para(
            f"{w.site_name} is looking for {w.population} with {w.indication} to take part in a research study of an "
            "investigational medicine."
        ),
        para(
            f"You may be able to take part if you are {FLYER_AGES[w.pediatric]} and have this condition. "
            "Study visits and study related tests are provided as described in the consent form."
        ),
        kv([("To learn more, call", w.study_phone), ("Site", f"{w.site_name}<br/>{r.address(w.site_address)}")]),
        para(f"{f.medium}, version {f.version}, dated {r.d(f.version_date)}. Protocol {f.protocol_number}.", SMALL),
    ]


def financial_arrangement(r: Renderer, f: FinancialArrangement) -> list:
    rows = [
        ["Start-up fee (non-refundable)", f"${f.startup_fee_usd}.00"],
        ["Per completed participant", f"${f.per_participant_usd}.00"],
        ["Payment terms", f.payment_terms or ""],
    ]
    return [
        para("EXHIBIT B: STUDY BUDGET AND PAYMENT SCHEDULE", H1),
        kv(
            [
                ("Sponsor", f.sponsor or ""),
                ("Institution", f.institution or ""),
                ("Protocol", f.protocol_number or ""),
                ("Budget date", r.d(f.budget_date)),
            ]
        ),
        grid(["Item", "Amount"], rows),
        para(
            "Screen failures and early terminations are paid pro rata by completed visits. Pass-through costs are "
            "invoiced at cost."
        ),
    ]


def insurance_statement(r: Renderer, f: InsuranceStatement) -> list:
    return [
        para(f.insurer or "", H2),
        para("CERTIFICATE OF CLINICAL TRIAL INSURANCE", H1),
        kv(
            [
                ("Insured sponsor", f.insured or ""),
                ("Policy number", f.policy_number or ""),
                ("Protocol", f.protocol_number or ""),
                ("Certificate issued", r.d(f.issued_date)),
                ("Coverage period", f"{r.d(f.coverage_start)} to {r.d(f.coverage_end)}"),
                ("Limit per occurrence", f"${f.per_occurrence_limit_usd // 1_000_000} million"),
            ]
        ),
        para(
            "This certificate evidences coverage for bodily injury to participants arising from the study "
            "named above, subject to the terms of the policy."
        ),
    ]


def agreement(r: Renderer, f: Agreement) -> list:
    w = r.w
    first, second = f.parties[0], f.parties[-1]
    if f.kind == "clinical_trial_agreement":
        clauses = [
            "The institution will conduct the study under the protocol and Good Clinical Practice.",
            "The sponsor will pay for the study according to Exhibit B, the study budget.",
            "The sponsor will indemnify the institution for injury caused by the study drug, as insured.",
            "The institution will retain study records for the period required by law.",
        ]
        labels = ("Signed for the institution", "Signed for the sponsor")
    else:
        clauses = [
            "The provider will review the study and issue its determinations in writing.",
            "The institution will submit required materials and report unanticipated problems.",
            "Each party will keep the other's confidential information private.",
        ]
        labels = ("Signed for the institution", "Signed for the provider")
    return [
        para(f.title or "", H1),
        para(f"This agreement is between {first} and {second} for protocol {f.protocol_number}: {w.title}."),
        kv([("Effective date", r.d(f.effective_date))]),
        *(para(f"{i}. {c}") for i, c in enumerate(clauses, 1)),
        Spacer(1, 8),
        *r.signature(f.institution_signature, labels[0]),
        *r.signature(f.counterparty_signature, labels[1]),
    ]


def ip_handling(r: Renderer, f: IpHandlingInstructions) -> list:
    w = r.w
    return [
        para(w.sponsor, H2),
        para("PHARMACY MANUAL: INVESTIGATIONAL PRODUCT HANDLING", H1),
        kv(
            [
                ("Protocol", f.protocol_number or ""),
                ("Version", f.version or ""),
                ("Version date", r.d(f.version_date)),
                ("Storage", f.storage or ""),
            ]
        ),
        para("Receipt", H2),
        para(
            "Inspect each shipment on arrival, record the condition and the temperature monitor reading, and "
            "confirm receipt in the IRT. Quarantine the shipment until the sponsor issues the site activation notice."
        ),
        para("Storage and dispensing", H2),
        para(
            f"Store {w.product} at {f.storage}. Dispense only to randomized participants, as assigned by the IRT, "
            "and only on a prescription from an investigator."
        ),
        para("Accountability and return", H2),
        para(
            "Record each kit received, dispensed, returned and destroyed. Do not destroy product until the monitor "
            "has reconciled it."
        ),
    ]


def shipment_record(r: Renderer, f: ShipmentRecord) -> list:
    rows = [[line.item or "", line.lot or "n/a", str(line.quantity or ""), r.d(line.expiry_date)] for line in f.lines]
    ip = f.kind == "investigational_product"
    received = (
        [("Received", r.d(f.received_date)), ("Received by", f.received_by or "")]
        if f.received_date
        else [("Received", "In transit")]
    )
    return [
        para(r.w.sponsor, H2),
        para(
            "INVESTIGATIONAL PRODUCT SHIPMENT AND RECEIPT RECORD"
            if ip
            else "STUDY SUPPLIES SHIPMENT AND RECEIPT RECORD",
            H1,
        ),
        kv(
            [
                ("Shipment ID", f.shipment_id or ""),
                ("Protocol", f.protocol_number or ""),
                ("Carrier", f.carrier or ""),
                ("Shipped", r.d(f.ship_date)),
                *received,
            ]
        ),
        grid(["Item", "Lot", "Quantity", "Expiry"], rows),
        para(
            f"Temperature monitor: {'within range' if f.temperature_within_range else 'excursion reported'}. "
            + (
                f"Receipt confirmed in the IRT on {r.d(f.received_date)}. Held in quarantine pending the site "
                "activation notice."
                if ip and f.received_date
                else "Held in quarantine pending the site activation notice."
                if ip
                else "Stored in the clinic supply room."
            )
        ),
    ]


def unblinding_procedure(r: Renderer, f: UnblindingProcedure) -> list:
    return [
        para(r.w.sponsor, H2),
        para("EMERGENCY UNBLINDING PROCEDURE", H1),
        kv(
            [
                ("Protocol", f.protocol_number or ""),
                ("Version", f.version or ""),
                ("Version date", r.d(f.version_date)),
                ("Method", f.method or ""),
            ]
        ),
        para(
            "Unblind only when knowing the treatment is needed to care for a participant in an emergency. "
            "An investigator logs in to the IRT, selects Emergency Unblind, gives the reason and confirms. "
            "The treatment assignment is shown on screen and the sponsor is notified automatically."
        ),
        para(f"If the IRT is unavailable, call the 24-hour medical monitor line at {f.emergency_phone}."),
        para(
            "Document the reason and the time in the source record and tell the sponsor promptly. Other site staff "
            "stay blinded."
        ),
    ]


def system_manual(r: Renderer, f: SystemManual) -> list:
    name = "IRT USER MANUAL" if f.system == "IRT" else "EDC / eCRF USER MANUAL"
    topics = (
        "Logging in, randomizing a participant, requesting drug resupply, confirming receipt of shipments and "
        "emergency unblinding."
        if f.system == "IRT"
        else "Logging in, entering visit data, resolving queries, signing eCRF pages and reading audit trail entries."
    )
    return [
        para(r.w.sponsor, H2),
        para(name, H1),
        kv(
            [("Protocol", f.protocol_number or ""), ("Version", f.version or ""), ("Version date", r.d(f.version_date))]
        ),
        para("Contents", H2),
        para(topics),
        para("Each user receives an individual account after training. Accounts are not shared.", SMALL),
    ]


def system_training_log(r: Renderer, f: SystemTrainingLog) -> list:
    rows = [[e.name or "", e.system or "", r.d(e.training_date), r.d(e.access_granted_date)] for e in f.entries]
    return [
        para("SYSTEM TRAINING AND ACCESS LOG: IRT AND EDC", H1),
        kv([("Protocol", f.protocol_number or "")]),
        grid(["User", "System", "Training date", "Account access granted"], rows),
    ]


def monitoring_report(r: Renderer, f: MonitoringReport) -> list:
    w = r.w
    selection = f.kind == "site_selection"
    return [
        para(w.sponsor, H2),
        para("SITE SELECTION VISIT REPORT" if selection else "SITE INITIATION VISIT REPORT", H1),
        kv(
            [
                ("Protocol", f.protocol_number or ""),
                ("Site", w.site_name),
                ("Visit date", r.d(f.visit_date)),
                ("Report date", r.d(f.report_date)),
                ("Monitor", f.monitor or ""),
            ]
        ),
        para("Attendees", H2),
        grid(["Name"], [[a] for a in f.attendees]),
        para("Summary", H2),
        para(
            "The monitor assessed the site's facilities, patient population, staffing and prior research experience, "
            f"and toured {w.labs[0].name}, which will run the protocol's local safety tests for the site. "
            "The site is considered suitable and is recommended for selection."
            if selection
            else "Protocol overview and amendment history; eligibility; informed consent process; investigational "
            "product receipt, storage and accountability; safety reporting; EDC and IRT training; laboratory kits and "
            "sample shipping; regulatory binder review. The sponsor issues the activation notice after its own review "
            "of the binder."
        ),
    ]


def ip_label(r: Renderer, f: IpLabel) -> list:
    w = r.w
    return [
        para("SAMPLE INVESTIGATIONAL PRODUCT CONTAINER LABEL", H1),
        kv(
            [
                ("Protocol", f.protocol_number or ""),
                ("Product", w.product),
                ("Sponsor", f"{w.sponsor}"),
                ("Label version date", r.d(f.version_date)),
                (
                    "Label text",
                    CAUTION if f.caution_statement else "For clinical study use. Keep out of reach of children.",
                ),
            ]
        ),
        para("Kit number, participant number and lot are printed per container.", SMALL),
    ]


def ind_acknowledgment(r: Renderer, f: IndAcknowledgment) -> list:
    return [
        para("DEPARTMENT OF HEALTH AND HUMAN SERVICES, FOOD AND DRUG ADMINISTRATION", SMALL),
        para("IND ACKNOWLEDGMENT (COPY HELD BY THE SITE)", H1),
        kv(
            [
                ("IND number", f.ind_number or ""),
                ("Sponsor", r.w.sponsor),
                ("Application received", r.d(f.received_date)),
                ("Letter date", r.d(f.letter_date)),
                ("Study may proceed on", r.d(f.may_proceed_date)),
            ]
        ),
        para("Your IND is in effect 30 days after the date FDA received it unless FDA notifies you otherwise.", BODY),
    ]


def certificate_of_analysis(r: Renderer, f: CertificateOfAnalysis) -> list:
    return [
        para(r.w.sponsor, H2),
        para("CERTIFICATE OF ANALYSIS", H1),
        kv(
            [
                ("Product", r.w.product),
                ("Lot", f.lot or ""),
                ("Released", r.d(f.release_date)),
                ("Retest or expiry", r.d(f.expiry_date)),
                ("Result", "Meets specification"),
            ]
        ),
    ]


RENDERERS = {
    IrbRoster: irb_roster,
    DataToolSample: data_tool_sample,
    ParticipantMaterial: participant_material,
    Advertisement: advertisement,
    FinancialArrangement: financial_arrangement,
    InsuranceStatement: insurance_statement,
    Agreement: agreement,
    IpHandlingInstructions: ip_handling,
    ShipmentRecord: shipment_record,
    UnblindingProcedure: unblinding_procedure,
    SystemManual: system_manual,
    SystemTrainingLog: system_training_log,
    MonitoringReport: monitoring_report,
    IpLabel: ip_label,
    IndAcknowledgment: ind_acknowledgment,
    CertificateOfAnalysis: certificate_of_analysis,
}

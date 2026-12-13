# ruff: noqa: E501
# Record names are quoted exactly from the guideline, so long lines stay whole.
"""ICH E6(R3) Appendix C essential records and how far the audit covers each.

Names are exact from the Essential Records Table of the 16 June 2026 consolidated guideline (printed pp.79-81).
This is the one place to update when a document type or check is added: set the row's status, doc types and
requirement ids. `nodes` are board keys (spine node or person-record pill) the coverage table links to.
"""

from dataclasses import dataclass
from enum import StrEnum


class Coverage(StrEnum):
    CHECKED = "checked"
    MODELED = "modeled"
    NOT_GENERATED = "not_generated"
    OUT_OF_SCOPE = "out_of_scope"


COVERAGE_LABEL = {
    Coverage.CHECKED: "Modeled and checked",
    Coverage.MODELED: "Modeled, not checked",
    Coverage.NOT_GENERATED: "Not generated yet",
    Coverage.OUT_OF_SCOPE: "Out of scope for a site activation audit",
}


@dataclass(frozen=True)
class EssentialRecord:
    id: str
    name: str
    prestart: bool
    holder: str
    status: Coverage
    doc_types: tuple[str, ...] = ()
    requirements: tuple[str, ...] = ()
    nodes: tuple[str, ...] = ()
    note: str = ""
    appendix_c: bool = True


C, M, G, X = Coverage.CHECKED, Coverage.MODELED, Coverage.NOT_GENERATED, Coverage.OUT_OF_SCOPE
SITE, SPONSOR, CONTRACTS = "site", "sponsor", "contracts office"
AFTER = "accrues after the trial starts"
SPONSOR_ONLY = "held by the sponsor, not the site file"

RECORDS = (
    EssentialRecord(
        "1",
        "Investigator's Brochure or basic product information brochure (e.g., summary of product characteristics, package leaflet or labelling)",
        True,
        "site, shared with sponsor",
        C,
        ("investigator_brochure",),
        ("ib.missing",),
        ("ib",),
    ),
    EssentialRecord(
        "2",
        "Signed protocol and subsequent amendments during the trial",
        True,
        "site, shared with sponsor",
        C,
        ("protocol", "protocol_signature_page"),
        ("protocol.missing", "protocol.signature_missing", "document.version_missing"),
        ("pv", "sigpage"),
    ),
    EssentialRecord(
        "3",
        "Dated, documented approval/favourable opinion of IRB/IEC of information provided to the IRB/IEC",
        True,
        SITE,
        C,
        ("irb_letter",),
        (
            "irb.approval_missing",
            "irb.site_mismatch",
            "irb.protocol_version_not_approved",
            "irb.approval_expired",
            "training.before_irb_approval",
        ),
        ("irba",),
    ),
    EssentialRecord(
        "4",
        "IRB/IEC composition",
        True,
        "site, or a link to the IRB's roster",
        C,
        ("irb_roster",),
        ("irb.composition_invalid",),
        ("irb",),
        "Checked against 21 CFR 56.107(a), (c) and (d). Gender and profession mix, 56.107(b), is not on the roster.",
    ),
    EssentialRecord(
        "5",
        "Regulatory authority(ies) authorisation, approval and/or notification of the protocol and of subsequent amendments during the trial (where required)",
        True,
        SPONSOR,
        M,
        ("ind_acknowledgment",),
        note="The sponsor holds the authorization; the site files a copy of FDA's IND acknowledgment. Generated for "
        "IND studies, not checked.",
    ),
    EssentialRecord("6", "Completed signed and dated informed consent forms", False, SITE, X, note=AFTER),
    EssentialRecord(
        "7", "Completed participant identification code list and enrolment log", False, SITE, X, note=AFTER
    ),
    EssentialRecord(
        "8",
        "Notification by originating investigator to sponsor of serious adverse events (SAEs) and related reports; notification of SUSARs and other safety information",
        False,
        "site and sponsor",
        X,
        note=AFTER,
    ),
    EssentialRecord(
        "9",
        "Interim or annual reports to IRB/IEC and regulatory authority(ies) (where required)",
        False,
        SITE,
        X,
        note=AFTER,
    ),
    EssentialRecord("10", "Source records", False, SITE, X, note=AFTER),
    EssentialRecord(
        "11",
        "Data and relevant metadata (including documentation of data corrections) in the data acquisition tools",
        False,
        SPONSOR,
        X,
        note=AFTER,
    ),
    EssentialRecord(
        "12", "Final report to IRB/IEC and regulatory authority(ies), where required", False, SITE, X, note=AFTER
    ),
    EssentialRecord("13", "Interim (where applicable) and final clinical trial reports", False, SPONSOR, X, note=AFTER),
    EssentialRecord(
        "14",
        "Sample of data acquisition tools (e.g., case report forms (CRFs), diaries, clinical outcome assessments, including patient-reported outcomes) that are provided to the investigator and/or IRB/IEC",
        True,
        SITE,
        M,
        ("data_tool_sample",),
        note="Sample CRF pages and a symptom questionnaire. No rule sets their content.",
    ),
    EssentialRecord(
        "15a",
        "Sample of information given to trial participants: Informed consent materials (including all applicable translations)",
        True,
        SITE,
        C,
        ("consent_form",),
        ("irb.consent_version_not_approved",),
        ("consent",),
        "Translations are not generated.",
    ),
    EssentialRecord(
        "15b",
        "Sample of information given to trial participants: Any other documented information (e.g., instructions for use of an investigational product or a device)",
        True,
        SITE,
        M,
        ("participant_material",),
        note="Study drug instructions for use, stamped by the IRB. Not checked: no verified rule covers it.",
    ),
    EssentialRecord(
        "15c",
        "Sample of information given to trial participants: Advertisement for participant recruitment",
        True,
        SITE,
        C,
        ("advertisement",),
        ("advertisement.not_irb_approved",),
        ("irb",),
        "FDA guidance says advertisements should be approved by the IRB as part of initial review.",
    ),
    EssentialRecord(
        "16",
        "Arrangement between parties on the financial aspects of the trial",
        True,
        CONTRACTS,
        M,
        ("financial_arrangement",),
        note="Budget and payment terms as an exhibit to the clinical trial agreement. No rule sets their content.",
    ),
    EssentialRecord(
        "17",
        "Insurance statement",
        True,
        f"{CONTRACTS} or sponsor",
        M,
        ("insurance_statement",),
        note="US drug trials have no insurance rule; ICH E6(R3) leaves it to applicable requirements.",
    ),
    EssentialRecord(
        "18",
        "Signed agreement between involved parties, for example: Investigator/institution and sponsor; Investigator/institution and service providers; Sponsor and service providers; Sponsor and IDMC and/or adjudication committee members",
        True,
        CONTRACTS,
        C,
        ("agreement",),
        ("agreement.cta_missing",),
        ("study",),
        "Only the clinical trial agreement is checked, as sponsor practice. The IRB services agreement is generated and not checked.",
    ),
    EssentialRecord(
        "19",
        "Documentation of selection, assessment and oversight of service providers conducting important trial-related activities",
        True,
        SPONSOR,
        X,
        note=SPONSOR_ONLY,
    ),
    EssentialRecord(
        "20",
        "Relevant documents evidencing qualifications of investigator(s) and sub-investigator(s) (e.g., curriculum vitae) involved in conducting the trial",
        True,
        SITE,
        C,
        ("cv", "medical_license"),
        (
            "cv.missing",
            "cv.unsigned",
            "cv.stale",
            "license.missing",
            "license.state_mismatch",
            "license.expired",
        ),
        ("cv", "license"),
    ),
    EssentialRecord(
        "21",
        "Trial-specific training records",
        True,
        SITE,
        C,
        ("training_log", "gcp_certificate", "task_credential"),
        (
            "training.gcp_missing",
            "training.gcp_expired",
            "training.protocol_missing",
            "training.protocol_version_outdated",
            "training.after_delegation_start",
            "training.task_credential_lapsed",
        ),
        ("gcp", "training"),
    ),
    EssentialRecord(
        "22",
        "Documentation of delegation of trial-related activities by the investigator",
        True,
        SITE,
        C,
        ("delegation_log", "delegation_task_matrix", "activity_log"),
        (
            "delegation.log_missing",
            "delegation.pi_authorization_missing",
            "delegation.authorized_after_start",
            "delegation.task_outside_role",
            "delegation.task_not_permitted_by_sponsor",
            "delegation.log_entry_not_delegated",
        ),
        ("delegation", "task"),
    ),
    EssentialRecord(
        "23",
        "Signature sheet documenting signatures and initials, unless only electronic signatures are used (of investigator and individuals delegated by the investigator) (can be combined with documentation of delegation above)",
        True,
        SITE,
        M,
        ("delegation_log",),
        (),
        ("delegation",),
        "Combined with the delegation log; signatures are modeled, not checked.",
    ),
    EssentialRecord(
        "24",
        "Normal value(s)/range(s) for medical/laboratory/technical procedure(s) and/or test(s) included in the protocol",
        True,
        "site, if a local lab",
        C,
        ("lab_normal_ranges",),
        ("lab.normal_ranges_missing", "lab.normal_ranges_wrong_lab"),
        ("ranges",),
    ),
    EssentialRecord(
        "25",
        "Certification or accreditation or other documentation including of validation (where required) to confirm the suitability of medical/laboratory/technical procedures/tests used during the trial conduct",
        True,
        "site, or a central-resources link",
        C,
        ("lab_certificate",),
        ("lab.certificate_missing", "lab.certificate_expired", "lab.identity_mismatch", "form1572.lab_not_listed"),
        ("labcert", "lab"),
    ),
    EssentialRecord(
        "26",
        "Documentation of collection, processing and shipment of body fluids/tissue samples",
        False,
        SITE,
        X,
        note=AFTER,
    ),
    EssentialRecord("27", "Documentation of body fluids/tissue samples storage conditions", False, SITE, X, note=AFTER),
    EssentialRecord(
        "28", "Record of retained body fluids/tissue samples at the end of the trial", False, SITE, X, note=AFTER
    ),
    EssentialRecord(
        "29",
        "Sample of label(s) attached to investigational product container(s)",
        False,
        SPONSOR,
        C,
        ("ip_label",),
        ("ip_label.caution_statement_missing",),
        note="Not asterisked; the site holds a sample. Checked for the 21 CFR 312.6(a) caution statement on IND studies.",
    ),
    EssentialRecord(
        "30",
        "Instructions for handling of investigational product(s) and trial-related materials (if not included in protocol or Investigator's Brochure), for example, pharmacy manual",
        True,
        "site or pharmacy",
        M,
        ("ip_handling_instructions",),
        note="Storage agrees with the refrigerator the protocol requires. Not checked.",
    ),
    EssentialRecord(
        "31",
        "Shipping records for investigational product(s) and trial-related materials",
        True,
        "site or pharmacy",
        M,
        ("shipment_record",),
        note="A drug shipment held in quarantine and a supplies shipment, each received by delegated staff. Not checked.",
    ),
    EssentialRecord(
        "32",
        "Certificate(s) of analysis of investigational product(s) shipped",
        True,
        SPONSOR,
        M,
        ("certificate_of_analysis",),
        note="Sponsor TMF record; sites often keep the copy that ships with the drug. Not checked.",
    ),
    EssentialRecord(
        "33",
        "Investigational product(s) accountability at investigator site",
        False,
        SITE,
        C,
        ("ip_accountability_log",),
        ("ip.accountability_unreconciled",),
        note="Accrues after start, but a record filed with receipt entries is checked: each balance follows from the "
        "quantities in and out, and units received match the shipment receipts.",
    ),
    EssentialRecord(
        "34",
        "Documentation of investigational product storage conditions, including during shipment",
        False,
        SITE,
        X,
        note=AFTER,
    ),
    EssentialRecord(
        "35", "Records of relabelling of investigational product at the investigator site", False, SITE, X, note=AFTER
    ),
    EssentialRecord(
        "36",
        "Documentation of investigational product destruction or alternative disposition",
        False,
        SITE,
        X,
        note=AFTER,
    ),
    EssentialRecord(
        "37",
        "Emergency decoding procedures for blinded trials",
        True,
        "site, if blinded",
        C,
        ("unblinding_procedure",),
        ("blinding.emergency_procedure_missing",),
        ("study",),
        "Every generated study is double-blind, so the open-label exemption is not exercised.",
    ),
    EssentialRecord("38", "Master randomisation list", True, SPONSOR, X, note=SPONSOR_ONLY),
    EssentialRecord(
        "39",
        "Instructions for use of important trial-specific systems (e.g., interactive response technologies (IRTs) user manual, electronic CRF (eCRF) manual)",
        True,
        SITE,
        C,
        ("system_manual", "system_training_log"),
        ("training.system_missing", "training.system_after_access"),
        ("training",),
        "The manuals are generated; the checks read the system training log.",
    ),
    EssentialRecord(
        "40",
        "Records demonstrating fitness for purpose (e.g., maintenance and calibration) for equipment used for important trial activities",
        True,
        SITE,
        C,
        ("equipment_inventory", "equipment_calibration"),
        ("equipment.calibration_missing", "equipment.calibration_overdue", "equipment.id_mismatch"),
        ("cal", "inv", "asset"),
    ),
    EssentialRecord("41", "Treatment allocation and decoding documentation", False, SPONSOR, X, note=AFTER),
    EssentialRecord("42", "Completed participants screening log", False, SITE, X, note=AFTER),
    EssentialRecord(
        "43",
        "Site monitoring reports (including site selection, initiation, routine and close-out)",
        True,
        "sponsor writes them; the site holds visit logs and letters",
        M,
        ("monitoring_report",),
        note="Site selection and initiation reports, the two asterisked types. Not checked.",
    ),
    EssentialRecord("44", "Centralised monitoring reports", False, SPONSOR, X, note=SPONSOR_ONLY),
    EssentialRecord(
        "45",
        "Records and reports of noncompliance including protocol deviations and corrective and preventative actions",
        False,
        "site and sponsor",
        C,
        ("deviation_log", "irb_correspondence_log"),
        ("deviation.irb_submission_overdue",),
        note="Accrues after the trial starts, but a deviation log filed with a sponsor reporting window is checked: each "
        "major deviation is reported to the IRB within the window.",
    ),
    EssentialRecord(
        "46", "Documentation of relevant communications and meetings", False, "site and sponsor", X, note=AFTER
    ),
    EssentialRecord("47", "Audit certificate", False, SPONSOR, X, note=SPONSOR_ONLY),
    EssentialRecord(
        "48",
        "Documentation relating to data finalisation for analysis (e.g., query resolutions, SAE reconciliation, quality control reports, coding completion, output data sets)",
        False,
        SPONSOR,
        X,
        note=AFTER,
    ),
    EssentialRecord(
        "49",
        "Documentation of trial-specific computerised system validation (e.g., specifications, testing, validation report, change control)",
        True,
        SPONSOR,
        X,
        note=SPONSOR_ONLY,
    ),
    EssentialRecord(
        "50",
        "Documentation of the assessment of fitness for purpose for non-trial-specific computerised systems used in the trial (e.g., clinical practice computerised systems)",
        True,
        "site, e.g. the EHR",
        G,
    ),
    EssentialRecord(
        "51",
        "Documentation relating to the statistical considerations and analysis (e.g., sample size calculations, analysis sets decisions, analysis data sets, analysis programs, quality control records and outputs)",
        True,
        SPONSOR,
        X,
        note=SPONSOR_ONLY,
    ),
    EssentialRecord(
        "52",
        "Trial-specific plans (e.g., risk management, monitoring, safety, data management, data validation and statistical analysis) and procedures",
        True,
        SPONSOR,
        X,
        note=SPONSOR_ONLY,
    ),
    EssentialRecord(
        "53",
        "Procedures, meeting minutes and submissions to the IDMC/adjudication committee(s)",
        True,
        SPONSOR,
        X,
        note=SPONSOR_ONLY,
    ),
    EssentialRecord(
        "US-1572",
        "Form FDA 1572 (Statement of Investigator)",
        True,
        SITE,
        C,
        ("form_1572",),
        (
            "form1572.missing",
            "form1572.unsigned",
            "form1572.signer_mismatch",
            "form1572.protocol_mismatch",
            "form1572.irb_mismatch",
            "form1572.subinvestigator_not_listed",
        ),
        ("f1572",),
        "US IND requirement, not an Appendix C row.",
        appendix_c=False,
    ),
    EssentialRecord(
        "US-FD",
        "Financial disclosure forms (21 CFR 54)",
        True,
        SITE,
        C,
        ("financial_disclosure",),
        ("financial_disclosure.missing",),
        ("fd",),
        "US IND requirement, not an Appendix C row.",
        appendix_c=False,
    ),
    EssentialRecord(
        "US-SPONSOR",
        "Sponsor site activation requirements (documentation parameters stricter than the default)",
        True,
        "site, shared with sponsor",
        M,
        ("sponsor_requirements",),
        (),
        (),
        "Not an Appendix C row. Read as parameters: CV age and GCP validity replace the audit defaults, so the "
        "same binder can pass one sponsor and fail another.",
        appendix_c=False,
    ),
)


def coverage_rows(known_requirements: set[str]) -> list[dict]:
    return [
        {
            "id": r.id,
            "name": r.name,
            "prestart": r.prestart,
            "holder": r.holder,
            "status": r.status.value,
            "doc_types": list(r.doc_types),
            "requirements": [q for q in r.requirements if q in known_requirements],
            "nodes": list(r.nodes),
            "note": r.note,
            "appendix_c": r.appendix_c,
        }
        for r in RECORDS
    ]


def counts() -> dict[str, int]:
    out = {s.value: 0 for s in Coverage}
    for r in RECORDS:
        if r.appendix_c:
            out[r.status.value] += 1
    return out

"""Renderers for long documents: protocol, IB, consent, IRB letters, CVs and correspondence.

Checked facts come only from Document.facts. Corpus prose and Faker detail add volume and
must never state a fact a check reads.
"""

import random
import re
from datetime import timedelta

from faker import Faker
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Spacer

from oracle.documents import (
    ConsentForm,
    CurriculumVitae,
    EquipmentKind,
    InvestigatorBrochure,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    Other,
    Protocol,
    Role,
)
from oracle.synth.corpus import passages
from oracle.synth.pdf import BODY, H1, H2, SMALL, Renderer, grid, kv, para
from oracle.synth.truth.render import held_out_page
from oracle.synth.world import EXPECTED_REACTIONS, TRAINING_YEARS

EQUIPMENT_PROCEDURES = {
    EquipmentKind.BP_MONITOR: (
        "Vital signs",
        "Seated blood pressure and pulse are measured with a validated automated monitor after the participant "
        "has rested for 5 minutes, and are repeated once if the first reading is above the limits below. A "
        "participant whose screening blood pressure is 160/100 mmHg or higher on both readings is not eligible.",
    ),
    EquipmentKind.ECG: (
        "12-lead ECG",
        "A 12-lead ECG is recorded in triplicate, approximately two minutes apart, after the participant has "
        "rested supine for at least 10 minutes. Tracings are printed, signed and dated by an investigator.",
    ),
    EquipmentKind.CENTRIFUGE: (
        "PK sample processing",
        "Pharmacokinetic blood samples are collected into K2-EDTA tubes and centrifuged at 1500 g for 10 minutes "
        "at 4 °C within 30 minutes of collection, using a refrigerated centrifuge.",
    ),
    EquipmentKind.FREEZER: (
        "Sample storage",
        "Plasma aliquots are frozen upright and stored at -70 °C or colder in a monitored ultra-low freezer "
        "until batch shipment on dry ice.",
    ),
    EquipmentKind.REFRIGERATOR: (
        "Study drug storage",
        "Study drug is stored at 2-8 °C in a temperature-monitored pharmacy refrigerator. Excursions are "
        "reported to the sponsor before any affected kit is dispensed.",
    ),
    EquipmentKind.SCALE: (
        "Body weight",
        "Body weight is measured without shoes and in light clothing on the same calibrated scale at every visit, "
        "and is used to confirm the weight-based dose band.",
    ),
}
PROTOCOL_CONTENTS = [
    ("1", "Background"),
    ("2", "Rationale"),
    ("3", "Objectives and Endpoints"),
    ("4", "Study Design"),
    ("5", "Study Population"),
    ("6", "Study Treatment"),
    ("7", "Concomitant Therapy"),
    ("8", "Study Procedures"),
    ("9", "Schedule of Assessments"),
    ("10", "Safety Reporting"),
    ("11", "Statistical Considerations"),
    ("12", "Data Handling and Record Keeping"),
    ("13", "Ethics and Regulatory Considerations"),
    ("14", "Benefit-Risk Assessment"),
    ("15", "Participant Discontinuation"),
    ("16", "Contraception and Pregnancy"),
    ("17", "Blinding and Unblinding"),
    ("18", "Quality Assurance and Quality Control"),
    ("19", "Ethical Conduct of the Study"),
    ("20", "Publication Policy"),
    ("A", "Sample Handling and Shipment"),
    ("B", "Investigator Obligations"),
    ("C", "Source Documents and Record Retention"),
    ("D", "Monitoring, Audits and Inspections"),
    ("E", "Data Protection and Confidentiality"),
    ("F", "Adverse Event Definitions and Assessment"),
    ("G", "Protocol Deviations"),
]
# Corpus prose contradicted the unblinding procedure (who may unblind) and itself (who pays for injuries).
UNBLINDING = (
    "Participants, investigators, site staff and the sponsor's study team remain blinded to treatment assignment. "
    "The blind is broken for an individual participant only when knowing the treatment is needed for that "
    "participant's emergency care. The investigator unblinds through the IRT as described in the site's "
    "emergency unblinding procedure, records the reason and time in the source record, and informs the sponsor "
    "promptly. Other participants remain blinded."
)
INJURY = (
    "If you are hurt because you took part in this study, tell the study doctor right away. The study doctor "
    "will arrange medical treatment for you. Ask the study team who pays for this care before you sign this "
    "form. You do not give up any of your legal rights by signing this form."
)
APPENDICES = [
    (
        "B",
        "Investigator Obligations",
        [
            "The investigator conducts the study in accordance with the signed agreement, the protocol, Good "
            "Clinical Practice and the applicable regulatory requirements. The investigator personally supervises "
            "the conduct of the study and remains responsible for tasks delegated to qualified staff.",
            "The investigator ensures that all persons assisting with the study are adequately informed about the "
            "protocol, the investigational product and their study-related duties and functions.",
            "The investigator permits sponsor monitoring and auditing, review by the IRB, and inspection by "
            "regulatory authorities, and provides direct access to source data and documents.",
            "The investigator reports promptly to the IRB all changes in the research activity and all unanticipated "
            "problems involving risks to participants or others, and makes no changes in the research without IRB "
            "approval, except where necessary to eliminate apparent immediate hazards to participants.",
        ],
    ),
    (
        "C",
        "Source Documents and Record Retention",
        [
            "Source documents include the original records in which clinical findings, observations and other "
            "activities are first recorded, such as clinic charts, laboratory reports, pharmacy dispensing records "
            "and participant-completed questionnaires.",
            "Entries in the case report form are verifiable against source documents. Corrections are dated, "
            "initialed and explained where necessary, and do not obscure the original entry.",
            "Essential documents are retained for the period required by the applicable regulations and the clinical "
            "trial agreement. The sponsor informs the investigator in writing when records are no longer needed. "
            "Records are not destroyed without the sponsor's written agreement.",
            "If the investigator relocates or retires, custody of the records is transferred to a person who accepts "
            "responsibility for them, and the sponsor is notified in writing.",
        ],
    ),
    (
        "D",
        "Monitoring, Audits and Inspections",
        [
            "The sponsor's clinical research associate monitors the study through on-site and remote visits to "
            "verify that the rights and well-being of participants are protected, that reported data are accurate "
            "and complete, and that the study follows the approved protocol and Good Clinical Practice.",
            "The frequency of monitoring visits is set in the monitoring plan and depends on enrollment, data "
            "quality and the findings of earlier visits. Findings are discussed with site staff and documented in a "
            "follow-up letter.",
            "The sponsor or its designee may audit the site. Regulatory authorities may inspect the site at any "
            "time. The investigator notifies the sponsor promptly of any inspection request.",
        ],
    ),
    (
        "E",
        "Data Protection and Confidentiality",
        [
            "Participants are identified on study records only by their participant number. The key linking "
            "participant numbers to identities is kept securely at the site and is not transferred to the sponsor.",
            "Personal information is collected, processed and transferred in accordance with applicable privacy "
            "law and the authorization each participant signs. Access to the electronic data capture system is "
            "role-based and password protected.",
            "Study results may be published or presented in aggregate form without identifying any participant.",
        ],
    ),
    (
        "F",
        "Adverse Event Definitions and Assessment",
        [
            "An adverse event is any untoward medical occurrence in a participant administered a study product, "
            "whether or not it is considered related to the product. A serious adverse event is one that results in "
            "death, is life-threatening, requires or prolongs hospitalization, results in persistent or significant "
            "disability, or is a congenital anomaly, or is an important medical event in the investigator's "
            "judgment.",
            "The investigator assesses each adverse event for seriousness, intensity and relationship to the study "
            "product, and follows each event until it resolves, stabilizes or is otherwise explained.",
            "Intensity is graded as mild (awareness of signs or symptoms that are easily tolerated), moderate "
            "(discomfort enough to interfere with usual activity) or severe (incapacitating, with inability to "
            "perform usual activity).",
        ],
    ),
    (
        "G",
        "Protocol Deviations",
        [
            "A protocol deviation is any change, divergence or departure from the study design or procedures defined "
            "in the protocol. Deviations are recorded in the deviation log and reviewed with the monitor.",
            "Deviations that may affect participant safety, the integrity of the data or the participant's "
            "willingness to continue are reported to the sponsor and, where the IRB's policy requires, to the IRB.",
            "No waivers of eligibility criteria are granted. A participant enrolled in error is discussed with the "
            "medical monitor before any further dosing.",
        ],
    ),
]
ABBREVIATIONS = [
    ["AE", "Adverse event"],
    ["ALT / AST", "Alanine / aspartate aminotransferase"],
    ["CRF", "Case report form"],
    ["EOS", "End of study"],
    ["GCP", "Good Clinical Practice"],
    ["IB", "Investigator's Brochure"],
    ["ICF", "Informed consent form"],
    ["IP", "Investigational product"],
    ["SAE", "Serious adverse event"],
    ["WOCBP", "Women of childbearing potential"],
]
CONSENT_BODY = ParagraphStyle("consent", parent=BODY, fontSize=11.5, leading=16, spaceAfter=6)
VISITS = ["Screening", "Day 1", "Wk 2", "Wk 4", "Wk 8", "Wk 12", "Wk 16", "Wk 24", "EOS"]


SPECIFICS = re.compile(
    r"\b\d+\s*:\s*\d+\b|interactive (voice|web)|\bIVRS\b|\bIWRS\b|\bweeks? \d+|\d+[ -]weeks?|\bday \d+|\d+ hours"
    r"|blood pressure|\bmmhg\b|systolic|diastolic|hypertens|\bserum\b|\burine\b|\bhcg\b"
    r"|\b(?:\w+|\d+)[- ](?:months?|weeks?|days?|years?)\b|\b\d+ ?%"
    r"|diary|future (use|research)|primary (endpoint|analysis|efficacy)"
    r"|\boral(ly)?\b|by mouth|tablet|capsule|intravenous|\binfus|inject|\bvein\b|subcutaneous"
    r"|special part of this form|causality assessments? will be performed by the sponsor|\bphase (?:i|1)\b",
    re.IGNORECASE,
)


OBJECTIVE_CONFLICTS = re.compile(r"\bweeks? \d+|\d+[ -]weeks?|\bday \d+|diary|future (use|research)", re.IGNORECASE)


AGES = {False: "18 years or older", True: "8 to 17 years"}
NOT_PEDIATRIC = re.compile(r"older (age groups|populations)|pediatric|fifth decade|elderly", re.IGNORECASE)
PEDIATRIC_WORDING = [
    (
        r"(?i)an adult male or female aged (eighteen|18) years or older",
        "a male or female child or adolescent aged 8 to 17 years",
    ),
    (r"(?i)at least (eighteen|18) years of age", "between 8 and 17 years of age"),
    (r"\bevery adult\b", "every child or adolescent"),
    (r"\badult patients\b", "pediatric patients"),
    (r"\bAdults\b", "Children and adolescents"),
    (r"\badults\b", "children and adolescents"),
    (r"\badult\b", "pediatric"),
]


def pediatric_text(paragraph: str) -> str:
    """The corpus was written for adult trials; a pediatric trial drops the sentences about older patients."""
    kept = [s for s in re.split(r"(?<=[.;])\s+", paragraph) if not NOT_PEDIATRIC.search(s)]
    text = " ".join(kept)
    for pattern, wording in PEDIATRIC_WORDING:
        text = re.sub(pattern, wording, text)
    return text


def corpus(r: Renderer, section: str, fallback: str) -> list[str]:
    """Corpus passages were written section by section, so only `objectives` may state design specifics."""
    found = passages(r.w.product).get(section, [])
    if r.w.pediatric:
        found = [p for p in map(pediatric_text, found) if p]
    if section != "objectives":
        found = [p for p in found if not SPECIFICS.search(p)]
    else:
        found = [p for p in found if not OBJECTIVE_CONFLICTS.search(p)]
    return [p.replace("{product}", r.w.product) for p in found or [fallback]]


def section(r: Renderer, number: str, title: str, name: str, fallback: str) -> list:
    return [para(f"{number} {title}", H2), *(para(p) for p in corpus(r, name, fallback))]


def numbered(r: Renderer, name: str, fallback: str, *extra: str) -> list:
    return [para(f"{i}. {item}") for i, item in enumerate([*corpus(r, name, fallback), *extra], 1)]


def fake(r: Renderer) -> Faker:
    generator = Faker("en_US")
    generator.seed_instance(r.rng.randrange(2**32))
    return generator


def schedule(required_equipment) -> list[list[str]]:
    """The protocol's schedule of assessments. The sample CRF and questionnaire are built from the same rows."""
    kinds = [k for k in required_equipment if k in EQUIPMENT_PROCEDURES]
    return [
        ["Informed consent", "X", "", "", "", "", "", "", "", ""],
        ["Eligibility review", "X", "X", "", "", "", "", "", "", ""],
        ["Medical history", "X", "", "", "", "", "", "", "", ""],
        ["Physical examination", "X", "X", "", "X", "", "X", "", "X", "X"],
        ["Vital signs", "X", "X", "X", "X", "X", "X", "X", "X", "X"],
        *[
            [EQUIPMENT_PROCEDURES[k][0], "X", "X", "", "X", "", "X", "", "X", "X"]
            for k in kinds
            if k != EquipmentKind.BP_MONITOR
        ],
        ["Hematology and chemistry", "X", "X", "X", "X", "X", "X", "X", "X", "X"],
        ["Pregnancy test (WOCBP)", "X", "X", "", "X", "", "X", "", "X", "X"],
        ["Randomization", "", "X", "", "", "", "", "", "", ""],
        ["Dispense study drug", "", "X", "", "X", "X", "X", "X", "", ""],
        ["Adverse events", "", "X", "X", "X", "X", "X", "X", "X", "X"],
        ["Concomitant medications", "X", "X", "X", "X", "X", "X", "X", "X", "X"],
        ["Symptom questionnaire", "", "X", "", "X", "", "X", "", "X", "X"],
    ]


def scheduled_visits(required_equipment) -> dict[str, str]:
    """Visits at which each scheduled procedure is done, as the sample data collection tools print them."""
    return {
        row[0]: ", ".join(v for v, mark in zip(VISITS, row[1:], strict=True) if mark)
        for row in schedule(required_equipment)
    }


def protocol(r: Renderer, f: Protocol) -> list:
    w = r.w
    major = int(float(f.version)) if f.version else 1
    amendment = f"Amendment {major - 1}" if major > 1 else "Original Protocol"
    kinds = [k for k in f.required_equipment if k in EQUIPMENT_PROCEDURES]
    rows = schedule(f.required_equipment)
    changes = (
        [
            para("Summary of Changes", H2),
            grid(
                ["Section", "Change", "Rationale"],
                [
                    ["Title page", "Updated version number and version date", "Administrative"],
                    ["Throughout", "Corrected typographical and formatting errors", "Administrative"],
                    ["5.2", "Clarified wording of the exclusion criteria; no criterion added or removed", "Clarity"],
                    ["10", "Aligned adverse event terminology with Appendix F", "Consistency"],
                    ["13", "Added the principal investigator's oversight of sub-investigators", "Sponsor request"],
                    ["Appendix C", "Clarified the custody of records when an investigator relocates", "Clarity"],
                    ["Appendix G", "Reworded the statement on eligibility waivers", "Clarity"],
                ]
                if w.long_documents
                else [
                    ["Throughout", "Corrected typographical and formatting errors", "Administrative"],
                    ["13", "Added the principal investigator's oversight of sub-investigators", "Sponsor request"],
                ],
            ),
            PageBreak(),
        ]
        if major > 1
        else []
    )
    regulatory = (
        f"This study is conducted under IND {f.ind_number}. Before enrolling participants, the principal "
        "investigator signs Form FDA 1572, which lists the sub-investigators, and each investigator provides "
        "financial disclosure information to the sponsor."
        if f.ind_number
        else "This study is not conducted under an IND."
    )
    return [
        para(f.sponsor or "", H2),
        para("CLINICAL STUDY PROTOCOL", H1),
        para(f.title or "", H2),
        kv(
            [
                ("Protocol Number", f.protocol_number or ""),
                ("Version", f"{f.version} ({amendment})"),
                ("Version Date", r.d(f.version_date)),
                ("Investigational Product", w.product),
                ("Phase", f.phase or ""),
                ("IND Number", f.ind_number or "Not applicable (study not conducted under an IND)"),
                ("Sponsor", f.sponsor or ""),
            ]
        ),
        Spacer(1, 10),
        para("CONFIDENTIAL: This document contains confidential information belonging to the sponsor.", SMALL),
        PageBreak(),
        para("Table of Contents", H2),
        grid(
            ["Section", "Title"], [[n, t] for n, t in PROTOCOL_CONTENTS if w.long_documents or n.isdigit() or n == "A"]
        ),
        para("List of Abbreviations", H2),
        grid(["Abbreviation", "Meaning"], ABBREVIATIONS),
        PageBreak(),
        *changes,
        para("Synopsis", H2),
        kv(
            [
                ("Population", f"{w.population.capitalize()} with {w.indication}"),
                ("Design", "Randomized, double-blind, placebo-controlled, parallel-group"),
                ("Treatment period", "24 weeks, followed by a 4-week safety follow-up"),
                ("Planned enrollment", f"{w.planned_enrollment} participants at about 40 sites"),
            ]
        ),
        *section(r, "1", "Background", "background", f"{w.indication.capitalize()} remains a serious condition."),
        *section(r, "2", "Rationale", "rationale", f"{w.product} targets a pathway relevant to the disease."),
        *section(r, "3", "Objectives and Endpoints", "objectives", "The primary objective is efficacy at Week 24."),
        *section(r, "4", "Study Design", "design", "Participants are randomized 2:1 to active or placebo."),
        para("5 Study Population", H2),
        para("5.1 Inclusion Criteria", H2),
        *numbered(r, "inclusion", f"{w.population.capitalize()} aged {AGES[w.pediatric]}."),
        para("5.2 Exclusion Criteria", H2),
        *numbered(
            r,
            "exclusion",
            "Any condition that would interfere with participation.",
            "Blood pressure of 160/100 mmHg or higher on both screening readings.",
        ),
        *section(r, "6", "Study Treatment", "treatment", f"{w.product} is supplied as tablets."),
        *section(r, "7", "Concomitant Therapy", "prohibited", "Prohibited medications are listed in the manual."),
        para("8 Study Procedures", H2),
        *(para(p) for p in corpus(r, "efficacy", "Efficacy is assessed at each visit.")),
        para(
            "Safety and eligibility tests are analyzed by the site's local laboratory, which must be certified for "
            f"the tests performed: {', '.join(w.protocol_tests['local'])}. Samples for "
            f"{', '.join(w.protocol_tests['central'])} are analyzed by the central laboratory, {f.central_laboratory}, "
            "according to the laboratory manual."
            + (
                f" {' and '.join(w.protocol_tests['poc']).capitalize()} tests are performed in the clinic at the "
                "point of care."
                if "poc" in w.protocol_tests
                else ""
            )
        ),
        *(para(EQUIPMENT_PROCEDURES[k][1]) for k in kinds),
        para(
            "Equipment used for study assessments is maintained and calibrated according to the manufacturer's "
            "instructions. Maintenance and calibration records are filed in the investigator site file."
        ),
        para("9 Schedule of Assessments", H2),
        grid(["Procedure", *VISITS], rows),
        *section(r, "10", "Safety Reporting", "safety", "Adverse events are recorded from consent onward."),
        *section(r, "11", "Statistical Considerations", "statistics", "The primary analysis uses ANCOVA."),
        *section(r, "12", "Data Handling and Record Keeping", "data", "Source documents are retained."),
        para("13 Ethics and Regulatory Considerations", H2),
        para(
            "The protocol, informed consent form and any amendments are reviewed and approved by the IRB before "
            "implementation. Continuing review occurs at least annually. No participant is enrolled until written "
            "IRB approval of the current protocol and consent form is on file. " + regulatory
        ),
        *(
            [para("The principal investigator oversees the sub-investigators and the tasks delegated to them.")]
            if major > 1
            else []
        ),
        para(
            "Each person performing study tasks is trained on the current protocol before performing those tasks, "
            "and appears on the delegation log with tasks authorized by the principal investigator."
        ),
        *section(r, "14", "Benefit-Risk Assessment", "benefit_risk", "The expected benefit supports the risk."),
        *section(r, "15", "Participant Discontinuation", "discontinuation", "Participants may withdraw at any time."),
        *section(r, "16", "Contraception and Pregnancy", "pregnancy", "Pregnancy must be reported to the sponsor."),
        *(
            [para("17 Blinding and Unblinding", H2), para(UNBLINDING)]
            if w.long_documents
            else section(r, "17", "Blinding and Unblinding", "unblinding", "The blind is broken only in an emergency.")
        ),
        *section(r, "18", "Quality Assurance and Quality Control", "quality", "The sponsor audits sites."),
        *section(r, "19", "Ethical Conduct of the Study", "ethics_conduct", "The study follows GCP."),
        *section(r, "20", "Publication Policy", "publication", "Results are published by the sponsor."),
        para("Appendix A. Sample Handling and Shipment", H2),
        para(
            f"Samples for the central laboratory are labeled with kit barcodes and shipped to {f.central_laboratory} "
            "on Monday to Wednesday only, using the courier and packaging supplied in the laboratory kit."
        ),
        *(
            item
            for letter, title, paragraphs in (APPENDICES if w.long_documents else [])
            for item in (para(f"Appendix {letter}. {title}", H2), *(para(text) for text in paragraphs))
        ),
    ]


def investigator_brochure(r: Renderer, f: InvestigatorBrochure) -> list:
    return [
        para(r.w.sponsor, H2),
        para("INVESTIGATOR'S BROCHURE", H1),
        para(f.product or "", H2),
        kv(
            [
                ("Edition Number", f.edition or ""),
                ("Release Date", r.d(f.edition_date)),
                ("Supersedes", f"Edition {int(f.edition) - 1}" if f.edition and f.edition.isdigit() else ""),
            ]
        ),
        para("CONFIDENTIAL", SMALL),
        PageBreak(),
        *section(r, "1", "Summary of Nonclinical Studies", "nonclinical", "Nonclinical data support dosing."),
        *section(r, "2", "Effects in Humans", "clinical", "Prior clinical experience is summarized here."),
        *section(r, "3", "Physical and Chemical Properties", "ib_properties", "See the pharmacy manual."),
        *section(r, "4", "Guidance for Investigators", "ib_guidance", "Monitor participants for adverse events."),
        para("5 Reference Safety Information", H2),
        para(
            f"For expedited reporting, the expected adverse reactions are {EXPECTED_REACTIONS}. Investigators "
            "should consult the most recent edition of this brochure."
        ),
    ]


def prose(r: Renderer, name: str, fallback: str) -> list:
    return [para(p, CONSENT_BODY) for p in corpus(r, name, fallback)]


def consent(r: Renderer, f: ConsentForm) -> list:
    w = r.w
    stamp = (
        f"<b>{w.irb_name.upper()} APPROVED {r.d(f.irb_approval_stamp_date)}</b>" if f.irb_approval_stamp_date else ""
    )
    return [
        para(stamp, SMALL),
        para("CONSENT TO PARTICIPATE IN A RESEARCH STUDY", H1),
        kv(
            [
                ("Study Title", w.title),
                ("Protocol", f.protocol_number or ""),
                ("Sponsor", w.sponsor),
                ("Consent Version", f.version or ""),
                ("Version Date", r.d(f.version_date)),
            ]
        ),
        para("Why is this study being done?", H2),
        *prose(r, "consent_purpose", "This study tests a new medicine."),
        para("What will happen if I take part?", H2),
        para(
            (
                "You will be assigned by chance"
                if w.long_documents
                else "You will be assigned by chance, like flipping a coin,"
            )
            + f" to receive either {w.product} or a placebo. "
            "A placebo looks like the study drug but contains no active medicine. Neither you nor the study team "
            "will know which one you receive. You will take the study drug for about 24 weeks and return for a "
            "safety visit about 4 weeks later. Visits include blood tests, a physical examination and "
            "questionnaires about your symptoms."
        ),
        *(
            [
                para("What is new in this version?", H2),
                para(
                    "This version corrects typographical and formatting errors. The study visits, risks and "
                    "procedures are unchanged. If you already signed an earlier version, the study team will tell "
                    "you about this version at your next visit."
                ),
            ]
            if f.version and f.version != "1.0"
            else []
        ),
        para("What are the risks and possible benefits?", H2),
        para(f"The side effects seen most often with {w.product} so far are {EXPECTED_REACTIONS}."),
        *prose(r, "consent_risks", "The study drug may cause side effects."),
        para("What other choices do I have?", H2),
        *prose(r, "consent_alternatives", "You may choose not to take part."),
        para("Pregnancy and birth control", H2),
        *(
            para(p, CONSENT_BODY)
            for p in [
                *corpus(r, "consent_pregnancy", "Tell the study doctor if you may be pregnant."),
                "Women who can become pregnant must use an effective method of birth control during the study "
                "and will have a pregnancy test at the visits listed in the schedule.",
            ]
        ),
        para("What happens to my blood samples?", H2),
        *prose(r, "consent_samples", "Samples are used only for this study."),
        para("What if I am injured because of the study?", H2),
        *(
            [para(INJURY, CONSENT_BODY)]
            if w.long_documents
            else prose(r, "consent_injury", "Tell the study doctor right away.")
        ),
        para("Authorization to use and share my health information", H2),
        *prose(r, "consent_privacy", "Your health information is kept private."),
        para("Will I be told about new information?", H2),
        *(
            para(p, CONSENT_BODY)
            for p in corpus(r, "consent_new_information", "You will be told about new information.")
        ),
        para("Your rights and privacy", H2),
        *prose(r, "consent_rights", "Taking part is voluntary."),
        para(
            f"If you have questions about the study, call the study team at {w.study_phone}. "
            "If you have questions about your "
            f"rights as a research participant, contact {w.irb_name}.",
        ),
        Spacer(1, 8),
        kv([("Participant signature", "_______________________"), ("Date", "__________")]),
        kv([("Person obtaining consent", "_______________________"), ("Date", "__________")]),
    ]


def irb_letter(r: Renderer, f: IrbLetter) -> list:
    w = r.w
    header = [
        para(f.irb_name or "", H2),
        para(r.address(w.irb_address), SMALL),
        Spacer(1, 8),
        kv(
            [
                ("Date", r.d(f.letter_date)),
                ("Investigator", f.investigator_name or ""),
                ("Institution", f.site_name or ""),
                ("Protocol", f"{f.protocol_number}: {w.title}"),
                ("Sponsor", w.sponsor),
            ]
        ),
    ]
    if f.determination == IrbDetermination.MODIFICATIONS_REQUIRED:
        what = "amendment" if f.review == IrbReview.AMENDMENT else "submission"
        body = [
            para("NOTICE OF REVIEW: APPROVAL WITH REQUIRED MODIFICATIONS", H1),
            para(
                f"The IRB reviewed your {what} and will approve it once the required modifications are made and "
                "accepted. <b>This is a conditional approval, not a final approval.</b> The research may not "
                "begin and the changes may not be implemented until the IRB confirms in writing that the "
                "modifications are accepted."
            ),
        ]
        return header + body + r.signature(f.signature, "IRB Chair / Designee")
    if f.determination != IrbDetermination.APPROVED:
        what = "amendment" if f.review == IrbReview.AMENDMENT else "submission"
        body = [
            para("ACKNOWLEDGEMENT OF SUBMISSION", H1),
            para(
                f"This letter confirms receipt of your {what}. It has been assigned to the next convened board "
                "meeting. <b>This is not an approval.</b> Changes may not be implemented until written approval "
                "is issued."
            ),
        ]
        return header + body + r.signature(f.signature, "IRB Analyst")
    items = [["Protocol", f.approved_protocol_version or ""]] + [
        ["Informed Consent Form", v] for v in f.approved_consent_versions
    ]
    if w.ind_number:
        items += [["Investigator's Brochure", f"Edition {w.ib_edition[0]} acknowledged"]]
    if w.records and f.review == IrbReview.INITIAL:
        items += [["Participant instructions: taking and storing the study drug", "1.0"]]
        items += [["Symptom questionnaire", "1.0"]]
        items += [[f"Recruitment {w.records.ad_medium}", "1.0"]] if w.records.ad_submitted else []
    title, opening = {
        IrbReview.INITIAL: ("NOTICE OF INITIAL APPROVAL", "The IRB conducted initial review of this research"),
        IrbReview.AMENDMENT: ("NOTICE OF APPROVAL: MODIFICATION", "The IRB reviewed the requested modification"),
        IrbReview.CONTINUING_REVIEW: ("NOTICE OF CONTINUING REVIEW APPROVAL", "The IRB conducted continuing review"),
    }.get(f.review, ("NOTICE OF IRB APPROVAL", "The IRB reviewed this research"))
    dates = [("Approval Date", r.d(f.approval_date))]
    if f.expiration_date:
        dates.append(("Approval Expires / Continuing Review Due", r.d(f.expiration_date)))
    expiry_note = (
        "This approval does not change the expiration date of the study's current approval period."
        if not f.expiration_date
        else "Submit continuing review materials at least 45 days before the expiration date. If approval "
        "lapses, all research activities must stop."
    )
    body = [
        para(title, H1),
        para(f"{opening} and <b>approved</b> it on {r.d(f.approval_date)}. The following items were approved:"),
        grid(["Document", "Version"], items),
        kv(dates),
        para(expiry_note),
        para("Investigator responsibilities", H2),
        para(
            "Use only the currently approved consent form. Report unanticipated problems within 10 business days. "
            "Obtain IRB approval before implementing any change, except where necessary to eliminate an immediate "
            "hazard to participants. Retain this letter in the regulatory binder."
        ),
    ]
    return header + body + r.signature(f.signature, "IRB Chair / Designee")


POSITIONS = {
    "Principal Investigator": ["Attending Physician", "Assistant Professor of Medicine", "Clinical Fellow", "Resident"],
    "Sub Investigator": ["Attending Physician", "Hospitalist", "Clinical Fellow", "Resident"],
    "Coordinator": ["Clinical Research Coordinator", "Research Assistant", "Data Coordinator"],
    "Nurse": ["Research Nurse", "Charge Nurse", "Staff Nurse"],
    "Pharmacist": ["Investigational Drug Pharmacist", "Clinical Pharmacist", "Pharmacy Resident"],
    "Lab Technician": ["Medical Laboratory Scientist", "Phlebotomist", "Laboratory Assistant"],
}
TRIAL_ROLES = {
    "Coordinator": "Clinical Research Coordinator",
    "Nurse": "Research Nurse",
    "Pharmacist": "Investigational Drug Pharmacist",
    "Lab Technician": "Laboratory Scientist",
}
JOURNALS = ["J Clin Oncol", "Lancet", "N Engl J Med", "JAMA Netw Open", "BMJ Open", "Clin Trials", "Ann Intern Med"]


def citation(rng, faker: Faker, author: str, year: int) -> str:
    topic = rng.choice(["heart failure", "type 2 diabetes", "psoriasis", "migraine", "lymphoma", "colitis"])
    pages = rng.randint(100, 2000)
    return (
        f"{faker.last_name()} {faker.random_uppercase_letter()}, {author}, et al. "
        f"{faker.catch_phrase().capitalize()} in adults with {topic}. {rng.choice(JOURNALS)}. "
        f"{year - rng.randint(1, 15)};{rng.randint(10, 390)}:{pages}-{pages + rng.randint(5, 14)}."
    )


def cv(r: Renderer, f: CurriculumVitae) -> list:
    w, rng, faker = r.w, r.rng, fake(r)
    if w.long_documents:
        # Every copy of one person's CV tells the same career, so an older version differs only in recent years.
        rng = random.Random(f"{w.seed}:cv:{f.person_name}")
        faker = Faker("en_US")
        faker.seed_instance(rng.randrange(2**32))
    year = w.as_of.year
    position = f.current_position or "Staff"
    physician = "MD" in f.degrees
    tokens = (f.person_name or "").replace(".", "").replace(",", " ").split()
    # A name variant may add a middle name or a credential ("Kevin Nina Franklin, MD"), so the last token can differ.
    person = next((p for p in w.people if tokens and tokens[0] == p.first and p.last in tokens[1:]), None)
    signed = f.signature.signed_date.year if f.signature and f.signature.signed_date else year
    graduated = person.degree_year if person else signed - rng.randint(4, 12)
    start = person.site_start_year if person else signed
    if person and person.role == Role.PRINCIPAL_INVESTIGATOR:
        start = min(start, w.approval(IrbReview.INITIAL).letter_date.year)
    if w.long_documents:
        start = min(start, signed)
    earlier = POSITIONS.get(position, ["Staff"])[1:]
    history = [[f"{start}-present", w.site_name, position]]
    bounds = [start - round((start - graduated) * i / max(len(earlier), 1)) for i in range(len(earlier) + 1)]
    for title, end, begin in zip(earlier, bounds, bounds[1:], strict=False):
        history.append(
            [
                f"{begin}-{end}",
                f"{faker.last_name()} {rng.choice(['Medical Center', 'Hospital', 'Health'])}",
                title,
            ]
        )
    education = [
        [str(graduated - 4 * i), degree, f"University of {faker.state()}"]
        for i, degree in enumerate(reversed(f.degrees))
    ]
    trials = []
    for _ in range(rng.randint(8, 18) if physician and w.long_documents else rng.randint(3, 8)):
        trial_year = rng.randint(min(graduated + 1, signed), signed)
        role = TRIAL_ROLES.get(position, "Study Staff")
        if physician:
            senior = trial_year >= graduated + TRAINING_YEARS
            role = rng.choice(["Principal Investigator", "Sub-Investigator"]) if senior else "Sub-Investigator"
        trials.append(
            [
                str(trial_year),
                f"Phase {rng.choice(['1', '2', '2', '3', '3'])}",
                rng.choice(["Oncology", "Cardiology", "Endocrinology", "Neurology", "Dermatology", "Gastroenterology"]),
                role,
            ]
        )
    author = f"{f.person_name.split()[-1]} {f.person_name[0]}" if f.person_name else ""
    publications = [
        citation(rng, faker, author, year)
        for _ in range(
            rng.randint(10, 24)
            if physician and w.long_documents
            else (rng.randint(4, 12) if physician else rng.randint(0, 2))
        )
    ]
    names = (f.person_name or "staff").replace(".", "").split()
    email = f"{names[0]}.{names[-1]}@{faker.domain_name()}".lower()
    contact = f"{w.site_name}, {r.address(w.site_address)} · {email}"
    body = [
        para("CURRICULUM VITAE", H1),
        para(f.person_name or "", H2),
        para(contact, SMALL),
        kv([("Current Position", f"{position}, {w.site_name}"), ("Degrees", ", ".join(f.degrees))]),
        para("Education", H2),
        grid(["Year", "Degree", "Institution"], education),
        para("Professional Experience", H2),
        grid(["Years", "Institution", "Position"], history),
        para("Clinical Research Experience", H2),
        grid(["Year", "Phase", "Therapeutic Area", "Role"], sorted(trials, reverse=True)),
    ]
    if physician:
        body += [
            para("Board Certification", H2),
            para(rng.choice(["American Board of Internal Medicine", "American Board of Family Medicine"])),
        ]
    if publications:
        body += [para("Selected Publications", H2), *(para(f"{i}. {p}", BODY) for i, p in enumerate(publications, 1))]
    if physician and w.long_documents:
        venues = ["Annual Scientific Meeting", "Grand Rounds", "Regional Research Symposium", "Fellows' Seminar"]
        talks = [
            [str(rng.randint(min(graduated + 2, signed), signed)), rng.choice(venues), f"University of {faker.state()}"]
            for _ in range(rng.randint(3, 8))
        ]
        service = rng.sample(
            [
                "Institutional Scientific Review Committee, member",
                "Pharmacy and Therapeutics Committee, member",
                "Residency Program Clinical Competency Committee",
                "Departmental Quality Improvement Council",
                "Peer reviewer for several specialty journals",
                "Medical student clinical skills preceptor",
            ],
            k=rng.randint(2, 4),
        )
        body += [
            para("Invited Presentations", H2),
            grid(["Year", "Venue", "Host"], sorted(talks, reverse=True)),
            para("Teaching and Institutional Service", H2),
            *(para(f"- {item}") for item in service),
        ]
    body += [
        para("Professional Memberships", H2),
        para(
            rng.choice(
                [
                    "Association of Clinical Research Professionals",
                    "Society of Clinical Research Associates",
                    "American Medical Association",
                ]
            )
        ),
        Spacer(1, 10),
        para("I certify that this curriculum vitae is a current and accurate statement of my qualifications.", SMALL),
        *r.signature(f.signature),
    ]
    return body


def _monitoring_report(r: Renderer) -> list:
    w = r.w
    attendees = [[p.formal, p.role.value.replace("_", " ").title()] for p in w.people if p.attended_siv]
    return [
        para(w.sponsor, H2),
        para("SITE INITIATION VISIT REPORT", H1),
        kv([("Protocol", w.protocol_number), ("Site", w.site_name), ("Visit date", r.d(w.siv_date))]),
        para("Attendees", H2),
        grid(["Name", "Role"], attendees),
        para("Topics covered", H2),
        para(
            "Protocol overview and amendment history; eligibility; informed consent process; investigational product "
            "receipt, storage and accountability; safety reporting; EDC and query workflow; laboratory kits and "
            "sample shipping; regulatory binder review."
        ),
        para("Regulatory binder", H2),
        para(
            "The monitor reviewed the regulatory binder with the coordinator. The sponsor issues the activation "
            "notice after its own review of the binder."
        ),
    ]


LOG_TASKS = {"pharmacy": "M", "freezer": "K"}


def _temperature_log(r: Renderer, title: str, low: float, high: float, kind: EquipmentKind, task: str) -> list:
    """Daily readings, each initialled by someone delegated that day with the storage task."""
    asset = next(a for a in r.w.assets if a.kind == kind)
    rows, reading = [], None
    day = r.w.siv_date - timedelta(days=28)
    while day <= r.w.as_of:
        on_duty = r.w.on_duty(day, task)
        if day.weekday() < 5 and on_duty:
            previous = reading
            while reading == previous:
                reading = round(r.rng.uniform(low, high), 1)
            rows.append(
                [
                    r.d(day),
                    f"{reading} °C",
                    f"{round(reading - 0.6, 1)} °C",
                    f"{round(reading + 0.9, 1)} °C",
                    "OK",
                    r.rng.choice(on_duty).initials,
                ]
            )
        day += timedelta(days=1)
    return [
        para(title, H1),
        kv([("Asset ID", asset.asset_id), ("Equipment", asset.description), ("Serial number", asset.serial)]),
        grid(["Date", "Current", "Min", "Max", "Status", "Initials"], rows),
        para("Weekend and holiday temperatures are captured by the continuous monitoring system.", SMALL),
    ]


def _empty_log(r: Renderer, title: str, columns: list[str], note: str) -> list:
    rows = [[note] + [""] * (len(columns) - 1)] + [[""] * len(columns) for _ in range(17)]
    return [para(title, H1), grid(columns, rows)]


def _letter(r: Renderer, day, sender: str, title: str, closing: str, *paragraphs: str) -> list:
    w = r.w
    return [
        para(w.sponsor, H2),
        para(title, H1),
        para(f"{r.d(day)}", SMALL),
        para(f"{w.pi_on(day).formal}<br/>{w.site_name}<br/>{r.address(w.site_address)}"),
        para(f"Re: Protocol {w.protocol_number}, {w.product}"),
        *(para(p) for p in paragraphs),
        para(f"{closing}<br/><br/>{sender}<br/>{w.sponsor}"),
    ]


def _welcome_letter(r: Renderer) -> list:
    w, manager = r.w, r.w.sponsor_contacts["clinical_operations_manager"]
    return _letter(
        r,
        w.correspondence["welcome_letter"],
        f"{manager}, Clinical Operations Manager",
        "WELCOME TO THE STUDY",
        "Sincerely,",
        f"Thank you for agreeing to take part in the {w.product} program. Your site is one of about 40 selected "
        f"to enroll {w.population} with {w.indication} under protocol {w.protocol_number}.",
        f"{w.sponsor} will schedule a site initiation visit with your team. Before enrollment can begin, the "
        "sponsor reviews the regulatory binder and issues a written site activation notice. Study drug and "
        + (
            "laboratory kits are shipped after the site initiation visit and held in quarantine until that notice.",
            "laboratory kits are shipped only after that notice.",
        )[not w.records],
        f"Your clinical research associate, {w.sponsor_contacts['clinical_research_associate']}, is your day-to-day "
        "contact for regulatory documents, training and monitoring visits.",
    )


def _siv_confirmation(r: Renderer) -> list:
    w = r.w
    return _letter(
        r,
        w.correspondence["siv_confirmation"],
        f"{w.sponsor_contacts['clinical_research_associate']}, Clinical Research Associate",
        "SITE INITIATION VISIT CONFIRMATION",
        "Regards,",
        f"This letter confirms the site initiation visit for protocol {w.protocol_number} on {r.d(w.siv_date)} at "
        f"{w.site_name}.",
        "Please make sure the principal investigator, the study coordinator, the investigational drug pharmacist "
        "and the research nurses can attend, and that the regulatory binder is available for review.",
    )


def _confidentiality_agreement(r: Renderer) -> list:
    w, manager = r.w, r.w.sponsor_contacts["clinical_operations_manager"]
    return [
        para("CONFIDENTIALITY AGREEMENT", H1),
        para(
            f"This agreement is between {w.sponsor} and {w.site_name} and covers the confidential information "
            f"disclosed about {w.product} and protocol {w.protocol_number}, including the protocol, the "
            "Investigator's Brochure and study data. The site and its staff will use the information only to "
            "evaluate and conduct the study and will not disclose it to third parties."
        ),
        kv(
            [
                ("Signed for the site", f"/s/ {w.pi_on(w.correspondence['cda_signed']).name}"),
                ("Date", r.d(w.correspondence["cda_signed"])),
                ("Signed for the sponsor", f"/s/ {manager}"),
                ("Date", r.d(w.correspondence["cda_signed"])),
            ]
        ),
    ]


def _site_contacts(r: Renderer) -> list:
    w = r.w
    domain = "".join(c for c in w.site_name.lower() if c.isalpha())[:14] + ".org"
    rows = [
        [p.formal, p.role.value.replace("_", " ").title(), f"{p.first}.{p.last}@{domain}".lower(), w.study_phone]
        for p in w.people
        if p.delegation_end is None
    ]
    return [
        para("STUDY TEAM CONTACT LIST", H1),
        kv([("Protocol", w.protocol_number), ("Site", w.site_name)]),
        grid(["Name", "Role", "Email", "Study line"], rows),
    ]


def _irb_roster(r: Renderer) -> list:
    w, faker = r.w, fake(r)
    roles = ["Chair", "Vice Chair", "Physician member", "Physician member", "Scientist member", "Nonscientist member"]
    roles += ["Community member", "Pharmacist member", "Alternate member"]
    rows = [
        [f"{faker.first_name()} {faker.last_name()}", role, "Alternate" if "Alternate" in role else "Voting"]
        for role in roles
    ]
    return [
        para(w.irb_name, H2),
        para("IRB REGISTRATION AND MEMBERSHIP ROSTER", H1),
        para(
            f"{w.irb_name} is registered with OHRP (IORG{r.rng.randint(1000, 9999):07d}) and holds a federalwide "
            "assurance for the protection of human subjects."
        ),
        grid(["Member", "Role", "Status"], rows),
        para("The roster is reviewed at the start of each calendar year and when membership changes.", SMALL),
    ]


def other(r: Renderer, f: Other) -> list:
    w = r.w
    kind = f.description or ""
    if (page := held_out_page(r, kind)) is not None:
        return page
    builders = {
        "SIV Report": lambda: _monitoring_report(r),
        "Sponsor Welcome Letter": lambda: _welcome_letter(r),
        "SIV Confirmation Letter": lambda: _siv_confirmation(r),
        "Confidentiality Agreement": lambda: _confidentiality_agreement(r),
        "Site Contact List": lambda: _site_contacts(r),
        "IRB Registration and Roster": lambda: _irb_roster(r),
        "Temperature Log": lambda: _temperature_log(
            r, "TEMPERATURE LOG: PHARMACY REFRIGERATOR (2-8 °C)", 3.1, 6.4, EquipmentKind.REFRIGERATOR, "M"
        ),
        "Freezer Temperature Log": lambda: _temperature_log(
            r, "TEMPERATURE LOG: ULTRA-LOW FREEZER (-70 °C OR COLDER)", -81.5, -76.0, EquipmentKind.FREEZER, "K"
        ),
        "Screening and Enrollment Log": lambda: _empty_log(
            r,
            "SCREENING AND ENROLLMENT LOG",
            ["Screen #", "Initials", "Date", "Eligible", "Rand #", "Reason"],
            f"No participants screened as of {r.d(w.as_of)}: site not yet activated",
        ),
        "Protocol Deviation Log": lambda: _empty_log(
            r,
            "PROTOCOL DEVIATION LOG",
            ["#", "Date", "Participant", "Description", "Reported to IRB"],
            f"No deviations recorded as of {r.d(w.as_of)}: no participants enrolled",
        ),
    }
    if kind in builders:
        return builders[kind]()
    text = {
        "SIV Agenda": f"Site initiation visit for protocol {w.protocol_number} held on {r.d(w.siv_date)}. "
        "Agenda: protocol overview, IP handling, safety reporting, EDC training, laboratory kits and shipping, "
        "regulatory binder review.",
        "Monitoring Visit Schedule": "Interim monitoring visits are planned every 6-8 weeks after first enrollment.",
        "Note to File - Electronic Records": "The site maintains this regulatory binder electronically. Certified "
        "copies replace paper originals per the site's certified-copy SOP. Originals of wet-ink signatures are "
        "retained in the site's central records room.",
        "IP Shipment Notice": f"Dated {r.d(w.correspondence['ip_notice'])}. The initial investigational product "
        f"shipment for protocol {w.protocol_number} will be released after the sponsor issues the site activation "
        "notice. Confirm receipt in IWRS within 24 hours.",
    }.get(kind, kind)
    return [para(kind, H1), para(text)]

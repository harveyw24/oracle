"""One definition per requirement: what a US drug site must hold, and everything said about it.

Each requirement names who it applies to, its window, the evidence that proves it, its primary sources, where its
chip sits on the site board, and the checks that enforce it with their tier, title and next step. CHECKS, the
requirement catalog, citations, chip placement and recommendation text are all read from here. The logic of a check
lives in code keyed by check id: a rule in `graph/requirements.py` and a procedural check in `checks/`.
"""

from dataclasses import asdict, dataclass
from enum import IntEnum
from typing import Literal, NamedTuple

from oracle.documents import INVESTIGATOR_TASKS, TASKS, Role
from oracle.graph.citations import (
    ACRP,
    ADVARRA,
    CLIA,
    CTMB_DARF,
    CV_POLICY,
    DELEGATE_QUALIFIED,
    DELEGATION,
    E6_AGREEMENTS,
    E6_DELEGATED_QUALIFIED,
    E6_DELEGATION_RECORD,
    E6_IP_MANAGEMENT,
    E6_IRB,
    E6_PROMPT_REPORT,
    E6_QUALIFIED,
    E6_SYSTEM_TRAINING,
    E6_UNBLINDING,
    EMA_FINDINGS,
    EQUIPMENT,
    FINANCIAL,
    FORM_1572,
    IP_ACCOUNTABILITY,
    IP_DISPOSITION,
    IRB_APPROVAL,
    IRB_COMPOSITION,
    IRB_NONCOMPLIANCE,
    LAB_CERT,
    LABEL_STATEMENT,
    LICENSE,
    NCI_AUDIT,
    NCI_TASK_LOG,
    NIH_GCP,
    PROMPT_IRB_REPORT,
    QUALIFICATIONS,
    RANGES,
    RECRUITING,
    SECTION_4,
    SITE_ACTIVATION_POLICY,
    SPONSOR_TRAINING_RECEIVED,
    SUB_I,
    SUPERVISED_DRUG_USE,
    SYSTEM_ACCESS_PRACTICE,
    TRAINING,
    TRANSCELERATE,
    Citation,
    appendix_c,
    cfr,
    e6,
    faq_1572,
)


class Tier(IntEnum):
    P0 = 0
    P1 = 1
    P2 = 2
    P3 = 3


WARNING_DAYS = 90
CV_MONTHS = 24
GCP_MONTHS = 36

REGULATORY_COORDINATOR = "regulatory_coordinator"
PI, SUB = Role.PRINCIPAL_INVESTIGATOR.value, Role.SUB_INVESTIGATOR.value
INVESTIGATORS = (PI, SUB)
NON_INVESTIGATORS = (
    Role.COORDINATOR.value,
    Role.NURSE.value,
    Role.PHARMACIST.value,
    Role.LAB_TECHNICIAN.value,
    REGULATORY_COORDINATOR,
)
DELEGATED = (*INVESTIGATORS, *NON_INVESTIGATORS)
IND_STUDIES = "IND studies"

type Scope = Literal["record", "entity", "person", "relation"]


@dataclass(frozen=True)
class Check:
    id: str
    tier: Tier
    title: str
    action: str
    sources: tuple[Citation, ...] = ()

    @property
    def gate(self) -> str:
        return "monitor" if self.tier == Tier.P3 else "activation"


@dataclass(frozen=True)
class Chip:
    """Where the requirement's chip sits on the site board: the record, entity or relation it constrains."""

    scope: Scope
    label: str
    home: str | tuple[str, ...] | None = None


class Window(NamedTuple):
    text: str
    spec: dict | None = None


MUST_EXIST = Window("Must exist")


@dataclass(frozen=True)
class Requirement:
    id: str
    group: str
    applies_to: tuple[str, ...] | str
    statement: str
    evidence: tuple[str, ...]
    sources: tuple[Citation, ...]
    chip: Chip
    checks: tuple[Check, ...] = ()
    window: Window = MUST_EXIST
    condition: str | None = None
    fm: tuple[int, ...] = ()
    cites: str | None = None

    @property
    def check_ids(self) -> tuple[str, ...]:
        return tuple(check.id for check in self.checks)

    @property
    def tier(self) -> Tier:
        return min(check.tier for check in self.checks)

    @property
    def gate(self) -> str:
        return min((check.gate for check in self.checks), default="activation")

    @property
    def ind_only(self) -> bool:
        return self.condition == IND_STUDIES


def valid_through(what: str) -> Window:
    return Window(
        f"{what} valid through activation; warn if it expires within {WARNING_DAYS} days after",
        {"kind": "valid_through", "anchor": "activation", "warn_days": WARNING_DAYS},
    )


def recency(what: str, months: int) -> Window:
    return Window(f"{what} within {months} months of activation", {"kind": "recency", "months": months})


def order(text: str, earlier: str, later: str) -> Window:
    return Window(text, {"kind": "order", "earlier": earlier, "later": later})


def matching(text: str, field: str) -> Window:
    return Window(text, {"kind": "match", "field": field})


def present(text: str) -> Window:
    return Window(text, {"kind": "present"})


ON_DELEGATION_LOG = "Staff on the delegation log"
LICENSE_DOCS = ("Medical license",)
DELEGATION_LOG_SOURCES = (DELEGATION, e6("Annex 1, section 2.3.3: documentation of delegation"))
IRB_LETTER = appendix_c("Dated, documented approval/favourable opinion of IRB/IEC")
SIGNED_PROTOCOL = appendix_c("Signed protocol and subsequent amendments during the trial")
FULL_LEGAL_NAME = faq_1572("Section 1 uses the investigator's full legal name")
SECTION_6 = faq_1572("Section 6, sub-investigators")
INVESTIGATOR_ONLY = sorted(INVESTIGATOR_TASKS)

REQUIREMENTS: tuple[Requirement, ...] = (
    Requirement(
        "cv.missing",
        "Credentials",
        INVESTIGATORS,
        "A CV is on file",
        ("CV",),
        (cfr(21, "312.53(c)(2)", "curriculum vitae showing the investigator's qualifications"), QUALIFICATIONS),
        Chip("record", "on file", "cv"),
        (Check("cv.missing", Tier.P1, "Investigator CV missing", "Obtain and file the investigator's CV."),),
        fm=(8,),
    ),
    Requirement(
        "cv.unsigned",
        "Credentials",
        INVESTIGATORS,
        "The CV is signed and dated",
        ("CV",),
        (CV_POLICY, ACRP),
        Chip("record", "signed and dated", "cv"),
        (
            Check(
                "cv.unsigned",
                Tier.P1,
                "CV not signed and dated",
                "Request a signed and dated copy of the investigator's CV.",
            ),
        ),
        present("Signed and dated"),
        fm=(22,),
    ),
    Requirement(
        "cv.stale",
        "Credentials",
        INVESTIGATORS,
        "The CV is current",
        ("CV",),
        (CV_POLICY, ACRP),
        Chip("record", "signed within 24 mo", "cv"),
        (
            Check(
                "cv.stale",
                Tier.P1,
                "CV older than the sponsor's currency window",
                "Request a current investigator CV under the sponsor's currency policy.",
            ),
        ),
        recency("CV signed", CV_MONTHS),
        fm=(22,),
    ),
    Requirement(
        "license.missing",
        "Credentials",
        INVESTIGATORS,
        "A medical license is on file",
        LICENSE_DOCS,
        LICENSE,
        Chip("record", "on file", "license"),
        (
            Check(
                "license.missing",
                Tier.P1,
                "Investigator medical license missing",
                "Obtain and file the investigator's current medical license for the site's state.",
            ),
        ),
        fm=(13,),
    ),
    Requirement(
        "license.state_mismatch",
        "Credentials",
        INVESTIGATORS,
        "The license is for the site's state",
        LICENSE_DOCS,
        LICENSE,
        Chip("relation", "issued in the site's state", "license>site"),
        (
            Check(
                "license.state_mismatch",
                Tier.P1,
                "Medical license is not for the site's state",
                "Verify the investigator's licensure in the site's state and file the correct record.",
            ),
        ),
        matching("License state equals site state", "state"),
        fm=(13,),
    ),
    Requirement(
        "license.expired",
        "Credentials",
        INVESTIGATORS,
        "The license does not lapse around activation",
        LICENSE_DOCS,
        LICENSE,
        Chip("record", "valid thru activation +90d", "license"),
        (
            Check(
                "license.expired",
                Tier.P1,
                "Medical license expired or expires before activation",
                "Obtain renewed license documentation that covers planned activation.",
            ),
            Check(
                "license.expiring_soon",
                Tier.P3,
                "Medical license expires soon after activation",
                "Schedule license renewal and request updated documentation when issued.",
            ),
        ),
        valid_through("License"),
        fm=(13,),
    ),
    Requirement(
        "financial_disclosure.missing",
        "Credentials",
        INVESTIGATORS,
        "A financial disclosure is on file for each investigator on the 1572",
        ("Financial disclosure",),
        (cfr(21, "54.4"), cfr(21, "312.53(c)(4)"), FINANCIAL),
        Chip("record", "on file for each 1572 investigator", "fd"),
        (
            Check(
                "financial_disclosure.missing",
                Tier.P1,
                "Investigator financial disclosure missing",
                "Obtain and file the investigator's financial disclosure form.",
            ),
        ),
        condition=IND_STUDIES,
        fm=(9,),
    ),
    Requirement(
        "training.gcp_missing",
        "Training",
        DELEGATED,
        "A GCP certificate is on file",
        ("GCP certificate",),
        (NIH_GCP, TRANSCELERATE),
        Chip("record", "on file", "gcp"),
        (
            Check(
                "training.gcp_missing",
                Tier.P1,
                "GCP training certificate missing for delegated staff",
                "Obtain the staff member's GCP certificate or arrange training and file the certificate.",
            ),
        ),
        condition=ON_DELEGATION_LOG,
        fm=(14,),
    ),
    Requirement(
        "training.gcp_expired",
        "Training",
        DELEGATED,
        "GCP training has not lapsed",
        ("GCP certificate",),
        (NIH_GCP, TRANSCELERATE),
        Chip("record", "within 36 mo, +90d warn", "gcp"),
        (
            Check(
                "training.gcp_expired",
                Tier.P2,
                "GCP training expired or expires before activation",
                "Arrange GCP refresher training and file a certificate valid at activation.",
            ),
            Check(
                "training.gcp_expiring_soon",
                Tier.P3,
                "GCP training expires soon after activation",
                "Schedule GCP refresher training before the certificate expires.",
            ),
        ),
        Window(
            f"GCP completed within {GCP_MONTHS} months of activation unless the certificate prints an expiry",
            {"kind": "recency", "months": GCP_MONTHS, "unless": "printed_expiry", "warn_days": WARNING_DAYS},
        ),
        condition=ON_DELEGATION_LOG,
        fm=(14,),
    ),
    Requirement(
        "training.protocol_missing",
        "Training",
        DELEGATED,
        "Protocol training is recorded",
        ("Training log",),
        (TRAINING, E6_QUALIFIED),
        Chip("record", "recorded", "training"),
        (
            Check(
                "training.protocol_missing",
                Tier.P1,
                "No protocol training record for delegated staff",
                "Verify training on the current protocol and file the record or arrange training.",
            ),
        ),
        condition=ON_DELEGATION_LOG,
        fm=(11, 19),
    ),
    Requirement(
        "training.protocol_version_outdated",
        "Training",
        DELEGATED,
        "Protocol training is on the current version",
        ("Training log", "Protocol"),
        (TRAINING, ADVARRA),
        Chip("relation", "covers the version in force", "training>pv"),
        (
            Check(
                "training.protocol_version_outdated",
                Tier.P2,
                "Protocol training is on a superseded version",
                "Arrange current-protocol training and file the training record.",
            ),
        ),
        matching("Trained on the protocol version in force", "version"),
        fm=(19,),
    ),
    Requirement(
        "training.after_delegation_start",
        "Training",
        DELEGATED,
        "Training precedes delegated duties",
        ("Training log", "Delegation log"),
        (E6_QUALIFIED, NCI_AUDIT),
        Chip("relation", "dated on or before the delegation start", "training>delegation"),
        (
            Check(
                "training.after_delegation_start",
                Tier.P2,
                "Protocol training dated after delegated duties began",
                "Verify the dates and ask the PI to review duties performed before training.",
            ),
        ),
        order("Training dated on or before delegation start", "training.date", "delegation.start"),
        fm=(2, 11, 19),
    ),
    Requirement(
        "delegation.pi_authorization_missing",
        "Delegation",
        DELEGATED,
        "The PI authorized the delegation entry",
        ("Delegation log",),
        (DELEGATION, NCI_AUDIT),
        Chip("record", "PI authorized", "delegation"),
        (
            Check(
                "delegation.pi_authorization_missing",
                Tier.P1,
                "Delegation log entry lacks PI authorization",
                "Ask the PI to verify the delegation and document the authorization date.",
            ),
            Check(
                "delegation.pi_authorization_pending",
                Tier.P3,
                "Delegation entry awaits PI authorization, recently started",
                "Ask the PI to initial and date the entry soon.",
                DELEGATION_LOG_SOURCES,
            ),
        ),
        fm=(12,),
    ),
    Requirement(
        "delegation.authorized_after_start",
        "Delegation",
        DELEGATED,
        "The PI authorized before duties started",
        ("Delegation log",),
        (NCI_AUDIT, E6_QUALIFIED),
        Chip("record", "PI authorized before start", "delegation"),
        (
            Check(
                "delegation.authorized_after_start",
                Tier.P1,
                "Delegated duties start before the PI authorized them",
                "Ask the PI to review duties performed before authorization and document it.",
            ),
        ),
        order("PI authorization dated on or before delegation start", "delegation.authorized_on", "delegation.start"),
        fm=(12,),
    ),
    Requirement(
        "delegation.task_outside_role",
        "Delegation",
        NON_INVESTIGATORS,
        f"Investigator-only tasks ({', '.join(INVESTIGATOR_ONLY)}) are held only by investigators",
        ("Delegation log",),
        (SUB_I, E6_QUALIFIED),
        Chip("record", "gives D/E tasks only to investigators", "delegation"),
        (
            Check(
                "delegation.task_outside_role",
                Tier.P1,
                "Investigator-only task delegated to staff who are not investigators",
                "Remove the investigator-only task or delegate it to a qualified investigator.",
            ),
        ),
        Window("Task list excludes " + ", ".join(f"{t} {TASKS[t]}" for t in INVESTIGATOR_ONLY), {"kind": "task_scope"}),
        fm=(10,),
    ),
    Requirement(
        "delegation.task_not_permitted_by_sponsor",
        "Delegation",
        DELEGATED,
        "Each delegated task is held only by a role the sponsor's task matrix filed in the binder allows",
        ("Delegation log", "Sponsor delegation task matrix"),
        (NCI_TASK_LOG, DELEGATION, E6_QUALIFIED),
        Chip("record", "follows the sponsor task matrix", "delegation"),
        (
            Check(
                "delegation.task_not_permitted_by_sponsor",
                Tier.P1,
                "Task delegated to a role the sponsor task matrix does not allow",
                "Remove the task from this person or delegate it to a role the sponsor matrix allows.",
            ),
        ),
        Window("Each task code held by a role the sponsor matrix lists for it", {"kind": "task_scope"}),
        fm=(10,),
    ),
    Requirement(
        "form1572.subinvestigator_not_listed",
        "Signatures",
        (SUB,),
        "A sub-investigator is listed on the 1572",
        ("Form FDA 1572", "Delegation log"),
        (SECTION_6, FORM_1572),
        Chip("relation", "lists each sub-I (§6)", "f1572>card"),
        (
            Check(
                "form1572.subinvestigator_not_listed",
                Tier.P1,
                "Sub-investigator on delegation log not listed on Form 1572",
                "Reconcile the delegated sub-investigator with Section 6 of Form FDA 1572.",
            ),
        ),
        condition=IND_STUDIES,
        fm=(10,),
    ),
    Requirement(
        "identity.staff_name_mismatch",
        "Signatures",
        DELEGATED,
        "The name matches across CV, license, training and log",
        ("CV", "Medical license", "Training log", "Delegation log"),
        (FULL_LEGAL_NAME, ACRP),
        Chip("person", "same name on CV, license, training and log"),
        (
            Check(
                "identity.staff_name_mismatch",
                Tier.P2,
                "A staff record names someone who nearly matches a delegated person",
                "Confirm the staff member's legal name and correct the record that disagrees.",
            ),
        ),
        matching("Same person on every document. Initials, credentials, case and order are not a mismatch", "name"),
        fm=(21,),
        cites="R15, R17 (FAQ Q19)",
    ),
    Requirement(
        "protocol.missing",
        "IRB and protocol",
        "Protocol",
        "The protocol is in the binder",
        ("Protocol",),
        (SIGNED_PROTOCOL,),
        Chip("entity", "on file", "pv"),
        (Check("protocol.missing", Tier.P1, "Protocol not in binder", "Obtain and file the current protocol."),),
    ),
    Requirement(
        "protocol.signature_missing",
        "IRB and protocol",
        "Protocol",
        "The PI signed the current protocol version",
        ("Protocol", "Protocol signature page"),
        (e6("Annex 1, section 2.5.1: the investigator signs the protocol"), SIGNED_PROTOCOL),
        Chip("relation", "signed for the version in force", "sigpage>pv"),
        (
            Check(
                "protocol.signature_missing",
                Tier.P1,
                "No PI-signed signature page for the current protocol version",
                "Obtain and file the PI-signed signature page for the current protocol version.",
            ),
        ),
        matching("Signed page for the version in force", "version"),
        fm=(20,),
    ),
    Requirement(
        "pi.identity_mismatch",
        "IRB and protocol",
        "Protocol",
        "Records agree on who the PI is",
        ("Protocol", "Form FDA 1572", "Delegation log"),
        (FULL_LEGAL_NAME, ACRP),
        Chip("person", "same name on protocol, 1572 and IRB records", "principal_investigator"),
        (
            Check(
                "pi.identity_mismatch",
                Tier.P1,
                "Records disagree on who the principal investigator is",
                "Confirm the current PI with the sponsor and reconcile the conflicting records.",
            ),
        ),
        fm=(7, 21),
    ),
    Requirement(
        "irb.approval_missing",
        "IRB and protocol",
        "IRB",
        "An IRB approval letter exists",
        ("IRB letter",),
        (IRB_APPROVAL, cfr(21, "56.103(a)"), E6_IRB, IRB_LETTER),
        Chip("entity", "on file", "irba"),
        (
            Check(
                "irb.approval_missing",
                Tier.P0,
                "No IRB approval letter for the protocol",
                "Obtain and file the IRB approval letter for the protocol.",
            ),
        ),
        fm=(1,),
    ),
    Requirement(
        "irb.protocol_version_not_approved",
        "IRB and protocol",
        "IRB",
        "The IRB approved the current protocol version",
        ("IRB letter", "Protocol"),
        (IRB_APPROVAL, E6_IRB),
        Chip("relation", "approves the version in force", "irba>pv"),
        (
            Check(
                "irb.protocol_version_not_approved",
                Tier.P0,
                "IRB approval does not cover the current protocol version",
                "Confirm the protocol version in use and file its IRB approval.",
            ),
        ),
        matching("Approval names the protocol version in force", "version"),
        fm=(2,),
    ),
    Requirement(
        "irb.approval_expired",
        "IRB and protocol",
        "IRB",
        "The approval covers activation",
        ("IRB letter",),
        (cfr(21, "56.109(f)", "continuing review at least once per year"), IRB_APPROVAL),
        Chip("entity", "approval covers activation +90d", "irba"),
        (
            Check(
                "irb.approval_expired",
                Tier.P0,
                "IRB approval lapses before planned activation",
                "Confirm current IRB coverage and file documentation covering planned activation.",
            ),
            Check(
                "irb.approval_expiring_soon",
                Tier.P3,
                "IRB approval expires soon after activation",
                "Check the continuing-review deadline with the IRB and plan any required renewal.",
            ),
        ),
        Window(
            "IRB approval period from initial or continuing review covers activation"
            f"; warn within {WARNING_DAYS} days after",
            {
                "kind": "valid_through",
                "anchor": "activation",
                "warn_days": WARNING_DAYS,
                "source": "initial_or_continuing_review",
            },
        ),
        fm=(4,),
    ),
    Requirement(
        "irb.site_mismatch",
        "IRB and protocol",
        "IRB",
        "The IRB approval is for this site",
        ("IRB letter", "Form FDA 1572"),
        (E6_IRB, IRB_APPROVAL),
        Chip("relation", "names this site", "irba>site"),
        (
            Check(
                "irb.site_mismatch",
                Tier.P0,
                "IRB approval is for a different site",
                "Obtain the IRB approval issued for this site, or confirm the IRB covers it, and file it.",
            ),
        ),
        matching(
            "Approval letter names the site on the 1572 or delegation log. A conditional letter is not an approval",
            "site",
        ),
        fm=(1,),
        cites="R20, R21, R13 (FM 1). Conditional approval is a determination of its own, so it never counts as "
        "an approval and approval_missing and the version checks hold it.",
    ),
    Requirement(
        "training.before_irb_approval",
        "IRB and protocol",
        "IRB",
        "Training on an amendment follows its IRB approval",
        ("IRB letter", "Training log"),
        (IRB_APPROVAL, ADVARRA),
        Chip("relation", "dated on or after the version's IRB approval", "training>pv"),
        (
            Check(
                "training.before_irb_approval",
                Tier.P2,
                "Training on an amendment dated before the IRB approved it",
                "Confirm when the amendment took effect and have the PI review any earlier use.",
            ),
        ),
        order("Training dated on or after the amendment's IRB approval", "irb.approval_date", "training.date"),
        fm=(2,),
        cites="R1, R13, R16 (FM 2, 19). Applies to versions first approved by an amendment letter. "
        "Continuing review of the approval period is held by irb.approval_expiring_soon, whose date is the "
        "continuing review due date.",
    ),
    Requirement(
        "document.version_missing",
        "IRB and protocol",
        "Protocol",
        "Versioned documents carry a version and a date",
        ("Protocol", "Consent form", "Investigator's Brochure"),
        (EMA_FINDINGS,),
        Chip("entity", "has a version and date", ("pv", "consent", "ib")),
        (
            Check(
                "document.version_missing",
                Tier.P3,
                "Versioned document lacks a version or a version date",
                "Obtain the document with its version and date, or ask the sponsor to reissue it.",
            ),
        ),
        present("Version and version date printed on each edition"),
        fm=(23,),
        cites="R10, R12 (FM 23)",
    ),
    Requirement(
        "irb.consent_version_not_approved",
        "Consent",
        "Consent",
        "The consent form in use is an IRB-approved version",
        ("Consent form", "IRB letter"),
        (
            cfr(21, "50.27(a)", "consent documented on the IRB-approved written form"),
            appendix_c("Sample of information given to trial participants"),
        ),
        Chip("relation", "approves the consent in use", "irba>consent"),
        (
            Check(
                "irb.consent_version_not_approved",
                Tier.P0,
                "Consent form in use is not an IRB-approved version",
                "Confirm the consent version in use and file its IRB approval.",
            ),
        ),
        matching("Version matches an approved consent version", "version"),
        fm=(3,),
    ),
    Requirement(
        "form1572.missing",
        "FDA forms",
        "1572",
        "A Form FDA 1572 is on file",
        ("Form FDA 1572",),
        (FORM_1572, faq_1572("who must sign a 1572")),
        Chip("entity", "on file", "f1572"),
        (
            Check(
                "form1572.missing",
                Tier.P0,
                "Form FDA 1572 missing for an IND study",
                "Obtain and file the investigator's signed and dated Form FDA 1572.",
            ),
        ),
        condition=IND_STUDIES,
        fm=(5,),
    ),
    Requirement(
        "form1572.unsigned",
        "FDA forms",
        "1572",
        "The 1572 is signed and dated",
        ("Form FDA 1572",),
        (faq_1572('Section 10: "must be signed and dated by the investigator"'), FORM_1572),
        Chip("entity", "signed and dated", "f1572"),
        (
            Check(
                "form1572.unsigned",
                Tier.P0,
                "Form FDA 1572 not signed or not dated",
                "Ask the investigator to sign and date Form FDA 1572 and file the completed copy.",
            ),
        ),
        present("Signed and dated by the investigator"),
        condition=IND_STUDIES,
        fm=(6,),
    ),
    Requirement(
        "form1572.irb_mismatch",
        "FDA forms",
        "1572",
        "The 1572 names the approving IRB",
        ("Form FDA 1572", "IRB letter"),
        (faq_1572("Section 5, the IRB responsible for review"), FORM_1572),
        Chip("relation", "names the approving IRB (§5)", "f1572>irb"),
        (
            Check(
                "form1572.irb_mismatch",
                Tier.P2,
                "IRB on Form 1572 differs from the approving IRB",
                "Reconcile the IRB listed on Form FDA 1572 with the issuing IRB on the approval letter.",
            ),
        ),
        condition=IND_STUDIES,
        fm=(1,),
    ),
    Requirement(
        "form1572.lab_not_listed",
        "FDA forms",
        "1572",
        "Labs named in the protocol are listed on the 1572",
        ("Form FDA 1572", "Protocol"),
        (SECTION_4, FORM_1572),
        Chip("relation", "lists each protocol lab (§4)", "f1572>lab"),
        (
            Check(
                "form1572.lab_not_listed",
                Tier.P1,
                "Laboratory named in the protocol is not listed on Form 1572",
                "Confirm the laboratories used for the study and update Form FDA 1572 section 4.",
            ),
        ),
        condition=IND_STUDIES,
        fm=(15,),
    ),
    Requirement(
        "form1572.signer_mismatch",
        "FDA forms",
        "1572",
        "The signer is the Section 1 investigator",
        ("Form FDA 1572",),
        (faq_1572("Section 1 names the investigator who signs Section 10"), ACRP),
        Chip("relation", "signed by the PI", "card>f1572"),
        (
            Check(
                "form1572.signer_mismatch",
                Tier.P0,
                "Form FDA 1572 signed by someone other than the section 1 investigator",
                "Have the section 1 investigator sign and date Form FDA 1572 and file the new copy.",
            ),
        ),
        matching("Signer equals the Section 1 investigator, ignoring titles and degrees", "signer"),
        condition=IND_STUDIES,
        fm=(6,),
        cites="R17 (FAQ Q18-19), R15",
    ),
    Requirement(
        "form1572.protocol_mismatch",
        "FDA forms",
        "1572",
        "The 1572 covers this protocol",
        ("Form FDA 1572", "Protocol"),
        (faq_1572("a new 1572 for each protocol"), FORM_1572),
        Chip("relation", "names this protocol (§7)", "f1572>pv"),
        (
            Check(
                "form1572.protocol_mismatch",
                Tier.P0,
                "Form FDA 1572 is for a different protocol",
                "Obtain a Form FDA 1572 that names this protocol and file it.",
            ),
        ),
        matching(
            "Protocol number on the 1572 equals the protocol's. The current PI is held by pi.identity_mismatch",
            "protocol_number",
        ),
        condition=IND_STUDIES,
        fm=(5, 7),
        cites="R17 (FAQ Q7), R19, R3",
    ),
    Requirement(
        "ib.missing",
        "FDA forms",
        "IB",
        "The Investigator's Brochure is on file",
        ("Investigator's Brochure",),
        (
            cfr(21, "312.55", "sponsor gives each investigator the Investigator's Brochure"),
            appendix_c("Investigator's Brochure or basic product information brochure"),
        ),
        Chip("entity", "on file", "ib"),
        (
            Check(
                "ib.missing",
                Tier.P2,
                "Investigator's Brochure missing",
                "Request and file the current Investigator's Brochure from the sponsor.",
            ),
        ),
        condition=IND_STUDIES,
        fm=(24,),
    ),
    Requirement(
        "delegation.log_missing",
        "Delegation log",
        "Study",
        "A delegation of authority log exists",
        ("Delegation log",),
        DELEGATION_LOG_SOURCES,
        Chip("entity", "delegation log on file", "task"),
        (
            Check(
                "delegation.log_missing",
                Tier.P1,
                "Delegation of authority log missing",
                "Obtain and file the site's delegation of authority log.",
            ),
        ),
        fm=(12,),
    ),
    Requirement(
        "lab.certificate_missing",
        "Labs",
        "Lab",
        "Each lab holds a CLIA or CAP certificate",
        ("Lab certificate",),
        (LAB_CERT, CLIA),
        Chip("entity", "has a CLIA/CAP certificate", "lab"),
        (
            Check(
                "lab.certificate_missing",
                Tier.P1,
                "Laboratory certification missing",
                "Obtain and file the laboratory's certification for the testing location.",
            ),
        ),
        fm=(16,),
    ),
    Requirement(
        "lab.certificate_expired",
        "Labs",
        "Lab",
        "The certificate covers activation",
        ("Lab certificate",),
        (CLIA, LAB_CERT),
        Chip("entity", "valid through activation +90d", "labcert"),
        (
            Check(
                "lab.certificate_expired",
                Tier.P1,
                "Laboratory certification expired or expires before activation",
                "Obtain a current certificate from the laboratory that covers planned activation.",
            ),
            Check(
                "lab.certificate_expiring_soon",
                Tier.P3,
                "Laboratory certification expires soon after activation",
                "Confirm the renewal timeline with the lab and request the updated certificate.",
            ),
        ),
        valid_through("Certificate"),
        fm=(16,),
    ),
    Requirement(
        "lab.normal_ranges_missing",
        "Labs",
        "Lab",
        "Normal ranges are on file for each lab",
        ("Normal ranges",),
        (RANGES,),
        Chip("entity", "has normal ranges on file", "lab"),
        (
            Check(
                "lab.normal_ranges_missing",
                Tier.P2,
                "Laboratory normal ranges missing",
                "Request and file the laboratory's reference ranges for study tests.",
            ),
        ),
        fm=(17,),
    ),
    Requirement(
        "lab.normal_ranges_incomplete",
        "Labs",
        "Lab",
        "Each lab's ranges cover the protocol tests it runs",
        ("Protocol", "Normal ranges"),
        (RANGES,),
        Chip("relation", "cover the protocol's tests", "ranges>lab"),
        (
            Check(
                "lab.normal_ranges_incomplete",
                Tier.P2,
                "Normal ranges omit a test the protocol assigns to the laboratory",
                "Request ranges that cover every protocol test the laboratory performs.",
            ),
        ),
        fm=(17,),
    ),
    Requirement(
        "lab.certificate_type_insufficient",
        "Labs",
        "Lab",
        "A lab on a Certificate of Waiver runs only waived tests",
        ("Protocol", "Lab certificate", "Normal ranges"),
        (LAB_CERT, CLIA),
        Chip("relation", "certificate type covers the lab's tests", "labcert>lab"),
        (
            Check(
                "lab.certificate_type_insufficient",
                Tier.P1,
                "Laboratory holds a Certificate of Waiver but runs nonwaived tests",
                "Request a Compliance or Accreditation certificate for the lab.",
            ),
        ),
        fm=(17,),
    ),
    Requirement(
        "lab.identity_mismatch",
        "Labs",
        "Lab",
        "The 1572 lab and its certificate are the same lab",
        ("Form FDA 1572", "Lab certificate"),
        (faq_1572("Section 4, name and address of each clinical laboratory"),),
        Chip("relation", "names the lab as its certificate does", "f1572>lab"),
        (
            Check(
                "lab.identity_mismatch",
                Tier.P2,
                "Laboratory on Form 1572 does not match its certificate",
                "Verify the testing location and reconcile Form FDA 1572 and the laboratory certificate.",
            ),
        ),
        fm=(17,),
    ),
    Requirement(
        "lab.normal_ranges_wrong_lab",
        "Labs",
        "Lab",
        "Normal ranges belong to a lab the binder uses",
        ("Normal ranges",),
        (RANGES, faq_1572("Section 4, clinical laboratories")),
        Chip("relation", "belong to a lab in use", "ranges>lab"),
        (
            Check(
                "lab.normal_ranges_wrong_lab",
                Tier.P2,
                "Normal ranges are for a laboratory no other record names",
                "Obtain the normal ranges for the laboratory on Form FDA 1572 and file them.",
            ),
        ),
        matching("Each ranges sheet names the 1572 labs, the protocol's lab or a certified lab", "laboratory"),
        fm=(17,),
        cites="R16, R21 (FM 17)",
    ),
    Requirement(
        "equipment.calibration_missing",
        "Equipment",
        "Equipment",
        "Required equipment has a calibration record",
        ("Equipment inventory", "Calibration record"),
        (EQUIPMENT,),
        Chip("entity", "has a calibration record", "asset"),
        (
            Check(
                "equipment.calibration_missing",
                Tier.P2,
                "Required equipment has no calibration record",
                "Obtain and file the calibration record for the protocol-required equipment.",
            ),
        ),
        Window("Protocol-required equipment kinds", {"kind": "obligation", "source": "protocol"}),
        condition="Protocol requires the equipment",
        fm=(18,),
    ),
    Requirement(
        "equipment.calibration_overdue",
        "Equipment",
        "Equipment",
        "Calibration is not overdue at activation",
        ("Calibration record",),
        (EQUIPMENT,),
        Chip("entity", "due after activation +90d", "cal"),
        (
            Check(
                "equipment.calibration_overdue",
                Tier.P2,
                "Equipment calibration overdue by activation",
                "Arrange calibration by activation and file the updated record.",
            ),
            Check(
                "equipment.calibration_due_soon",
                Tier.P3,
                "Equipment calibration due soon after activation",
                "Schedule calibration before the due date and file the updated record.",
            ),
        ),
        Window(
            f"Calibration due date on or after activation; warn within {WARNING_DAYS} days",
            {"kind": "valid_through", "anchor": "activation", "warn_days": WARNING_DAYS},
        ),
        fm=(18,),
    ),
    Requirement(
        "equipment.id_mismatch",
        "Equipment",
        "Equipment",
        "Each calibration record matches an inventoried asset",
        ("Equipment inventory", "Calibration record"),
        (EQUIPMENT,),
        Chip("relation", "lists the calibrated asset id", "inv>asset"),
        (
            Check(
                "equipment.id_mismatch",
                Tier.P2,
                "Calibration record does not match an inventoried asset",
                "Verify the asset identifier and reconcile the inventory with the calibration record.",
            ),
        ),
        fm=(18,),
    ),
    Requirement(
        "irb.composition_invalid",
        "Start-up records",
        "IRB",
        "The IRB roster shows a board composed as 21 CFR 56.107 requires",
        ("IRB roster",),
        (IRB_COMPOSITION, appendix_c("IRB/IEC composition")),
        Chip("entity", "composed per 21 CFR 56.107", "irb"),
        (
            Check(
                "irb.composition_invalid",
                Tier.P1,
                "IRB roster does not show a board composed as 21 CFR 56.107 requires",
                "Ask the IRB for a roster that shows five voting members and the required mix.",
            ),
        ),
        Window("At least 5 voting members, one scientific, one nonscientific, one unaffiliated"),
    ),
    Requirement(
        "advertisement.not_irb_approved",
        "Start-up records",
        "IRB",
        "Each recruitment advertisement on file carries the IRB's approval of its current version",
        ("Advertisement",),
        (
            RECRUITING,
            appendix_c("Sample of information given to trial participants: Advertisement for participant recruitment"),
        ),
        Chip("entity", "approves each advertisement before use", "irb"),
        (
            Check(
                "advertisement.not_irb_approved",
                Tier.P2,
                "Recruitment advertisement lacks IRB approval of its current version",
                "Hold the advertisement until the IRB approves it, and file the approved version.",
            ),
        ),
        order(
            "IRB approval stamp dated on or after the advertisement version date",
            "advertisement.version_date",
            "advertisement.stamp",
        ),
    ),
    Requirement(
        "ip_label.caution_statement_missing",
        "Start-up records",
        "Study",
        "The investigational product label carries the federal caution statement",
        ("IP label sample",),
        (LABEL_STATEMENT, appendix_c("Sample of label(s) attached to investigational product container(s)")),
        Chip("entity", "label carries the investigational-use caution", "study"),
        (
            Check(
                "ip_label.caution_statement_missing",
                Tier.P2,
                "Investigational product label omits the federal caution statement",
                "Ask the sponsor for a corrected label before drug is received.",
            ),
        ),
        present("Label text includes the 21 CFR 312.6(a) statement"),
        condition=IND_STUDIES,
    ),
    Requirement(
        "ip.accountability_unreconciled",
        "Start-up records",
        "Study",
        "The investigational product accountability record reconciles row by row and with the shipment receipts",
        ("IP accountability record", "IP shipment receipt"),
        (IP_DISPOSITION, IP_ACCOUNTABILITY, CTMB_DARF),
        Chip("entity", "accountability record reconciles", "study"),
        (
            Check(
                "ip.accountability_balance_mismatch",
                Tier.P2,
                "IP accountability balance does not follow from the quantities in and out",
                "Recount stock on hand, correct the record with a dated, initialed entry and file a note explaining "
                "the discrepancy.",
            ),
            Check(
                "ip.accountability_receipt_mismatch",
                Tier.P2,
                "IP accountability record and shipment receipts disagree on quantity received",
                "Reconcile the record with the shipment receipts and the IRT, and correct whichever is wrong.",
            ),
        ),
        Window("Balance = previous balance + units in - units out; units received = units on receipts"),
    ),
    Requirement(
        "deviation.irb_submission_overdue",
        "Start-up records",
        "Study",
        "Each major protocol deviation is reported to the IRB within the window the sponsor sets",
        ("Protocol deviation log", "IRB correspondence log", "Sponsor requirements"),
        (PROMPT_IRB_REPORT, IRB_NONCOMPLIANCE, E6_PROMPT_REPORT),
        Chip("entity", "deviations reported to the IRB on time", "study"),
        (
            Check(
                "deviation.irb_submission_overdue",
                Tier.P1,
                "Major protocol deviation reported to the IRB late or not at all",
                "Report the deviation to the IRB now, enter it on the IRB correspondence log with its reference, and "
                "record why it was late.",
            ),
        ),
        Window(
            "IRB submission dated within the sponsor's stated days of awareness (working days when it says so); "
            "no window stated, no check",
            {"kind": "order", "earlier": "awareness", "later": "IRB submission"},
        ),
    ),
    Requirement(
        "training.task_credential_lapsed",
        "Training",
        DELEGATED,
        "Staff delegated a task the sponsor ties to a credential hold that credential, reissued within the sponsor's "
        "period",
        ("Task credential", "Delegation log", "Sponsor requirements"),
        (SPONSOR_TRAINING_RECEIVED, DELEGATE_QUALIFIED, E6_DELEGATED_QUALIFIED),
        Chip("record", "task credential current", "training"),
        (
            Check(
                "training.task_credential_lapsed",
                Tier.P2,
                "Staff delegated a task have no sponsor-required credential current at activation",
                "Obtain the reissued credential from the issuer and file it with the person's training records, or "
                "remove the task from their delegation.",
            ),
        ),
        Window(
            "Credential issued within the sponsor's stated months of activation (or unexpired when it prints an "
            "expiry); no credential rule stated, no check",
            {"kind": "recency", "unless": "printed_expiry"},
        ),
        condition=ON_DELEGATION_LOG,
    ),
    Requirement(
        "delegation.log_entry_not_delegated",
        "Delegation",
        DELEGATED,
        "Entries in a task log are made by people delegated that task on the entry date",
        ("Activity log", "Delegation log"),
        (E6_DELEGATION_RECORD, E6_IP_MANAGEMENT, SUPERVISED_DRUG_USE),
        Chip("record", "log entries made by delegated staff", "delegation"),
        (
            Check(
                "delegation.log_entry_not_delegated",
                Tier.P1,
                "Task log entry made by someone not delegated the task",
                "Have the PI delegate the task and train the person before further entries, or reassign the "
                "activity, and file a note to file for the entries already made.",
            ),
        ),
        Window(
            "Each entry's author holds a task code the delegation log gives for the log's task on the entry date; "
            "initials that fit nobody or several people are not judged",
            {"kind": "task_scope"},
        ),
        condition=ON_DELEGATION_LOG,
    ),
    Requirement(
        "agreement.cta_missing",
        "Start-up records",
        "Study",
        "An executed clinical trial agreement is on file",
        ("Clinical trial agreement",),
        (E6_AGREEMENTS, SITE_ACTIVATION_POLICY, appendix_c("Signed agreement between involved parties")),
        Chip("entity", "agreement executed before activation", "study"),
        (
            Check(
                "agreement.cta_missing",
                Tier.P1,
                "No clinical trial agreement on file",
                "Obtain the clinical trial agreement from the contracts office and file the executed copy.",
            ),
            Check(
                "agreement.cta_not_executed",
                Tier.P1,
                "Clinical trial agreement on file is not fully executed",
                "Obtain the fully signed clinical trial agreement from the contracts office.",
            ),
        ),
        Window("Signed and dated by both parties before activation", {"kind": "present"}),
    ),
    Requirement(
        "blinding.emergency_procedure_missing",
        "Start-up records",
        "Study",
        "A blinded study has an emergency unblinding procedure on file",
        ("Emergency unblinding procedure", "Protocol"),
        (E6_UNBLINDING, appendix_c("Emergency decoding procedures for blinded trials")),
        Chip("entity", "emergency unblinding procedure on file", "study"),
        (
            Check(
                "blinding.emergency_procedure_missing",
                Tier.P2,
                "Blinded study has no emergency unblinding procedure on file",
                "Obtain the sponsor's emergency unblinding procedure and train the investigators before enrolling.",
            ),
        ),
        Window("On file before enrolment", {"kind": "present"}),
        condition="Protocol states the study is blinded",
    ),
    Requirement(
        "training.system_missing",
        "Start-up records",
        DELEGATED,
        "System training is recorded for staff who use the IRT or eCRF",
        ("System training log", "Delegation log"),
        (
            E6_SYSTEM_TRAINING,
            SYSTEM_ACCESS_PRACTICE,
            appendix_c("Instructions for use of important trial-specific systems"),
        ),
        Chip("record", "system training recorded", "training"),
        (
            Check(
                "training.system_missing",
                Tier.P2,
                "No IRT or eCRF training record for staff delegated system tasks",
                "Arrange system training and file the record before access is granted.",
            ),
        ),
        present("Training recorded for each system the delegated tasks use"),
        condition=ON_DELEGATION_LOG,
    ),
    Requirement(
        "training.system_after_access",
        "Start-up records",
        DELEGATED,
        "System training precedes access to the IRT or eCRF",
        ("System training log",),
        (E6_SYSTEM_TRAINING, SYSTEM_ACCESS_PRACTICE),
        Chip("relation", "system training ≤ access", "training>delegation"),
        (
            Check(
                "training.system_after_access",
                Tier.P2,
                "IRT or eCRF access granted before system training",
                "Verify the dates, ask the sponsor to review activity before training and file the corrected record.",
            ),
        ),
        order("Training dated on or before account access", "system_training.date", "system_training.access"),
        condition=ON_DELEGATION_LOG,
    ),
)

BY_ID = {requirement.id: requirement for requirement in REQUIREMENTS}
OWNER = {check.id: requirement for requirement in REQUIREMENTS for check in requirement.checks}
CHECKS: dict[str, Check] = {
    check.id: check for check in sorted((c for r in REQUIREMENTS for c in r.checks), key=lambda c: c.tier)
}


def requires_ind(check: str) -> bool:
    return OWNER[check].ind_only


def sources(key: str) -> tuple[Citation, ...]:
    """Primary sources for a requirement id or a check id; a check cites its requirement unless it names its own."""
    if key in BY_ID:
        return BY_ID[key].sources
    return CHECKS[key].sources or OWNER[key].sources


def source_payload(key: str) -> list[dict]:
    return [asdict(c) for c in sources(key)]


def source_text(key: str) -> str:
    return "; ".join(f"{c.title}{f', {c.locator}' if c.locator else ''} <{c.url}>" for c in sources(key))

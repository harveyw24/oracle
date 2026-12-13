"""The requirement catalog: what one US drug site must hold, by role slot or study-level entity.

Each entry is data. Entries with checks are enforced by the rules of a profile; planned entries are known
requirements the verifier does not check yet.
"""

from dataclasses import dataclass

from oracle.context import AuditContext
from oracle.documents import INVESTIGATOR_TASKS, TASKS, Role
from oracle.findings import CHECKS, Tier
from oracle.graph.concepts import gate
from oracle.graph.profiles import FAILURES, PROFILES, ProfileId, requirement_source
from oracle.graph.requirements import RULES

DEFAULTS = AuditContext.model_fields
WARNING_DAYS = DEFAULTS["warning_days"].default
CV_MONTHS = DEFAULTS["cv_max_age_months"].default
GCP_MONTHS = DEFAULTS["gcp_validity_months"].default

LAB_DIRECTOR, REGULATORY_COORDINATOR = "lab_director", "regulatory_coordinator"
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

SLOT_GROUPS = ("Credentials", "Training", "Delegation", "Signatures")
STUDY_GROUPS = ("IRB and protocol", "Consent", "FDA forms", "Delegation log", "Labs", "Equipment")


@dataclass(frozen=True)
class Slot:
    id: str
    label: str
    minimum: int
    maximum: int | None
    on_1572: str
    tasks: str
    generated: bool = True
    note: str = ""


SLOTS = (
    Slot(PI, "Principal Investigator", 1, 1, "Section 1, signs", "Any task, including D and E"),
    Slot(SUB, "Sub-investigator", 0, None, "Section 6", "Any task, including D and E"),
    Slot(Role.COORDINATOR.value, "Study coordinator", 0, None, "No", "Any task except D and E"),
    Slot(Role.NURSE.value, "Research nurse", 0, None, "No", "Any task except D and E"),
    Slot(Role.PHARMACIST.value, "Pharmacist / IP manager", 0, None, "No", "Any task except D and E"),
    Slot(Role.LAB_TECHNICIAN.value, "Lab technician", 0, None, "No", "Any task except D and E"),
    Slot(
        LAB_DIRECTOR,
        "Lab director",
        0,
        None,
        "Lab named in Section 4",
        "No delegated tasks",
        False,
        "Signs the CLIA or CAP certificate. May be external to the site.",
    ),
    Slot(
        REGULATORY_COORDINATOR,
        "Regulatory coordinator",
        0,
        None,
        "No",
        "Any task except D and E",
        False,
        "Maintains the regulatory binder.",
    ),
)


@dataclass(frozen=True)
class Entry:
    id: str
    group: str
    applies_to: tuple[str, ...] | str
    statement: str
    evidence: tuple[str, ...]
    window_text: str = "Must exist"
    window: dict | None = None
    checks: tuple[str, ...] = ()
    condition: str | None = None
    planned_gate: str = "activation"
    planned_tier: Tier = Tier.P1
    fm: tuple[int, ...] = ()
    cites: str | None = None

    @property
    def status(self) -> str:
        return "checked" if self.checks else "planned"


def valid_through(what: str) -> tuple[str, dict]:
    return (
        f"{what} valid through activation; warn if it expires within {WARNING_DAYS} days after",
        {"kind": "valid_through", "anchor": "activation", "warn_days": WARNING_DAYS},
    )


def recency(what: str, months: int | None, suffix: str = "") -> tuple[str, dict]:
    return f"{what} within {months} months of activation{suffix}", {"kind": "recency", "months": months}


GCP_TEXT = f"GCP completed within {GCP_MONTHS} months of activation unless the certificate prints an expiry"


def ORDER(earlier: str, later: str) -> dict:
    return {"kind": "order", "earlier": earlier, "later": later}


IRB_COVERS = "IRB approval period from initial or continuing review covers activation"

REQUIREMENTS: tuple[Entry, ...] = (
    Entry("cv.missing", "Credentials", INVESTIGATORS, "A CV is on file", ("CV",), checks=("cv.missing",), fm=(8,)),
    Entry(
        "cv.unsigned",
        "Credentials",
        INVESTIGATORS,
        "The CV is signed and dated",
        ("CV",),
        "Signed and dated",
        {"kind": "present"},
        ("cv.unsigned",),
        fm=(22,),
    ),
    Entry(
        "cv.stale",
        "Credentials",
        INVESTIGATORS,
        "The CV is current",
        ("CV",),
        *recency("CV signed", CV_MONTHS),
        checks=("cv.stale",),
        fm=(22,),
    ),
    Entry(
        "license.missing",
        "Credentials",
        INVESTIGATORS,
        "A medical license is on file",
        ("Medical license",),
        checks=("license.missing",),
        fm=(13,),
    ),
    Entry(
        "license.state_mismatch",
        "Credentials",
        INVESTIGATORS,
        "The license is for the site's state",
        ("Medical license",),
        "License state equals site state",
        {"kind": "match", "field": "state"},
        ("license.state_mismatch",),
        fm=(13,),
    ),
    Entry(
        "license.expired",
        "Credentials",
        INVESTIGATORS,
        "The license does not lapse around activation",
        ("Medical license",),
        *valid_through("License"),
        checks=("license.expired", "license.expiring_soon"),
        fm=(13,),
    ),
    Entry(
        "financial_disclosure.missing",
        "Credentials",
        INVESTIGATORS,
        "A financial disclosure is on file for each investigator on the 1572",
        ("Financial disclosure",),
        checks=("financial_disclosure.missing",),
        condition="IND studies",
        fm=(9,),
    ),
    Entry(
        "training.gcp_missing",
        "Training",
        DELEGATED,
        "A GCP certificate is on file",
        ("GCP certificate",),
        checks=("training.gcp_missing",),
        condition="Staff on the delegation log",
        fm=(14,),
    ),
    Entry(
        "training.gcp_expired",
        "Training",
        DELEGATED,
        "GCP training has not lapsed",
        ("GCP certificate",),
        GCP_TEXT,
        {"kind": "recency", "months": GCP_MONTHS, "unless": "printed_expiry", "warn_days": WARNING_DAYS},
        ("training.gcp_expired", "training.gcp_expiring_soon"),
        condition="Staff on the delegation log",
        fm=(14,),
    ),
    Entry(
        "training.protocol_missing",
        "Training",
        DELEGATED,
        "Protocol training is recorded",
        ("Training log",),
        checks=("training.protocol_missing",),
        condition="Staff on the delegation log",
        fm=(11, 19),
    ),
    Entry(
        "training.protocol_version_outdated",
        "Training",
        DELEGATED,
        "Protocol training is on the current version",
        ("Training log", "Protocol"),
        "Trained on the protocol version in force",
        {"kind": "match", "field": "version"},
        ("training.protocol_version_outdated",),
        fm=(19,),
    ),
    Entry(
        "training.after_delegation_start",
        "Training",
        DELEGATED,
        "Training precedes delegated duties",
        ("Training log", "Delegation log"),
        "Training dated on or before delegation start",
        ORDER("training.date", "delegation.start"),
        ("training.after_delegation_start",),
        fm=(2, 11, 19),
    ),
    Entry(
        "delegation.pi_authorization_missing",
        "Delegation",
        DELEGATED,
        "The PI authorized the delegation entry",
        ("Delegation log",),
        checks=("delegation.pi_authorization_missing", "delegation.pi_authorization_pending"),
        fm=(12,),
    ),
    Entry(
        "delegation.authorized_after_start",
        "Delegation",
        DELEGATED,
        "The PI authorized before duties started",
        ("Delegation log",),
        "PI authorization dated on or before delegation start",
        ORDER("delegation.authorized_on", "delegation.start"),
        ("delegation.authorized_after_start",),
        fm=(12,),
    ),
    Entry(
        "delegation.task_outside_role",
        "Delegation",
        NON_INVESTIGATORS,
        f"Investigator-only tasks ({', '.join(sorted(INVESTIGATOR_TASKS))}) are held only by investigators",
        ("Delegation log",),
        "Task list excludes " + ", ".join(f"{t} {TASKS[t]}" for t in sorted(INVESTIGATOR_TASKS)),
        {"kind": "task_scope"},
        ("delegation.task_outside_role",),
        fm=(10,),
    ),
    Entry(
        "form1572.subinvestigator_not_listed",
        "Signatures",
        (SUB,),
        "A sub-investigator is listed on the 1572",
        ("Form FDA 1572", "Delegation log"),
        checks=("form1572.subinvestigator_not_listed",),
        condition="IND studies",
        fm=(10,),
    ),
    Entry(
        "planned.investigator_tasks_on_1572",
        "Signatures",
        NON_INVESTIGATORS,
        "Anyone doing investigator-level work is listed on 1572 Section 6",
        ("Form FDA 1572", "Delegation log"),
        condition="IND studies. Held by delegation.task_outside_role and form1572.subinvestigator_not_listed",
        fm=(10,),
        cites="R1, R17 (FAQ Q7, Q32-33). Any D or E delegate who is not a sub-investigator already fails "
        "task_outside_role, and a sub-investigator fails subinvestigator_not_listed, so a third check would "
        "only repeat one of them. Extending the task set to B and C needs a source.",
    ),
    Entry(
        "planned.licensed_task_license",
        "Credentials",
        (Role.NURSE.value, Role.PHARMACIST.value),
        "A license for the state covers each licensed task",
        ("Professional license",),
        *valid_through("License"),
        condition="Task needs licensure (needs a cited rule for which tasks)",
        fm=(11,),
    ),
    Entry(
        "planned.log_resignature",
        "Delegation",
        DELEGATED,
        "Delegation log entries are re-signed on the sponsor's cycle",
        ("Delegation log",),
        "Annual re-signature (policy-conditional)",
        {"kind": "recency", "months": 12},
        condition="Sponsor or institution policy",
        planned_tier=Tier.P2,
        fm=(12,),
    ),
    Entry(
        "identity.staff_name_mismatch",
        "Signatures",
        DELEGATED,
        "The name matches across CV, license, training and log",
        ("CV", "Medical license", "Training log", "Delegation log"),
        "Same person on every document. Initials, credentials, case and order are not a mismatch",
        {"kind": "match", "field": "name"},
        ("identity.staff_name_mismatch",),
        fm=(21,),
        cites="R15, R17 (FAQ Q19)",
    ),
    Entry(
        "planned.lab_director_qualification",
        "Credentials",
        (LAB_DIRECTOR,),
        "The lab director's CV is on file",
        ("CV",),
        condition="Lab named on the 1572",
        planned_tier=Tier.P2,
        fm=(16,),
    ),
    Entry(
        "planned.lab_director_signature",
        "Signatures",
        (LAB_DIRECTOR,),
        "The director named on the CLIA or CAP certificate matches the lab",
        ("Lab certificate",),
        "Director on the certificate is the lab's director",
        {"kind": "match", "field": "director"},
        planned_tier=Tier.P2,
        fm=(16, 21),
    ),
    Entry(
        "protocol.missing",
        "IRB and protocol",
        "Protocol",
        "The protocol is in the binder",
        ("Protocol",),
        checks=("protocol.missing",),
    ),
    Entry(
        "protocol.signature_missing",
        "IRB and protocol",
        "Protocol",
        "The PI signed the current protocol version",
        ("Protocol", "Protocol signature page"),
        "Signed page for the version in force",
        {"kind": "match", "field": "version"},
        ("protocol.signature_missing",),
        fm=(20,),
    ),
    Entry(
        "pi.identity_mismatch",
        "IRB and protocol",
        "Protocol",
        "Records agree on who the PI is",
        ("Protocol", "Form FDA 1572", "Delegation log"),
        checks=("pi.identity_mismatch",),
        fm=(7, 21),
    ),
    Entry(
        "irb.approval_missing",
        "IRB and protocol",
        "IRB",
        "An IRB approval letter exists",
        ("IRB letter",),
        checks=("irb.approval_missing",),
        fm=(1,),
    ),
    Entry(
        "irb.protocol_version_not_approved",
        "IRB and protocol",
        "IRB",
        "The IRB approved the current protocol version",
        ("IRB letter", "Protocol"),
        "Approval names the protocol version in force",
        {"kind": "match", "field": "version"},
        ("irb.protocol_version_not_approved",),
        fm=(2,),
    ),
    Entry(
        "irb.approval_expired",
        "IRB and protocol",
        "IRB",
        "The approval covers activation",
        ("IRB letter",),
        IRB_COVERS + f"; warn within {WARNING_DAYS} days after",
        {
            "kind": "valid_through",
            "anchor": "activation",
            "warn_days": WARNING_DAYS,
            "source": "initial_or_continuing_review",
        },
        ("irb.approval_expired", "irb.approval_expiring_soon"),
        fm=(4,),
    ),
    Entry(
        "irb.site_mismatch",
        "IRB and protocol",
        "IRB",
        "The IRB approval is for this site",
        ("IRB letter", "Form FDA 1572"),
        "Approval letter names the site on the 1572 or delegation log. A conditional letter is not an approval",
        {"kind": "match", "field": "site"},
        ("irb.site_mismatch",),
        fm=(1,),
        cites="R20, R21, R13 (FM 1). Conditional approval is a determination of its own, so it never counts as "
        "an approval and approval_missing and the version checks hold it.",
    ),
    Entry(
        "training.before_irb_approval",
        "IRB and protocol",
        "IRB",
        "Training on an amendment follows its IRB approval",
        ("IRB letter", "Training log"),
        "Training dated on or after the amendment's IRB approval",
        ORDER("irb.approval_date", "training.date"),
        ("training.before_irb_approval",),
        fm=(2,),
        cites="R1, R13, R16 (FM 2, 19). Applies to versions first approved by an amendment letter. "
        "Continuing review of the approval period is held by irb.approval_expiring_soon, whose date is the "
        "continuing review due date.",
    ),
    Entry(
        "document.version_missing",
        "IRB and protocol",
        "Protocol",
        "Versioned documents carry a version and a date",
        ("Protocol", "Consent form", "Investigator's Brochure"),
        "Version and version date printed on each edition",
        {"kind": "present"},
        ("document.version_missing",),
        fm=(23,),
        cites="R10, R12 (FM 23)",
    ),
    Entry(
        "irb.consent_version_not_approved",
        "Consent",
        "Consent",
        "The consent form in use is an IRB-approved version",
        ("Consent form", "IRB letter"),
        "Version matches an approved consent version",
        {"kind": "match", "field": "version"},
        ("irb.consent_version_not_approved",),
        fm=(3,),
    ),
    Entry(
        "form1572.missing",
        "FDA forms",
        "1572",
        "A Form FDA 1572 is on file",
        ("Form FDA 1572",),
        checks=("form1572.missing",),
        condition="IND studies",
        fm=(5,),
    ),
    Entry(
        "form1572.unsigned",
        "FDA forms",
        "1572",
        "The 1572 is signed and dated",
        ("Form FDA 1572",),
        "Signed and dated by the investigator",
        {"kind": "present"},
        ("form1572.unsigned",),
        condition="IND studies",
        fm=(6,),
    ),
    Entry(
        "form1572.irb_mismatch",
        "FDA forms",
        "1572",
        "The 1572 names the approving IRB",
        ("Form FDA 1572", "IRB letter"),
        checks=("form1572.irb_mismatch",),
        condition="IND studies",
        fm=(1,),
    ),
    Entry(
        "form1572.lab_not_listed",
        "FDA forms",
        "1572",
        "Labs named in the protocol are listed on the 1572",
        ("Form FDA 1572", "Protocol"),
        checks=("form1572.lab_not_listed",),
        condition="IND studies",
        fm=(15,),
    ),
    Entry(
        "form1572.signer_mismatch",
        "FDA forms",
        "1572",
        "The signer is the Section 1 investigator",
        ("Form FDA 1572",),
        "Signer equals the Section 1 investigator, ignoring titles and degrees",
        {"kind": "match", "field": "signer"},
        ("form1572.signer_mismatch",),
        "IND studies",
        fm=(6,),
        cites="R17 (FAQ Q18-19), R15",
    ),
    Entry(
        "form1572.protocol_mismatch",
        "FDA forms",
        "1572",
        "The 1572 covers this protocol",
        ("Form FDA 1572", "Protocol"),
        "Protocol number on the 1572 equals the protocol's. The current PI is held by pi.identity_mismatch",
        {"kind": "match", "field": "protocol_number"},
        ("form1572.protocol_mismatch",),
        "IND studies",
        fm=(5, 7),
        cites="R17 (FAQ Q7), R19, R3",
    ),
    Entry(
        "ib.missing",
        "FDA forms",
        "IB",
        "The Investigator's Brochure is on file",
        ("Investigator's Brochure",),
        checks=("ib.missing",),
        condition="IND studies",
        fm=(24,),
    ),
    Entry(
        "delegation.log_missing",
        "Delegation log",
        "Study",
        "A delegation of authority log exists",
        ("Delegation log",),
        checks=("delegation.log_missing",),
        fm=(12,),
    ),
    Entry(
        "lab.certificate_missing",
        "Labs",
        "Lab",
        "Each lab holds a CLIA or CAP certificate",
        ("Lab certificate",),
        checks=("lab.certificate_missing",),
        fm=(16,),
    ),
    Entry(
        "lab.certificate_expired",
        "Labs",
        "Lab",
        "The certificate covers activation",
        ("Lab certificate",),
        *valid_through("Certificate"),
        checks=("lab.certificate_expired", "lab.certificate_expiring_soon"),
        fm=(16,),
    ),
    Entry(
        "lab.normal_ranges_missing",
        "Labs",
        "Lab",
        "Normal ranges are on file for each lab",
        ("Normal ranges",),
        checks=("lab.normal_ranges_missing",),
        fm=(17,),
    ),
    Entry(
        "lab.normal_ranges_incomplete",
        "Labs",
        "Lab",
        "Each lab's ranges cover the protocol tests it runs",
        ("Protocol", "Normal ranges"),
        checks=("lab.normal_ranges_incomplete",),
        fm=(17,),
    ),
    Entry(
        "lab.certificate_type_insufficient",
        "Labs",
        "Lab",
        "A lab on a Certificate of Waiver runs only waived tests",
        ("Protocol", "Lab certificate", "Normal ranges"),
        checks=("lab.certificate_type_insufficient",),
        fm=(17,),
    ),
    Entry(
        "lab.identity_mismatch",
        "Labs",
        "Lab",
        "The 1572 lab and its certificate are the same lab",
        ("Form FDA 1572", "Lab certificate"),
        checks=("lab.identity_mismatch",),
        fm=(17,),
    ),
    Entry(
        "lab.normal_ranges_wrong_lab",
        "Labs",
        "Lab",
        "Normal ranges belong to a lab the binder uses",
        ("Normal ranges",),
        "Each ranges sheet names the 1572 labs, the protocol's lab or a certified lab",
        {"kind": "match", "field": "laboratory"},
        ("lab.normal_ranges_wrong_lab",),
        fm=(17,),
        cites="R16, R21 (FM 17)",
    ),
    Entry(
        "planned.ranges_not_superseded",
        "Labs",
        "Lab",
        "The ranges on file are the lab's current revision",
        ("Normal ranges",),
        "Latest effective date on file",
        planned_tier=Tier.P2,
        fm=(17,),
        cites="R16 says revisions are filed, and FP-19 says an older sheet beside a newer one is expected. "
        "No verified source says how to tell the lab issued a newer sheet that is not on file, so this stays planned.",
    ),
    Entry(
        "equipment.calibration_missing",
        "Equipment",
        "Equipment",
        "Required equipment has a calibration record",
        ("Equipment inventory", "Calibration record"),
        "Protocol-required equipment kinds",
        {"kind": "obligation", "source": "protocol"},
        ("equipment.calibration_missing",),
        "Protocol requires the equipment",
        fm=(18,),
    ),
    Entry(
        "equipment.calibration_overdue",
        "Equipment",
        "Equipment",
        "Calibration is not overdue at activation",
        ("Calibration record",),
        f"Calibration due date on or after activation; warn within {WARNING_DAYS} days",
        {"kind": "valid_through", "anchor": "activation", "warn_days": WARNING_DAYS},
        ("equipment.calibration_overdue", "equipment.calibration_due_soon"),
        fm=(18,),
    ),
    Entry(
        "equipment.id_mismatch",
        "Equipment",
        "Equipment",
        "Each calibration record matches an inventoried asset",
        ("Equipment inventory", "Calibration record"),
        checks=("equipment.id_mismatch",),
        fm=(18,),
    ),
)
IND_ONLY = {rule.check: rule.requires_ind for rule in RULES}


def tier_of(entry: Entry) -> Tier:
    return min((CHECKS[c].tier for c in entry.checks), default=entry.planned_tier)


def gate_of(entry: Entry) -> str:
    return min((gate(c) for c in entry.checks), default=entry.planned_gate)


def payload(entry: Entry, profile: ProfileId) -> dict:
    ind_only = entry.condition == "IND studies" or bool(entry.checks) and all(IND_ONLY[c] for c in entry.checks)
    source = requirement_source(entry.checks[0]) if entry.checks else f"{FAILURES}#1-ranked-taxonomy-of-failure-modes"
    return {
        "id": entry.id,
        "group": entry.group,
        "applies_to": entry.applies_to if isinstance(entry.applies_to, str) else list(entry.applies_to),
        "statement": entry.statement,
        "condition": entry.condition,
        "evidence": list(entry.evidence),
        "gate": gate_of(entry),
        "window_text": entry.window_text,
        "window": entry.window,
        "tier": tier_of(entry).name,
        "checks": list(entry.checks),
        "source": source,
        "fm": [f"FM {n}" for n in entry.fm],
        "status": entry.status,
        "applicable": PROFILES[profile].under_ind or not ind_only,
        "ind_only": ind_only,
        "cites": entry.cites,
    }


def catalog(profile: ProfileId) -> dict:
    items = [payload(entry, profile) for entry in REQUIREMENTS]
    live = [i for i in items if i["applicable"]]
    return {
        "profile": profile.value,
        "slots": [
            {
                "id": s.id,
                "label": s.label,
                "minimum": s.minimum,
                "maximum": s.maximum,
                "cardinality": "exactly 1" if s.maximum == 1 else f"{s.minimum}..n",
                "on_1572": s.on_1572,
                "tasks": s.tasks,
                "generated": s.generated,
                "note": s.note,
            }
            for s in SLOTS
        ],
        "slot_groups": list(SLOT_GROUPS),
        "study_groups": list(STUDY_GROUPS),
        "requirements": items,
        "counts": {
            "checked": sum(i["status"] == "checked" for i in live),
            "planned": sum(i["status"] == "planned" for i in live),
            "checks": sum(len(i["checks"]) for i in live),
        },
        "defaults": {"warning_days": WARNING_DAYS, "cv_max_age_months": CV_MONTHS, "gcp_validity_months": GCP_MONTHS},
    }


def assignment(graph: dict) -> dict:
    """Fill the role slots and study-level board with one binder's people and per-requirement status."""
    profile = ProfileId(graph["profile"] or ProfileId.US_IND.value)
    items = catalog(profile)
    nodes = {n["id"]: n for n in graph["nodes"]}
    verdicts: dict[tuple[str, str], list[dict]] = {}
    satisfied: set[tuple[str, str]] = set()
    for edge in graph["edges"]:
        if edge["rel"] not in {"violated_by", "satisfied_for"} or not edge["source"].startswith("req:"):
            continue
        check, target = edge["source"].removeprefix("req:"), edge["target"]
        if edge["rel"] == "satisfied_for":
            satisfied.add((check, target))
        else:
            tier = nodes[edge["source"]]["attrs"]["tier"]
            verdicts.setdefault((check, target), []).append(
                {
                    "check": check,
                    "tier": tier,
                    "message": edge["attrs"].get("message", ""),
                    "subject": nodes[target]["label"],
                }
            )

    def line(item: dict, targets: list[str]) -> dict:
        findings = [f for c in item["checks"] for t in targets for f in verdicts.get((c, t), [])]
        ok = sum(any((c, t) in satisfied for c in item["checks"]) for t in targets)
        if not item["applicable"]:
            verdict = "not_applicable"
        elif item["status"] == "planned":
            verdict = "planned"
        elif findings:
            verdict = "violated"
        elif ok:
            verdict = "satisfied"
        else:
            verdict = "not_applicable"
        return {"id": item["id"], "verdict": verdict, "findings": findings, "satisfied": ok}

    people: dict[str, list[dict]] = {}
    for node in nodes.values():
        if node["class"] == "Person":
            for role in node["attrs"].get("roles") or [node["attrs"].get("role")]:
                people.setdefault(role, []).append(node)
    slots = []
    for slot in items["slots"]:
        members = sorted(people.get(slot["id"], []), key=lambda p: p["label"])
        over = slot["maximum"] is not None and len(members) > slot["maximum"]
        slots.append(
            {
                **slot,
                "state": "empty" if len(members) < slot["minimum"] else "extra" if over else "ok",
                "people": [
                    {
                        "id": p["id"],
                        "name": p["label"],
                        "lines": [
                            line(i, [p["id"]])
                            for i in items["requirements"]
                            if isinstance(i["applies_to"], list)
                            and (slot["id"] in i["applies_to"] or any((c, p["id"]) in verdicts for c in i["checks"]))
                        ],
                    }
                    for p in members
                ],
            }
        )
    study_nodes = [n["id"] for n in nodes.values() if n["class"] in {"Study", "Lab", "Asset", "Irb"}]
    study = [line(i, study_nodes) for i in items["requirements"] if isinstance(i["applies_to"], str)]
    return {"catalog": items["requirements"], "slots": slots, "study": study, "counts": items["counts"]}

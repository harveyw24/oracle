"""The Concepts layer: typed node classes and relations (schema), and a binder's typed graph (instance).

Rules still run on the flat records in projection.py. This graph is a readable view of the same domain.
"""

from dataclasses import dataclass
from datetime import timedelta
from pathlib import PurePosixPath

from oracle.binder import Binder, lab_key, person_key, same_lab_name, version_key
from oracle.context import AuditContext, months_before
from oracle.definitions import PI, REGULATORY_COORDINATOR, SUB
from oracle.documents import (
    FACT_MODELS,
    TASKS,
    CurriculumVitae,
    DocType,
    Document,
    EquipmentCalibration,
    EquipmentInventory,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    InvestigatorBrochure,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    Protocol,
    ProtocolSignaturePage,
    Role,
    TrainingLog,
)
from oracle.findings import CHECKS
from oracle.graph.citations import CLIA, Citation, cfr
from oracle.graph.codify import record_text
from oracle.graph.contract import Match, Record, Rule
from oracle.graph.ontology import clause_matches
from oracle.graph.profiles import PROFILES, ProfileId, requirement_source
from oracle.graph.projection import asset, project, version
from oracle.graph.requirements import STUDY
from oracle.graph.trace import build_trace, jsonable

GROUPS = {
    "study": ("Study", "#2f6f9f"),
    "people": ("People", "#c2591b"),
    "facilities": ("Facilities and equipment", "#2f7d5b"),
    "parties": ("Parties beyond the site", "#9a6b1f"),
    "documents": ("Documents", "#7d8794"),
    "requirements": ("Requirements", "#7a5a99"),
}

DOC_LABELS = {
    DocType.PROTOCOL: "Protocol",
    DocType.PROTOCOL_SIGNATURE_PAGE: "Protocol signature page",
    DocType.INVESTIGATOR_BROCHURE: "Investigator's Brochure",
    DocType.IRB_LETTER: "IRB letter",
    DocType.CONSENT_FORM: "Consent form",
    DocType.FORM_1572: "Form FDA 1572",
    DocType.CV: "CV",
    DocType.MEDICAL_LICENSE: "Medical license",
    DocType.GCP_CERTIFICATE: "GCP certificate",
    DocType.FINANCIAL_DISCLOSURE: "Financial disclosure",
    DocType.DELEGATION_LOG: "Delegation log",
    DocType.TRAINING_LOG: "Training log",
    DocType.LAB_CERTIFICATE: "Lab certificate",
    DocType.LAB_NORMAL_RANGES: "Normal ranges",
    DocType.EQUIPMENT_INVENTORY: "Equipment inventory",
    DocType.EQUIPMENT_CALIBRATION: "Calibration record",
}
PARTY_DOC_LABELS = {
    DocType.SPONSOR_REQUIREMENTS: "Sponsor requirements",
    DocType.DELEGATION_TASK_MATRIX: "Sponsor task matrix",
    DocType.AGREEMENT: "Clinical trial agreement",
    DocType.IND_ACKNOWLEDGMENT: "IND acknowledgment",
    DocType.MONITORING_REPORT: "Monitoring report",
}


@dataclass(frozen=True)
class NodeClass:
    group: str
    description: str
    attrs: tuple[str, ...] = ()


CLASSES: dict[str, NodeClass] = {
    "Study": NodeClass("study", "The protocol under audit", ("protocol_number", "ind_number")),
    "ProtocolVersion": NodeClass("study", "One version of the protocol", ("version", "version_date", "on_file")),
    "ConsentVersion": NodeClass(
        "study", "One version of the consent form", ("version", "version_date", "on_file", "components")
    ),
    "IbEdition": NodeClass("study", "One edition of the Investigator's Brochure", ("edition", "edition_date")),
    "IrbAction": NodeClass(
        "study",
        "An IRB determination: initial, amendment, continuing review or acknowledgment",
        ("review", "determination", "letter_date", "approval_date", "expires", "sets_period"),
    ),
    "Task": NodeClass("study", "A delegable study task from the delegation log", ("code",)),
    "Activation": NodeClass("study", "Audit context: as-of, activation and warning dates", ("as_of", "activation")),
    "Person": NodeClass("people", "A named person, resolved by name key", ("name", "role")),
    "Role": NodeClass("people", "A site role a person fills, as the delegation log and 1572 name it", ("role",)),
    "Site": NodeClass("facilities", "The clinical site", ("name", "state")),
    "Irb": NodeClass("facilities", "An institutional review board", ("name",)),
    "Lab": NodeClass("facilities", "A laboratory used by the study", ("name", "address")),
    "Asset": NodeClass(
        "facilities", "An equipment item, or a required kind of equipment", ("asset_id", "kind", "required")
    ),
    **{
        f"doc:{kind.value}": NodeClass(
            "documents", f"{label} document", tuple(f for f in FACT_MODELS[kind].model_fields if f != "doc_type")
        )
        for kind, label in (DOC_LABELS | PARTY_DOC_LABELS).items()
    },
    "Sponsor": NodeClass("parties", "The company or institution that initiates the study and holds its IND", ("name",)),
    "Cro": NodeClass("parties", "A contract research organization doing work the sponsor transferred", ("name",)),
    "Fda": NodeClass("parties", "The US Food and Drug Administration, which receives the IND", ()),
    "Requirement": NodeClass("requirements", "One rule check of the active profile", ("tier", "gate", "source")),
}
LABELS = {
    "Irb": "IRB",
    "IbEdition": "IB edition",
    "IrbAction": "IRB action",
    "Cro": "CRO",
    "Fda": "FDA",
    **{f"doc:{k.value}": v for k, v in (DOC_LABELS | PARTY_DOC_LABELS).items()},
}
ROLES = [role.value for role in Role]


@dataclass(frozen=True)
class Relation:
    description: str
    pairs: tuple[tuple[str, str], ...]
    attrs: tuple[str, ...] = ()


def to(source: str, *targets: str) -> tuple[tuple[str, str], ...]:
    return tuple((source, target) for target in targets)


RELATIONS: dict[str, Relation] = {
    "governs": Relation(
        "A version governs the study",
        to("ProtocolVersion", "Study") + to("ConsentVersion", "Study") + to("IbEdition", "Study"),
    ),
    "supersedes": Relation(
        "A newer version replaces an older one",
        to("ProtocolVersion", "ProtocolVersion") + to("ConsentVersion", "ConsentVersion"),
    ),
    "approves": Relation(
        "An IRB action approves a version. Only initial and continuing review set the approval period",
        to("IrbAction", "ProtocolVersion", "ConsentVersion"),
        ("approval_date", "expires", "review", "sets_period"),
    ),
    "acknowledges": Relation(
        "An IRB acknowledges a submission without approving it", to("IrbAction", "ProtocolVersion")
    ),
    "issued_by": Relation("An IRB action comes from an IRB", to("IrbAction", "Irb")),
    "conducts": Relation("A site conducts the study", to("Site", "Study")),
    "lists": Relation(
        "Form 1572 names a person, laboratory or IRB", to("doc:form_1572", "Person", "Lab", "Irb"), ("section",)
    ),
    "signs": Relation(
        "A person signs a document",
        to("Person", "doc:form_1572", "doc:cv", "doc:protocol_signature_page", "doc:financial_disclosure"),
        ("signed_on",),
    ),
    "delegated": Relation(
        "The PI delegates a task to a person",
        to("Person", "Task"),
        ("start", "end", "authorized_on", "authorized_by", "role"),
    ),
    "holds": Relation(
        "A person holds a credential",
        to("Person", "doc:medical_license", "doc:gcp_certificate", "doc:cv", "doc:financial_disclosure"),
        ("state", "completed", "expires"),
    ),
    "trained_on": Relation("A person is trained on a protocol version", to("Person", "ProtocolVersion"), ("date",)),
    "certifies": Relation(
        "A lab certificate covers a laboratory", to("doc:lab_certificate", "Lab"), ("certifier", "expires", "address")
    ),
    "ranges_for": Relation("Normal ranges belong to a laboratory", to("doc:lab_normal_ranges", "Lab")),
    "requires": Relation(
        "A protocol version needs a laboratory or a kind of equipment", to("ProtocolVersion", "Lab", "Asset")
    ),
    "instance_of": Relation("An asset fulfils a required equipment kind", to("Asset", "Asset")),
    "calibrates": Relation(
        "A calibration record covers an asset", to("doc:equipment_calibration", "Asset"), ("date", "due")
    ),
    "inventories": Relation("The inventory lists an asset", to("doc:equipment_inventory", "Asset")),
    "fills": Relation("A person fills a site role", to("Person", "Role"), ("role",)),
    "sponsors": Relation("The sponsor initiates the study and holds its IND", to("Sponsor", "Study"), ("ind_number",)),
    "submits_to": Relation(
        "The sponsor submits the IND and each investigator's Form 1572 to FDA", to("Sponsor", "Fda"), ("ind_number",)
    ),
    "transfers_to": Relation(
        "The sponsor transfers obligations to a CRO in writing; obligations not transferred stay with the sponsor",
        to("Sponsor", "Cro"),
    ),
    "monitors": Relation("A sponsor or its CRO monitors the site", to("Sponsor", "Site") + to("Cro", "Site")),
    "contracts_with": Relation(
        "The clinical trial agreement binds sponsor and site", to("Sponsor", "Site"), ("executed",)
    ),
    "sets_policy": Relation(
        "A sponsor files documentation parameters or a task matrix that override the audit defaults",
        to("Sponsor", "doc:sponsor_requirements", "doc:delegation_task_matrix"),
    ),
    "oversees": Relation("An IRB's approval covers the site it names", to("Irb", "Site"), ("site",)),
    "asserted_by": Relation(
        "Evidence: the document that asserts an entity or relation",
        to("ProtocolVersion", "doc:protocol", "doc:protocol_signature_page")
        + to("ConsentVersion", "doc:consent_form")
        + to("IbEdition", "doc:investigator_brochure")
        + to("IrbAction", "doc:irb_letter")
        + to("Person", "doc:delegation_log", "doc:training_log")
        + to("Study", "doc:ind_acknowledgment")
        + to("Site", "doc:agreement")
        + to("Cro", "doc:monitoring_report"),
    ),
    "constrains": Relation("A requirement constrains a class or relation", to("Requirement", "Study")),
    "violated_by": Relation(
        "A requirement is violated by an entity (instance only)", to("Requirement", "Study", "Person", "Lab", "Asset")
    ),
    "satisfied_for": Relation(
        "A requirement holds for an entity (instance only)", to("Requirement", "Study", "Person", "Lab", "Asset")
    ),
}


@dataclass(frozen=True)
class Temporal:
    id: str
    left: str
    op: str
    right: str
    label: str
    checks: tuple[str, ...]
    note: str = ""


TEMPORAL = (
    Temporal(
        "trained_before_start",
        "trained_on.date",
        "<=",
        "delegated.start",
        "<= start",
        ("training.after_delegation_start",),
    ),
    Temporal(
        "authorized_before_start",
        "delegated.authorized_on",
        "<=",
        "delegated.start",
        "<= start",
        ("delegation.authorized_after_start",),
    ),
    Temporal(
        "credential_valid",
        "holds.expires",
        ">=",
        "activation",
        ">= activation",
        ("license.expired", "training.gcp_expired"),
    ),
    Temporal(
        "approval_valid",
        "approves.expires",
        ">=",
        "activation",
        ">= activation",
        ("irb.approval_expired",),
        "Only initial and continuing review set the approval period; amendments do not restart it",
    ),
    Temporal(
        "lab_certificate_valid", "certifies.expires", ">=", "activation", ">= activation", ("lab.certificate_expired",)
    ),
    Temporal(
        "calibration_valid", "calibrates.due", ">=", "activation", ">= activation", ("equipment.calibration_overdue",)
    ),
    Temporal("cv_current", "signs.signed_on", ">=", "activation-cv_window", ">= cutoff (CV)", ("cv.stale",)),
    Temporal(
        "credential_not_soon",
        "holds.expires",
        ">=",
        "activation+warning",
        ">= +90d (warning)",
        ("license.expiring_soon", "training.gcp_expiring_soon"),
    ),
    Temporal(
        "approval_not_soon",
        "approves.expires",
        ">=",
        "activation+warning",
        ">= +90d (warning)",
        ("irb.approval_expiring_soon",),
    ),
    Temporal(
        "lab_certificate_not_soon",
        "certifies.expires",
        ">=",
        "activation+warning",
        ">= +90d (warning)",
        ("lab.certificate_expiring_soon",),
    ),
    Temporal(
        "calibration_not_soon",
        "calibrates.due",
        ">=",
        "activation+warning",
        ">= +90d (warning)",
        ("equipment.calibration_due_soon",),
    ),
)

KIND_CONCEPTS = {
    "study": ["Study"],
    "dates": ["Activation"],
    "protocol": ["ProtocolVersion"],
    "protocol_signature": ["signs"],
    "ib": ["IbEdition"],
    "consent": ["ConsentVersion"],
    "approval": ["approves"],
    "consent_approval": ["approves"],
    "approval_set": ["approves"],
    "latest_approval": ["approves"],
    "canonical_pi": ["Person"],
    "pi_claim": ["Person"],
    "form": ["doc:form_1572"],
    "form_listing": ["lists"],
    "irb_identity": ["lists", "issued_by"],
    "investigator": ["Person"],
    "cv": ["holds", "signs"],
    "license": ["holds"],
    "local_license": ["holds"],
    "disclosure": ["holds"],
    "delegation_log": ["doc:delegation_log"],
    "delegate": ["delegated"],
    "investigator_tasks": ["delegated"],
    "gcp": ["holds"],
    "training_history": ["trained_on"],
    "training": ["trained_on"],
    "protocol_lab": ["requires"],
    "listed_lab": ["lists"],
    "lab_candidate": ["certifies"],
    "lab_certificate": ["certifies"],
    "lab_normal_ranges": ["ranges_for"],
    "lab_ranges_gap": ["ranges_for"],
    "lab_waiver_gap": ["ranges_for"],
    "required_equipment": ["requires"],
    "calibration": ["calibrates"],
    "inventory": ["inventories"],
    "inventory_asset": ["inventories"],
    "approval_site": ["approves", "oversees"],
    "protocol_approval": ["approves"],
    "versioned_document": ["ProtocolVersion", "ConsentVersion", "IbEdition"],
    "name_conflict": ["Person"],
    "unknown_lab_ranges": ["ranges_for"],
    "start_up_file": ["Study"],
    "roster_gap": ["Irb"],
    "advertisement_gap": ["Irb"],
    "cta": ["contracts_with"],
    "blinded_study": ["ProtocolVersion"],
    "unblinding_procedure": ["Study"],
    "system_duty": ["delegated"],
    "system_training": ["trained_on"],
    "ip_label": ["Study"],
    "sponsor_task_violation": ["delegated"],
    "ledger_break": ["Study"],
    "receipt_gap": ["Study"],
    "late_deviation_report": ["Study"],
    "task_credential_gap": ["delegated"],
    "undelegated_log_entry": ["delegated"],
}


@dataclass(frozen=True)
class Duty:
    """What one party or site role answers for. Site role ids match the role slots in the requirement catalog."""

    role: str
    party: str
    duties: str
    sources: tuple[Citation, ...] = ()


DUTIES = (
    Duty(
        "sponsor",
        "Sponsor",
        "Holds the IND, selects qualified investigators, collects each signed 1572 and financial disclosure, supplies "
        "the protocol, IB and labelled product, monitors the site, and may file rules that override audit defaults",
        (cfr(21, "312.50"), cfr(21, "312.53")),
    ),
    Duty(
        "cro",
        "Cro",
        "Does only the sponsor work transferred to it in writing, usually monitoring; the rest stays with the sponsor",
        (cfr(21, "312.52"),),
    ),
    Duty(
        "fda",
        "Fda",
        "Receives the IND and the 1572s; the 1572, IB and disclosure requirements apply only to IND studies",
        (cfr(21, "312.40"),),
    ),
    Duty(
        "irb",
        "Irb",
        "Approves the protocol version, consent versions and recruiting material for the site it names, for the "
        "period initial or continuing review sets; its membership must meet 21 CFR 56.107",
        (cfr(21, "56.109"), cfr(21, "56.107")),
    ),
    Duty(
        "laboratory",
        "Lab",
        "Runs protocol tests under a CLIA certificate that covers them and supplies normal ranges for each test",
        (CLIA,),
    ),
    Duty(
        PI,
        "Person",
        "Conducts the study under the signed protocol and 1572, supervises all staff, signs and dates each delegation",
        (cfr(21, "312.60"),),
    ),
    Duty(SUB, "Person", "Performs investigator tasks under the PI and is listed on the 1572", (cfr(21, "312.53"),)),
    Duty("coordinator", "Person", "Runs study visits and records within the tasks the PI delegates"),
    Duty("nurse", "Person", "Performs delegated clinical tasks such as vital signs, specimens and dosing"),
    Duty("pharmacist", "Person", "Receives, stores, dispenses and accounts for the investigational product"),
    Duty("lab_technician", "Person", "Collects, processes and ships specimens"),
    Duty(REGULATORY_COORDINATOR, "Person", "Maintains the regulatory binder and IRB submissions"),
)


@dataclass(frozen=True)
class Override:
    """A default the sponsor may replace by filing a document in the binder."""

    parameter: str
    document: DocType
    default: str
    checks: tuple[str, ...]
    conflict: str


SPONSOR_OVERRIDES = (
    *(
        Override(
            name,
            DocType.SPONSOR_REQUIREMENTS,
            f"{AuditContext.model_fields[name].default} months",
            checks,
            "two documents that disagree leave the default",
        )
        for name, checks in (
            ("cv_max_age_months", ("cv.stale",)),
            ("gcp_validity_months", ("training.gcp_expired", "training.gcp_expiring_soon")),
        )
    ),
    Override(
        "task roles",
        DocType.DELEGATION_TASK_MATRIX,
        "any role may hold any task except D and E",
        ("delegation.task_not_permitted_by_sponsor",),
        "two matrices that differ allow the union; D and E stay investigator-only",
    ),
)


def constrains(rule: Rule) -> list[str]:
    kinds = {m.kind for m in clause_matches(rule.clauses)}
    return sorted({concept for kind in kinds for concept in KIND_CONCEPTS[kind]})


def gate(check: str) -> str:
    return CHECKS[check].gate


def schema(profile: ProfileId) -> dict:
    rules = PROFILES[profile].rules
    nodes = [
        {
            "id": name,
            "group": cls.group,
            "label": LABELS.get(name, name),
            "description": cls.description,
            "attrs": list(cls.attrs),
        }
        for name, cls in CLASSES.items()
        if name != "Requirement"
    ]
    nodes[next(i for i, n in enumerate(nodes) if n["id"] == "Person")]["values"] = {"role": ROLES}
    requirements = [
        {
            "id": f"req:{rule.check}",
            "group": "requirements",
            "label": rule.check,
            "description": CHECKS[rule.check].title,
            "tier": CHECKS[rule.check].tier.name,
            "gate": gate(rule.check),
            "source": requirement_source(rule.check),
            "requires_ind": rule.requires_ind,
            "constrains": constrains(rule),
            "temporal": [t.id for t in TEMPORAL if rule.check in t.checks],
        }
        for rule in rules
    ]
    return {
        "profile": profile.value,
        "groups": [{"id": key, "label": label, "color": color} for key, (label, color) in GROUPS.items()],
        "nodes": nodes + requirements,
        "relations": [
            {
                "id": name,
                "description": rel.description,
                "attrs": list(rel.attrs),
                "pairs": [list(p) for p in rel.pairs],
            }
            for name, rel in RELATIONS.items()
            if name not in {"constrains", "violated_by", "satisfied_for"}
        ],
        "temporal": [
            {
                "id": t.id,
                "left": t.left,
                "op": t.op,
                "right": t.right,
                "label": t.label,
                "checks": list(t.checks),
                "note": t.note,
            }
            for t in TEMPORAL
        ],
    }


class Graph:
    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}
        self.edges: list[dict] = []

    def node(self, id: str, cls: str, label: str, **attrs) -> str:
        found = self.nodes.setdefault(
            id, {"id": id, "class": cls, "group": CLASSES[cls].group, "label": label, "attrs": {}}
        )
        found["attrs"].update({k: jsonable(v) for k, v in attrs.items() if v is not None})
        return id

    def edge(self, rel: str, source: str, target: str, evidence: str | None = None, **attrs) -> dict:
        edge = {
            "id": f"e{len(self.edges)}",
            "rel": rel,
            "source": source,
            "target": target,
            "attrs": {k: jsonable(v) for k, v in attrs.items() if v is not None},
            "evidence": [evidence] if evidence else [],
        }
        self.edges.append(edge)
        return edge


HEADLINE = {
    "approves": ("expires",),
    "trained_on": ("date",),
    "delegated": ("start", "authorized_on"),
    "holds": ("expires",),
    "certifies": ("expires",),
    "calibrates": ("due",),
    "signs": ("signed_on",),
}
PRECEDENCE = [Role.PRINCIPAL_INVESTIGATOR, Role.SUB_INVESTIGATOR]


def edge_label(edge: dict) -> str:
    dates = [str(edge["attrs"][a]) for a in HEADLINE.get(edge["rel"], ()) if a in edge["attrs"]]
    return " ".join([edge["rel"], *dates])


def applicable_subjects(rule: Rule, records) -> set[str]:
    if rule.subject == STUDY:
        return {STUDY}
    kinds = {c.kind for c in rule.clauses if isinstance(c, Match) and c.fields.get("subject") == rule.subject}
    return {r.fields["subject"] for r in records if r.kind in kinds and "subject" in r.fields}


def instance(documents: list[Document], ctx: AuditContext, trace: dict | None = None) -> dict:
    """Typed graph of one binder, with each requirement of the active profile marked violated or satisfied."""
    binder = Binder(documents)
    trace = trace or build_trace(documents, ctx)
    g = Graph()
    roles: dict[str, set[Role]] = {}
    doc_ids: dict[str, str] = {}

    for doc in documents:
        kind = doc.facts.doc_type
        if kind in DOC_LABELS:
            doc_ids[doc.path] = g.node(
                f"doc:{doc.path}",
                f"doc:{kind.value}",
                PurePosixPath(doc.path).stem,
                path=doc.path,
                **{
                    k: v
                    for k, v in doc.facts.model_dump(mode="json").items()
                    if k != "doc_type" and v not in (None, [], "")
                },
            )

    protocol_number = next((n for d in documents if (n := getattr(d.facts, "protocol_number", None))), None)
    ind = binder.protocol[1].ind_number if binder.protocol else None
    study = g.node("study", "Study", protocol_number or "Study", protocol_number=protocol_number, ind_number=ind)

    def evidence_edge(source: str, path: str) -> None:
        if path in doc_ids:
            g.edge("asserted_by", source, doc_ids[path])

    def protocol_version(raw: str | None) -> str | None:
        key = version(raw)
        if key is None:
            return None
        missing = f"protocol:{key}" not in g.nodes
        return g.node(
            f"protocol:{key}", "ProtocolVersion", f"Protocol v{key}", version=key, on_file=False if missing else None
        )

    def consent_version(raw: str | None) -> str | None:
        key = version(raw)
        if key is None:
            return None
        missing = f"consent:{key}" not in g.nodes
        return g.node(
            f"consent:{key}", "ConsentVersion", f"Consent v{key}", version=key, on_file=False if missing else None
        )

    def person(name: str | None, role: Role | None = None) -> str | None:
        key = person_key(name or "")
        if not key:
            return None
        roles.setdefault(key, set())
        if role:
            roles[key].add(role)
        return g.node(f"person:{key}", "Person", name, name=name)

    def irb(name: str | None) -> str | None:
        if not name:
            return None
        known = next((n for n in g.nodes.values() if n["class"] == "Irb" and same_lab_name(n["label"], name)), None)
        return known["id"] if known else g.node(f"irb:{lab_key(name)}", "Irb", name, name=name)

    def lab(name: str, fuzzy: bool = False, address: str | None = None) -> str:
        known = None
        if fuzzy:
            known = next((n for n in g.nodes.values() if n["class"] == "Lab" and same_lab_name(n["label"], name)), None)
        return known["id"] if known else g.node(f"lab:{lab_key(name)}", "Lab", name, name=name, address=address)

    def equipment(identifier: str, label: str | None = None, kind=None) -> str:
        return g.node(f"equipment:{identifier}", "Asset", label or identifier, asset_id=label or identifier, kind=kind)

    for doc, p in binder.of(Protocol):
        pid = g.node(
            f"protocol:{version(p.version) or doc.path}",
            "ProtocolVersion",
            f"Protocol v{version(p.version) or '?'}",
            version=version(p.version),
            version_date=p.version_date,
            on_file=True,
        )
        g.edge("governs", pid, study, doc.path)
        evidence_edge(pid, doc.path)
        for kind in p.required_equipment:
            slot = g.node(f"equipment:{kind}", "Asset", f"{kind} (required)", kind=str(kind), required=True)
            g.edge("requires", pid, slot, doc.path)
        if p.central_laboratory:
            g.edge("requires", pid, lab(p.central_laboratory), doc.path, role="central laboratory")
    for doc, brochure in binder.of(InvestigatorBrochure):
        ib = g.node(
            f"ib:{brochure.edition or doc.path}",
            "IbEdition",
            f"IB {brochure.edition or ''}".strip(),
            edition=brochure.edition,
            edition_date=brochure.edition_date,
        )
        g.edge("governs", ib, study, doc.path)
        evidence_edge(ib, doc.path)
    for doc, c in binder.consents:
        key = version(c.version)
        if key:
            cid = g.node(
                f"consent:{key}",
                "ConsentVersion",
                f"Consent v{key}",
                version=key,
                version_date=c.version_date,
                on_file=True,
            )
            g.edge("governs", cid, study, doc.path)
            evidence_edge(cid, doc.path)
    for doc, c in binder.consent_components:
        if key := version(binder.consent_version(c)):
            cid = g.node(f"consent:{key}", "ConsentVersion", f"Consent v{key}", version=key)
            g.nodes[cid]["attrs"].setdefault("components", []).append(
                f"{c.component}{f' ({c.language})' if c.language else ''}: {doc.path}"
            )
            evidence_edge(cid, doc.path)
    for doc, page in binder.of(ProtocolSignaturePage):
        if pid := protocol_version(page.protocol_version):
            evidence_edge(pid, doc.path)
        if who := person(page.investigator_name, Role.PRINCIPAL_INVESTIGATOR):
            signed = page.signature.signed_date if page.signature and page.signature.signed else None
            g.edge("signs", who, doc_ids[doc.path], doc.path, signed_on=signed)

    for i, (doc, letter) in enumerate(binder.of(IrbLetter)):
        review = letter.review.value.replace("_", " ") if letter.review else "review"
        approved = letter.determination == IrbDetermination.APPROVED
        action = g.node(
            f"irb_action:{i}",
            "IrbAction",
            f"{review} {'approval' if approved else letter.determination or ''}".strip(),
            review=letter.review,
            determination=letter.determination,
            letter_date=letter.letter_date,
            approval_date=letter.approval_date,
            expires=letter.expiration_date,
            sets_period=approved and letter.review != IrbReview.AMENDMENT,
        )
        evidence_edge(action, doc.path)
        if body := irb(letter.irb_name):
            g.edge("issued_by", action, body, doc.path)
        if approved:
            targets = [protocol_version(letter.approved_protocol_version)] + [
                consent_version(v) for v in letter.approved_consent_versions
            ]
            for target in filter(None, targets):
                g.edge(
                    "approves",
                    action,
                    target,
                    doc.path,
                    approval_date=letter.approval_date,
                    expires=letter.expiration_date,
                    review=letter.review,
                    sets_period=letter.review != IrbReview.AMENDMENT,
                )
        elif target := protocol_version(letter.approved_protocol_version):
            g.edge("acknowledges", action, target, doc.path)

    if binder.site:
        site = g.node("site", "Site", binder.site.name or "Site", name=binder.site.name, state=binder.site_state)
        g.edge("conducts", site, study)

    if binder.pi_name:
        person(binder.pi_name, Role.PRINCIPAL_INVESTIGATOR)
    for doc, form in binder.of(Form1572):
        if who := person(form.investigator_name, Role.PRINCIPAL_INVESTIGATOR):
            signed = form.signature.signed_date if form.signature and form.signature.signed else None
            g.edge("signs", who, doc_ids[doc.path], doc.path, signed_on=signed)
            g.edge("lists", doc_ids[doc.path], who, doc.path, section="1")
        for name in form.sub_investigators:
            if who := person(name, Role.SUB_INVESTIGATOR):
                g.edge("lists", doc_ids[doc.path], who, doc.path, section="6")
        for listed in form.laboratories:
            if listed.name:
                address = listed.address.line if listed.address else None
                g.edge("lists", doc_ids[doc.path], lab(listed.name, address=address), doc.path, section="4")
        if listed_irb := irb(form.irb.name if form.irb else None):
            g.edge("lists", doc_ids[doc.path], listed_irb, doc.path, section="7")

    if binder.delegation_log:
        doc, log = binder.delegation_log
        for entry in log.entries:
            if who := person(entry.name, entry.role):
                evidence_edge(who, doc.path)
                for code in entry.tasks:
                    task = g.node(f"task:{code}", "Task", TASKS.get(code, code), code=code)
                    g.edge(
                        "delegated",
                        who,
                        task,
                        doc.path,
                        start=entry.start_date,
                        end=entry.end_date,
                        authorized_on=entry.pi_authorized_on if entry.pi_authorized else None,
                        authorized_by=log.principal_investigator if entry.pi_authorized else None,
                        role=entry.role,
                    )
    for doc, cv in binder.of(CurriculumVitae):
        if who := person(cv.person_name):
            signed = cv.signature.signed_date if cv.signature and cv.signature.signed else None
            g.edge("holds", who, doc_ids[doc.path], doc.path, state="signed" if signed else "unsigned")
            g.edge("signs", who, doc_ids[doc.path], doc.path, signed_on=signed)
    for doc, lic in binder.of(MedicalLicense):
        if who := person(lic.person_name):
            g.edge("holds", who, doc_ids[doc.path], doc.path, state=lic.state, expires=lic.expiration_date)
    for doc, cert in binder.of(GcpCertificate):
        if who := person(cert.person_name):
            expires = cert.expiration_date
            if expires is None and cert.completion_date and ctx.gcp_validity_months:
                expires = months_before(cert.completion_date, -ctx.gcp_validity_months)
            g.edge("holds", who, doc_ids[doc.path], doc.path, completed=cert.completion_date, expires=expires)
    for doc, form in binder.of(FinancialDisclosure):
        if who := person(form.person_name):
            signed = form.signature.signed_date if form.signature and form.signature.signed else None
            g.edge("holds", who, doc_ids[doc.path], doc.path)
            g.edge("signs", who, doc_ids[doc.path], doc.path, signed_on=signed)
    for doc, log in binder.of(TrainingLog):
        for row in log.entries:
            if who := person(row.name):
                evidence_edge(who, doc.path)
                if target := protocol_version(row.protocol_version):
                    g.edge("trained_on", who, target, doc.path, date=row.training_date)

    for doc, cert in binder.of(LabCertificate):
        if cert.laboratory and cert.laboratory.name:
            where = cert.laboratory.address
            address = ", ".join(filter(None, [where.line, where.city, where.state])) if where else None
            g.edge(
                "certifies",
                doc_ids[doc.path],
                lab(cert.laboratory.name, fuzzy=True),
                doc.path,
                certifier=cert.certifier,
                expires=cert.expiration_date,
                address=address,
            )
    for doc, ranges in binder.of(LabNormalRanges):
        if ranges.laboratory_name:
            g.edge("ranges_for", doc_ids[doc.path], lab(ranges.laboratory_name, fuzzy=True), doc.path)
    for doc, cal in binder.of(EquipmentCalibration):
        if identifier := asset(cal.asset_id):
            item = equipment(identifier, cal.asset_id, str(cal.kind) if cal.kind else None)
            g.edge("calibrates", doc_ids[doc.path], item, doc.path, date=cal.calibration_date, due=cal.next_due_date)
            if cal.kind and f"equipment:{cal.kind}" in g.nodes:
                g.edge("instance_of", item, f"equipment:{cal.kind}", doc.path)
    for doc, inventory in binder.of(EquipmentInventory):
        for entry in inventory.items:
            if identifier := asset(entry.asset_id):
                g.edge(
                    "inventories",
                    doc_ids[doc.path],
                    equipment(identifier, entry.asset_id, str(entry.kind) if entry.kind else None),
                    doc.path,
                )

    for node in g.nodes.values():
        if node["class"] == "Person":
            key = node["id"].removeprefix("person:")
            ordered = sorted(
                roles[key], key=lambda r: (PRECEDENCE.index(r) if r in PRECEDENCE else len(PRECEDENCE), r.value)
            )
            node["attrs"]["role"] = ordered[0].value if ordered else "other"
            node["attrs"]["roles"] = [r.value for r in ordered]
    for cls in ("ProtocolVersion", "ConsentVersion"):
        versions = sorted(
            (n for n in g.nodes.values() if n["class"] == cls and "version" in n["attrs"]),
            key=lambda n: version_key(n["attrs"]["version"]),
        )
        for older, newer in zip(versions, versions[1:], strict=False):
            g.edge("supersedes", newer["id"], older["id"])

    records = project(documents, ctx) if documents else []
    add_requirements(g, records, trace)
    events = timeline(g, ctx)
    spans = intervals(g, ctx)
    for edge in g.edges:
        edge["label"] = edge_label(edge)
    return {
        "groups": [{"id": key, "label": label, "color": color} for key, (label, color) in GROUPS.items()],
        "context": {
            "as_of": ctx.as_of.isoformat(),
            "activation": ctx.activation_date.isoformat(),
            "warning": (ctx.activation_date + timedelta(days=ctx.warning_days)).isoformat(),
        },
        "profile": trace["selection"]["profile"],
        "nodes": list(g.nodes.values()),
        "edges": g.edges,
        "events": events,
        "intervals": spans,
        "records": [record_text(r) for r in records],
    }


EDITION_CLASS = {"protocol": "ProtocolVersion", "consent": "ConsentVersion", "ib": "IbEdition"}


def subject_node(g: Graph, subject: str) -> str:
    """The node a finding's subject names. A document edition maps onto its version node, not onto the study."""
    if subject in g.nodes:
        return subject
    prefix = subject.split(":")[0]
    if prefix == "document":
        kind, _, raw = subject.split(":", 1)[1].partition("-")
        edition = f"{kind}:{version(raw)}"
        if edition in g.nodes:
            return edition
        if kind in EDITION_CLASS:
            return g.node(subject, EDITION_CLASS[kind], f"{kind} {raw}")
    cls = {"person": "Person", "lab": "Lab", "equipment": "Asset"}.get(prefix, "Study")
    return g.node(subject, cls, subject.split(":", 1)[-1])


def add_requirements(g: Graph, records: list[Record], trace: dict) -> None:
    chosen = trace["selection"]["profile"]
    rules = PROFILES[ProfileId(chosen)].rules if chosen else PROFILES[ProfileId.US_IND].rules
    by_check = {row["check"]: row for row in trace["rules"]}
    for rule in rules:
        row = by_check.get(rule.check, {})
        firings = {f["subject"]: f for f in row.get("firings", [])}
        status = "violated" if firings else "satisfied" if row.get("evaluated") else "not_evaluated"
        node = g.node(
            f"req:{rule.check}",
            "Requirement",
            rule.check,
            title=CHECKS[rule.check].title,
            tier=CHECKS[rule.check].tier.name,
            gate=gate(rule.check),
            source=requirement_source(rule.check),
            requires_ind=rule.requires_ind,
            constrains=constrains(rule),
            temporal=[t.id for t in TEMPORAL if rule.check in t.checks],
            status=status,
        )
        for subject, firing in firings.items():
            target = subject_node(g, subject)
            g.edge("violated_by", node, target, message=firing["message"], evidence=firing["evidence"])
        if row.get("evaluated"):
            for subject in sorted(applicable_subjects(rule, records) - firings.keys()):
                g.edge("satisfied_for", node, subject_node(g, subject))


def intervals(g: Graph, ctx: AuditContext) -> list[dict]:
    """Time-indexed facts as periods, as FHIR PractitionerRole.period does: credentials, approvals and delegations."""
    activation = ctx.activation_date.isoformat()
    warning = (ctx.activation_date + timedelta(days=ctx.warning_days)).isoformat()
    nodes, spans, delegated = g.nodes, [], {}

    def span(lane: str, kind: str, node: str, label: str, start: str | None, end: str | None) -> None:
        spans.append(
            {
                "lane": lane,
                "kind": kind,
                "node": node,
                "label": label,
                "start": start,
                "end": end,
                "bad": bool(end) and end < activation,
                "warn": bool(end) and end < warning,
            }
        )

    for edge in g.edges:
        a, src, dst = edge["attrs"], edge["source"], edge["target"]
        if edge["rel"] == "approves" and a.get("sets_period") and a.get("expires"):
            span("IRB", "approval_period", src, f"{nodes[dst]['label']} approval", a.get("approval_date"), a["expires"])
        elif edge["rel"] == "holds" and a.get("expires"):
            gcp = nodes[dst]["class"] == "doc:gcp_certificate"
            span(
                "Credentials",
                "gcp_expiry" if gcp else "license_expiry",
                src,
                f"{nodes[src]['label']}: {'GCP' if gcp else 'license'}",
                a.get("completed"),
                a["expires"],
            )
        elif edge["rel"] == "certifies" and a.get("expires"):
            span("Credentials", "lab_cert_expiry", dst, f"{nodes[dst]['label']}: certificate", None, a["expires"])
        elif edge["rel"] == "calibrates" and a.get("due"):
            span("Equipment", "calibration_due", dst, f"{nodes[dst]['label']}: calibration", a.get("date"), a["due"])
        elif edge["rel"] == "delegated" and a.get("start"):
            first, last = delegated.get(src, (a["start"], a.get("end")))
            delegated[src] = (
                min(first, a["start"]),
                None if a.get("end") is None or last is None else max(last, a["end"]),
            )
    for who, (start, end) in delegated.items():
        span("Delegation", "delegation_period", who, f"{nodes[who]['label']}: delegated", start, end)
    return spans


def timeline(g: Graph, ctx: AuditContext) -> list[dict]:
    activation = ctx.activation_date.isoformat()
    warning = (ctx.activation_date + timedelta(days=ctx.warning_days)).isoformat()
    nodes = g.nodes
    events: dict[tuple, dict] = {}

    def add(
        lane: str,
        kind: str,
        day: str | None,
        node: str,
        label: str,
        bad: bool = False,
        warn: bool = False,
        edge: dict | None = None,
    ) -> None:
        if not day:
            return
        key = (kind, day, node, label)
        events.setdefault(
            key, {"lane": lane, "kind": kind, "date": day, "node": node, "label": label, "bad": bad, "warn": warn}
        )
        if edge is not None and (bad or warn):
            edge["flag"] = "bad" if bad or edge.get("flag") == "bad" else "warn"

    starts: dict[str, str] = {}
    trained: dict[str, str] = {}
    current = {
        e["source"]
        for e in g.edges
        if e["rel"] == "delegated" and (not e["attrs"].get("end") or e["attrs"]["end"] >= activation)
    } | {n["id"] for n in nodes.values() if n["attrs"].get("role") in ("principal_investigator", "sub_investigator")}
    for edge in g.edges:
        a = edge["attrs"]
        if edge["rel"] == "delegated" and a.get("start"):
            starts[edge["source"]] = min(starts.get(edge["source"], a["start"]), a["start"])
        if edge["rel"] == "trained_on" and a.get("date"):
            trained[edge["source"]] = min(trained.get(edge["source"], a["date"]), a["date"])
    for edge in g.edges:
        a, rel, src, dst = edge["attrs"], edge["rel"], edge["source"], edge["target"]
        who = nodes[src]["label"]
        if rel == "approves":
            add("IRB", "approval", a.get("approval_date"), src, f"{nodes[src]['label']} approves {nodes[dst]['label']}")
            if a.get("sets_period") and (day := a.get("expires")):
                add(
                    "IRB",
                    "approval_expiry",
                    day,
                    src,
                    f"IRB approval expires ({nodes[dst]['label']})",
                    day < activation,
                    day < warning,
                    edge,
                )
        elif rel == "holds" and (day := a.get("expires")):
            kind = "gcp_expiry" if nodes[dst]["class"] == "doc:gcp_certificate" else "license_expiry"
            add(
                "Credentials",
                kind,
                day,
                src,
                f"{who}: {kind.split('_')[0].upper()} expires",
                day < activation and src in current,
                day < warning and src in current,
                edge,
            )
        elif rel == "certifies" and (day := a.get("expires")):
            add(
                "Credentials",
                "lab_cert_expiry",
                day,
                dst,
                f"{nodes[dst]['label']}: certificate expires",
                day < activation,
                day < warning,
                edge,
            )
        elif rel == "delegated":
            late = bool(a.get("authorized_on")) and a["authorized_on"] > a["start"] if a.get("start") else False
            add(
                "Delegation",
                "delegation_start",
                a.get("start"),
                src,
                f"{who}: delegation starts",
                late or trained.get(src, "") > a.get("start", "9"),
                edge=edge,
            )
            add("Delegation", "authorized", a.get("authorized_on"), src, f"{who}: PI authorizes", late, edge=edge)
        elif rel == "trained_on":
            late = bool(starts.get(src)) and a.get("date", "") > starts[src]
            add(
                "Delegation",
                "training",
                a.get("date"),
                src,
                f"{who}: trained on {nodes[dst]['label']}",
                late,
                edge=edge,
            )
        elif rel == "calibrates" and (day := a.get("due")):
            add(
                "Equipment",
                "calibration_due",
                day,
                dst,
                f"{nodes[dst]['label']}: calibration due",
                day < activation,
                day < warning,
                edge,
            )
    ordered = sorted(events.values(), key=lambda e: e["date"])
    return [
        *ordered,
        {
            "lane": "Audit",
            "kind": "audit",
            "date": ctx.as_of.isoformat(),
            "node": None,
            "label": "Audit date",
            "bad": False,
            "warn": False,
        },
        {
            "lane": "Audit",
            "kind": "activation",
            "date": activation,
            "node": None,
            "label": "Planned activation",
            "bad": False,
            "warn": False,
        },
    ]

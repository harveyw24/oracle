"""Entity, document and rule graph for a requirement profile, derived from its Rule objects."""

import re

from oracle.documents import FACT_MODELS, DocType, Role
from oracle.extract import DESCRIPTIONS
from oracle.graph.contract import Absent, Compare, Match, Rule, Var
from oracle.graph.ontology import clause_matches, render_rule
from oracle.graph.profiles import PROFILES

STAFF = [Role.COORDINATOR, Role.NURSE, Role.PHARMACIST, Role.LAB_TECHNICIAN]
ENTITIES = {
    "pi": (
        "Principal investigator",
        "Signs the protocol signature page and Form 1572; needs a CV, a license, a disclosure and GCP training.",
    ),
    "subi": (
        "Sub-investigator",
        "Listed on Form 1572 section 6; needs a CV, a license, a disclosure and GCP training.",
    ),
    **{
        f"staff:{role.value}": (
            role.value.replace("_", " ").capitalize(),
            "Delegated staff: needs a delegation entry, PI authorization, GCP and protocol training.",
        )
        for role in STAFF
    },
    "study": ("Study and site", "The protocol, its current version and the site state."),
    "irb": ("IRB", "Approves the protocol version and the consent versions."),
    "lab": ("Laboratory", "Listed on Form 1572 section 4; needs certificates and normal ranges."),
    "equipment": ("Equipment", "Protocol-required equipment; needs calibration and an inventory entry."),
    "dates": ("Activation date", "As-of, activation and warning dates that expiries are compared with."),
}
GROUPS = {
    "investigators": ["pi", "subi"],
    "staff": [f"staff:{role.value}" for role in STAFF],
    "study": ["study"],
    "irb": ["irb"],
    "lab": ["lab"],
    "equipment": ["equipment"],
    "dates": ["dates"],
}
DOC_ALL = [d.value for d in DocType if d is not DocType.OTHER]
KIND_REL: dict[str, tuple[str, str, list[str]]] = {
    "study": ("study", "has", ["irb_letter"]),
    "protocol": ("study", "has", ["protocol"]),
    "protocol_signature": ("investigators", "signs", ["protocol_signature_page"]),
    "ib": ("study", "has", ["investigator_brochure"]),
    "approval": ("irb", "issues", ["irb_letter"]),
    "approval_set": ("irb", "issues", ["irb_letter"]),
    "latest_approval": ("irb", "issues", ["irb_letter"]),
    "consent": ("study", "has", ["consent_form"]),
    "consent_approval": ("irb", "approves", ["irb_letter", "consent_form"]),
    "irb_identity": ("irb", "named on", ["form_1572"]),
    "form": ("investigators", "signs", ["form_1572"]),
    "form_listing": ("investigators", "listed on", ["form_1572"]),
    "canonical_pi": ("investigators", "is named on", ["delegation_log"]),
    "pi_claim": (
        "investigators",
        "is named on",
        ["form_1572", "protocol_signature_page", "irb_letter", "delegation_log"],
    ),
    "investigator": ("investigators", "is on", ["delegation_log"]),
    "cv": ("investigators", "has", ["cv"]),
    "license": ("investigators", "holds", ["medical_license"]),
    "local_license": ("investigators", "holds", ["medical_license"]),
    "disclosure": ("investigators", "discloses", ["financial_disclosure"]),
    "delegation_log": ("study", "has", ["delegation_log"]),
    "delegate": ("staff", "is delegated on", ["delegation_log"]),
    "gcp": ("staff", "completed", ["gcp_certificate"]),
    "training": ("staff", "trained on", ["training_log"]),
    "training_history": ("staff", "trained on", ["training_log"]),
    "listed_lab": ("lab", "listed on", ["form_1572"]),
    "lab_candidate": ("lab", "appears on", ["lab_certificate", "lab_normal_ranges"]),
    "lab_certificate": ("lab", "holds", ["lab_certificate"]),
    "lab_normal_ranges": ("lab", "publishes", ["lab_normal_ranges"]),
    "required_equipment": ("equipment", "required by", ["protocol"]),
    "calibration": ("equipment", "calibrated by", ["equipment_calibration"]),
    "inventory": ("equipment", "listed in", ["equipment_inventory"]),
    "inventory_asset": ("equipment", "listed in", ["equipment_inventory"]),
    "dates": ("dates", "", []),
}
DOC_LABELS = {
    "form_1572": "FDA 1572",
    "cv": "CV",
    "gcp_certificate": "GCP certificate",
    "irb_letter": "IRB letter",
    "investigator_brochure": "Investigator's brochure",
}


def type_name(annotation: object) -> str:
    name = getattr(annotation, "__name__", None)
    if name and not getattr(annotation, "__args__", None):
        return name
    return re.sub(
        r"\b(?:typing|datetime|oracle\.documents)\.|<class '([^']+)'>", lambda m: m.group(1) or "", str(annotation)
    )


def doc_fields(doc_type: str) -> list[dict]:
    model = FACT_MODELS[DocType(doc_type)]
    return [
        {"name": name, "type": type_name(field.annotation), "description": field.description}
        for name, field in model.model_fields.items()
        if name != "doc_type"
    ]


def nodes_of(kind: str) -> tuple[list[str], list[str]]:
    group, _, docs = KIND_REL.get(kind, (None, "", []))
    return (GROUPS[group] if group else []), docs


def rule_edges(rule: Rule) -> tuple[dict[str, list[dict]], set[str]]:
    """Per document type, how the rule uses it, plus the entities it is about."""
    compared = {
        term.name
        for clause in rule.clauses
        if isinstance(clause, Compare)
        for term in (clause.left, clause.right)
        if isinstance(term, Var)
    }
    uses: dict[str, list[dict]] = {}
    entities: set[str] = set()
    for clause in rule.clauses:
        for inner in [clause] if isinstance(clause, Match) else clause.clauses if isinstance(clause, Absent) else []:
            if not isinstance(inner, Match):
                continue
            who, docs = nodes_of(inner.kind)
            entities.update(who)
            bound = [name for name, value in inner.fields.items() if isinstance(value, Var) and value.name in compared]
            how = "absent" if isinstance(clause, Absent) else "compares" if bound else "reads"
            for doc in docs:
                uses.setdefault(doc, []).append({"how": how, "fields": bound or list(inner.fields)})
    return uses, entities


def merge_uses(rows: list[dict]) -> dict:
    order = ["absent", "compares", "reads"]
    how = min((row["how"] for row in rows), key=order.index)
    return {"how": how, "fields": sorted({field for row in rows if row["how"] == how for field in row["fields"]})}


def profile_graph(profile_id: str) -> dict:
    profile = next(p for p in PROFILES.values() if p.id.value == profile_id)
    nodes: dict[str, dict] = {}
    edges: dict[tuple[str, str, str], dict] = {}

    def node(key: str, **data: object) -> None:
        nodes.setdefault(key, {"id": key, **data})

    def edge(source: str, target: str, kind: str, **data: object) -> None:
        edges.setdefault((source, target, kind), {"source": source, "target": target, "kind": kind, **data})

    rules = [render_rule(rule) for rule in profile.rules]
    for rule, rendered in zip(profile.rules, rules, strict=True):
        uses, subjects = rule_edges(rule)
        key = f"rule:{rule.check}"
        node(
            key,
            type="rule",
            label=rule.check,
            title=rendered["title"],
            tier=rendered["tier"],
            message=rendered["message"],
            source=rendered["source"],
            requires_ind=rule.requires_ind,
            clauses=rendered["clauses"],
            compares=[c["text"] for c in rendered["clauses"] if c["type"] == "compare"],
            evidence=rendered["evidence"],
        )
        for doc, rows in uses.items():
            edge(key, f"doc:{doc}", "checks", **merge_uses(rows))
        for entity in subjects:
            edge(key, f"entity:{entity}", "about")
        for clause in rule.clauses:
            for match in clause_matches((clause,)):
                who, docs = nodes_of(match.kind)
                verb = KIND_REL[match.kind][1] if match.kind in KIND_REL else ""
                for entity in who:
                    for doc in docs:
                        edge(f"entity:{entity}", f"doc:{doc}", "relates", verb=verb)
    ind_only = {key: all(nodes[s]["requires_ind"] for s in sources) for key, sources in doc_rules(edges).items()}
    for key, (label, description) in ENTITIES.items():
        if f"entity:{key}" in {e["target"] for e in edges.values()} | {e["source"] for e in edges.values()}:
            node(
                f"entity:{key}",
                type="entity",
                label=label,
                description=description,
                kinds=sorted(kind for kind, (group, _, _) in KIND_REL.items() if key in GROUPS[group]),
            )
    for doc in DOC_ALL:
        if f"doc:{doc}" in {e["target"] for e in edges.values()} | {e["source"] for e in edges.values()}:
            node(
                f"doc:{doc}",
                type="doc",
                label=DOC_LABELS.get(doc, doc.replace("_", " ").capitalize()),
                doc_type=doc,
                description=DESCRIPTIONS.get(DocType(doc)),
                kinds=sorted(kind for kind, (_, _, docs) in KIND_REL.items() if doc in docs),
                fields=doc_fields(doc),
                ind_only=ind_only.get(f"doc:{doc}", False),
            )
    return {"nodes": list(nodes.values()), "edges": list(edges.values())}


def doc_rules(edges: dict) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for source, target, kind in edges:
        if kind == "checks":
            found.setdefault(target, []).append(source)
    return found

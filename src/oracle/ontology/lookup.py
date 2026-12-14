"""Entity and requirement lookups for the agent, computed from the world model, the rules and one binder."""

import json
from collections.abc import Callable

from oracle.binder import lab_key, person_key, same_lab_name
from oracle.context import AuditContext
from oracle.definitions import CHECKS, OWNER, REQUIREMENTS, Requirement
from oracle.documents import DocType, Document
from oracle.generic_record import GenericRecord
from oracle.graph.catalog_requirements import SLOTS
from oracle.graph.concepts import DOC_LABELS, DUTIES, LABELS, PARTY_DOC_LABELS, instance
from oracle.graph.contract import Match, Record, Rule, Var
from oracle.graph.profiles import ProfileId
from oracle.graph.projection import asset, project
from oracle.graph.requirements import RULES, STUDY
from oracle.graph.trace import build_trace, jsonable
from oracle.ontology.render import audience, kind_checks

ENTITY_CLASSES = {"Person": None, "Lab": "Lab", "Asset": "Equipment", "Irb": "IRB"}
PARTY_DUTY = {"Lab": "laboratory", "Irb": "irb"}
STATUS_EDGES = {"violated_by", "satisfied_for"}
PAGE = 15
SMALL_FACTS = 1500


def matches(node: dict, name: str) -> bool:
    wanted = name.strip().lower()
    keys = {person_key(name), lab_key(name), asset(name).lower()} - {""}
    label = str(node["label"]).lower()
    own = {node["id"].split(":", 1)[-1].lower(), person_key(label), lab_key(label)}
    return bool(keys & own) or wanted == label or (len(wanted) > 3 and wanted in label)


def resolve(graph: dict, name: str) -> list[dict]:
    found = [n for n in graph["nodes"] if n["class"] in ENTITY_CLASSES and matches(n, name)]
    exact = [n for n in found if n["id"].split(":", 1)[-1] in {person_key(name), lab_key(name), asset(name)}]
    return exact or found


def entity_names(graph: dict) -> list[str]:
    return sorted(
        f"{n['label']} ({LABELS.get(n['class'], n['class'])})" for n in graph["nodes"] if n["class"] in ENTITY_CLASSES
    )


def applies(entry: Requirement, node: dict) -> bool:
    if node["class"] == "Person":
        roles = set(node["attrs"].get("roles", []))
        return not isinstance(entry.applies_to, str) and bool(roles & set(entry.applies_to))
    return entry.applies_to == ENTITY_CLASSES[node["class"]]


def about(record: Record, node: dict) -> bool:
    if record.fields.get("subject") == node["id"]:
        return True
    if node["class"] == "Person":
        names = (record.fields.get(k) for k in ("name", "person"))
        return any(person_key(str(v)) == node["id"].removeprefix("person:") for v in names if v)
    return False


def is_path(value: object) -> bool:
    values = value if isinstance(value, tuple) else (value,)
    return bool(values) and all(isinstance(v, str) and v.lower().endswith(".pdf") for v in values)


def sources(record: Record) -> list[str]:
    values = (v for v in record.fields.values() if is_path(v))
    return sorted({p for v in values for p in (v if isinstance(v, tuple) else (v,))})


def fact_text(record: Record) -> str:
    shown = {k: jsonable(v) for k, v in record.fields.items() if k != "subject" and not is_path(v)}
    return f"{record.kind}(" + ", ".join(f"{k}={v}" for k, v in shown.items()) + ")"


def gap(rule: Rule, subject: str, records: list[Record]) -> str | None:
    """Why a rule that did not fire could not judge the subject, or None if all its inputs were there.

    In a rule of matches only, a kind matched with no fixed value is a problem the projection records only when it
    exists, so its absence is a pass, not a missing input."""
    matches_only = all(isinstance(c, Match) for c in rule.clauses)
    for clause in (c for c in rule.clauses if isinstance(c, Match)):
        keys = [k for k, v in clause.fields.items() if rule.subject != STUDY and v == rule.subject]
        found = [r for r in records if r.kind == clause.kind and all(r.fields.get(k) == subject for k in keys)]
        if not found and matches_only and all(isinstance(v, Var) for v in clause.fields.values()):
            continue
        if not found:
            return f"not evaluated: no {clause.kind} record" + (" for this entity" if keys else "")
        needed = {k for k, v in clause.fields.items() if isinstance(v, Var)}
        complete = [r for r in found if needed <= r.fields.keys()]
        if not complete:
            missing = ", ".join(sorted(needed - found[0].fields.keys()))
            return f"not evaluated: {clause.kind} record lacks {missing}"
    return None


def status(check: str, subject: str, trace_rows: dict, records: list[Record], profile: str | None) -> str:
    row = trace_rows.get(check)
    if row is None:
        return f"not applicable under profile {profile}" if profile else "not evaluated: no profile selected"
    if not row["evaluated"]:
        return "not evaluated: deferred because the extraction was incomplete"
    rules = [r for r in RULES if r.check == check]
    study = all(r.subject == STUDY for r in rules)
    fired = {f["subject"] for f in row["firings"]}
    if (STUDY if study else subject) in fired:
        return "violated (study-level)" if study else "violated"
    gaps = [gap(r, subject, records) for r in rules]
    if None in gaps:
        return "passed (study-level)" if study else "passed"
    return gaps[0]


def statuses(node: dict, trace: dict, records: list[Record]) -> list[dict]:
    """Every check of the requirements that apply to the entity, plus any check that fired on it, with its status."""
    rows = {row["check"]: row for row in trace["rules"]}
    fired = {row["check"] for row in trace["rules"] if any(f["subject"] == node["id"] for f in row["firings"])}
    entries = [r for r in REQUIREMENTS if applies(r, node)]
    entries += [OWNER[c] for c in sorted(fired) if OWNER[c] not in entries]
    profile = trace["selection"]["profile"]
    return [
        {"check": c.id, "tier": c.tier.name, "status": status(c.id, node["id"], rows, records, profile)}
        for entry in entries
        for c in entry.checks
    ]


def connection(edge: dict, node_id: str, nodes: dict) -> dict:
    outgoing = edge["source"] == node_id
    other = nodes[edge["target"] if outgoing else edge["source"]]
    return {
        "relation": edge["rel"],
        "direction": "out" if outgoing else "in",
        "entity": other["label"],
        "class": LABELS.get(other["class"], other["class"]),
        **({"attrs": edge["attrs"]} if edge["attrs"] else {}),
        **({"evidence": edge["evidence"]} if edge["evidence"] else {}),
    }


def dependencies(records: list[Record], findings: list[dict]) -> list[dict]:
    """Each fact about the entity, the checks that read it, the findings it feeds and the requirements behind them."""
    reads = kind_checks()
    rows = []
    for record in records:
        checks = sorted(reads.get(record.kind, ()))
        if not checks:
            continue
        paths = set(sources(record))
        affected = [
            f"{f['check']} [{f['subject']}]: {f['message']}"
            for f in findings
            if f["check"] in checks
            and (f["subject"] in {record.fields.get("subject"), STUDY} or paths & set(f["evidence"]))
        ]
        rows.append(
            {
                "fact": fact_text(record),
                "source": sorted(paths),
                "checks": [f"{c} {CHECKS[c].tier.name}" for c in checks],
                "findings_affected": affected,
                "owners": sorted({f"{OWNER[c].id} [{audience(OWNER[c].applies_to)}]" for c in checks}),
            }
        )
    return rows


def no_gaps(document: Document) -> dict:
    return {}


def names_entity(node: dict, name: str) -> bool:
    own = node["id"].split(":", 1)[-1]
    if node["class"] == "Person":
        return person_key(name) == own
    return node["class"] in PARTY_DUTY and (lab_key(name) == own or same_lab_name(node["label"], name))


def named_in(node: dict, records: dict[str, GenericRecord]) -> list[dict]:
    """Documents with no dedicated type that name the entity, with the roles they give it and their labelled dates."""
    rows = []
    for path, record in sorted(records.items()):
        roles = sorted({role or "named" for name, role in record.names() if names_entity(node, name)})
        if not roles:
            continue
        rows.append(
            {
                "path": path,
                "title": record.title,
                "issuer": record.issuer,
                "document_date": record.document_date and record.document_date.isoformat(),
                "named_as": roles,
                "dates": [{"label": d.label, "date": d.date.isoformat()} for d in record.dates if d.date],
                "signatures": [s.model_dump(mode="json") for s in record.signatures],
            }
        )
    return rows


def documents_of(documents: list[Document], paths: set[str], gaps: Callable[[Document], dict] = no_gaps) -> list[dict]:
    rows = []
    for document in documents:
        if document.path not in paths:
            continue
        facts = {k: v for k, v in document.facts.model_dump(mode="json").items() if v not in (None, [], "")}
        small = len(json.dumps(facts)) <= SMALL_FACTS
        rows.append(
            {
                "path": document.path,
                "doc_type": facts.pop("doc_type"),
                **({"facts": facts} if small else {"facts": "large; use get_facts"}),
                **gaps(document),
            }
        )
    return rows


def inspect(
    documents: list[Document],
    ctx: AuditContext,
    choice: ProfileId,
    name: str,
    generic: dict[str, GenericRecord] | None = None,
    gaps: Callable[[Document], dict] = no_gaps,
) -> dict:
    """generic holds the records read from documents with no dedicated type; gaps flags a document's null core
    fields. Both add to the answer only when they have something to show."""
    trace = build_trace(documents, ctx, choice)
    graph = instance(documents, ctx, trace)
    found = resolve(graph, name)
    if len(found) != 1:
        what = "Several entities match" if found else f"No person, lab, IRB or equipment item matches {name!r}"
        options = [f"{n['label']} ({LABELS.get(n['class'], n['class'])})" for n in found] or entity_names(graph)
        return {"error": f"{what}; call again with one of these names", "entities": options}
    node = found[0]
    nodes = {n["id"]: n for n in graph["nodes"]}
    edges = [e for e in graph["edges"] if node["id"] in (e["source"], e["target"]) and e["rel"] not in STATUS_EDGES]
    projected = project(documents, ctx)
    records = [r for r in projected if about(r, node)]
    findings = trace["findings"]
    roles = node["attrs"].get("roles") or ([PARTY_DUTY[node["class"]]] if node["class"] in PARTY_DUTY else [])
    paths = {p for e in edges for p in e["evidence"]} | {p for r in records for p in sources(r)}
    paths |= {nodes[e["target"]]["attrs"].get("path") for e in edges if e["rel"] in {"holds", "signs"}}
    return {
        "entity": {"name": node["label"], "class": LABELS.get(node["class"], node["class"]), "id": node["id"]},
        "roles": roles,
        "duties": [d.duties for d in DUTIES if d.role in roles],
        "delegated_tasks": [
            {"task": nodes[e["target"]]["label"], **e["attrs"]} for e in edges if e["rel"] == "delegated"
        ],
        "connections": list(
            {
                json.dumps(c, sort_keys=True): c
                for e in edges
                if e["rel"] != "delegated"
                for c in [connection(e, node["id"], nodes)]
            }.values()
        ),
        "documents": documents_of(documents, paths, gaps),
        **({"named_in_other_documents": other} if (other := named_in(node, generic or {})) else {}),
        "findings": [
            {"check": f["check"], "tier": f["tier"], "message": f["message"], "documents": f["evidence"]}
            for f in findings
            if f["subject"] == node["id"]
        ],
        "obligations": statuses(node, trace, projected),
        "depends_on_its_facts": dependencies(records, findings),
    }


def requirement_row(entry: Requirement) -> dict:
    return {
        "id": entry.id,
        "group": entry.group,
        "applies_to": audience(entry.applies_to),
        "statement": entry.statement,
        "window": entry.window.text,
        "condition": entry.condition,
        "evidence": list(entry.evidence),
        "checks": [{"id": c.id, "tier": c.tier.name, "title": c.title} for c in entry.checks],
    }


def doc_label(query: str) -> str | None:
    labels = {kind.value: label for kind, label in (DOC_LABELS | PARTY_DOC_LABELS).items()}
    word = query.strip().lower().replace(" ", "_")
    if word in labels:
        return labels[word]
    if word in {k.value for k in DocType}:
        return word.replace("_", " ")
    return next((label for label in labels.values() if label.lower() == query.strip().lower()), None)


def role_ids(query: str) -> set[str]:
    word = query.strip().lower().replace(" ", "_")
    return {s.id for s in SLOTS if word == s.id or word == s.label.lower().replace(" ", "_")}


def select(query: str, roles_of: Callable[[str], list[str]] | None) -> tuple[str, list[Requirement]]:
    text = query.strip()
    if text in CHECKS:
        return "check", [OWNER[text]]
    if any(r.id == text for r in REQUIREMENTS):
        return "requirement", [r for r in REQUIREMENTS if r.id == text]
    if roles := role_ids(text):
        return f"role {', '.join(sorted(roles))}", [
            r for r in REQUIREMENTS if not isinstance(r.applies_to, str) and roles & set(r.applies_to)
        ]
    if label := doc_label(text):
        return f"document type {label}", [
            r for r in REQUIREMENTS if any(label.lower() in e.lower() for e in r.evidence)
        ]
    if roles_of and (roles := set(roles_of(text))):
        return f"person with roles {', '.join(sorted(roles))}", [
            r for r in REQUIREMENTS if not isinstance(r.applies_to, str) and roles & set(r.applies_to)
        ]
    word = text.lower()
    return "topic", [
        r
        for r in REQUIREMENTS
        if word in r.statement.lower() or word in r.group.lower() or word in r.id or word in str(r.applies_to).lower()
    ]


def person_roles(documents: list[Document], ctx: AuditContext, choice: ProfileId) -> Callable[[str], list[str]]:
    """Roles of the binder's people whose name matches, read from the binder only when a lookup needs them."""

    def roles_of(name: str) -> list[str]:
        graph = instance(documents, ctx, build_trace(documents, ctx, choice))
        found = [n for n in resolve(graph, name) if n["class"] == "Person"]
        return sorted({role for n in found for role in n["attrs"].get("roles", [])})

    return roles_of


def requirements(query: str, offset: int = 0, roles_of: Callable[[str], list[str]] | None = None) -> dict:
    matched, entries = select(query, roles_of)
    page = entries[offset : offset + PAGE]
    more = offset + len(page) < len(entries)
    return {
        "matched_as": matched,
        "total": len(entries),
        "requirements": [requirement_row(r) for r in page],
        "next_offset": offset + len(page) if more else None,
        **({} if entries else {"hint": "No match. Try a check id, document type, role, person name or topic word"}),
    }

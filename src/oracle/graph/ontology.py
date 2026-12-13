"""The ontology as data: what the projection produces, which rules read it, and how documents map to standard terms."""

from collections import defaultdict
from dataclasses import fields as dataclass_fields

from oracle.context import AuditContext
from oracle.documents import DocType, Document
from oracle.findings import CHECKS
from oracle.graph.contract import Absent, Clause, Compare, Match, Record, Rule, Var
from oracle.graph.profiles import PROFILES, TAXONOMY_SOURCE, TAXONOMY_VERSION, TMF_TERMS, requirement_source
from oracle.graph.projection import project
from oracle.graph.trace import jsonable


def term(value: object) -> str:
    if isinstance(value, Var):
        return f"?{value.name}"
    return str(jsonable(value)).lower() if isinstance(value, bool) else repr(jsonable(value))


def render_clause(clause: Clause) -> dict:
    if isinstance(clause, Match):
        fields = ", ".join(f"{name}={term(value)}" for name, value in clause.fields.items())
        return {"type": "match", "kind": clause.kind, "text": f"{clause.kind}({fields})"}
    if isinstance(clause, Compare):
        return {"type": "compare", "text": f"{term(clause.left)} {clause.operator} {term(clause.right)}"}
    return {"type": "absent", "text": "no match for", "clauses": [render_clause(inner) for inner in clause.clauses]}


def clause_matches(clauses: tuple[Clause, ...]):
    for clause in clauses:
        if isinstance(clause, Match):
            yield clause
        elif isinstance(clause, Absent):
            yield from clause_matches(clause.clauses)


def render_rule(rule: Rule) -> dict:
    extra = {
        field.name: jsonable(getattr(rule, field.name))
        for field in dataclass_fields(rule)
        if field.name not in {"check", "subject", "clauses", "evidence", "message", "blocks_on"}
    }
    spec = CHECKS[rule.check]
    return {
        "check": rule.check,
        "tier": spec.tier.name,
        "title": spec.title,
        "subject": term(rule.subject),
        "clauses": [render_clause(clause) for clause in rule.clauses],
        "evidence": [term(var) for var in rule.evidence],
        "requires_ind": rule.requires_ind,
        "message": rule.message or None,
        "blocks_on": term(rule.blocks_on) if rule.blocks_on else None,
        "source": requirement_source(rule.check),
        "reads": sorted({match.kind for match in clause_matches(rule.clauses)}),
        **extra,
    }


type Sample = list[tuple[list[Document], AuditContext]]


def record_kinds(records: list[Record], rules: tuple[Rule, ...]) -> list[dict]:
    """Kinds and fields come from projecting sample binders, plus whatever the rules match on."""
    seen: dict[str, dict[str, dict]] = defaultdict(dict)
    counts: dict[str, int] = defaultdict(int)
    for record in records:
        counts[record.kind] += 1
        for name, value in record.fields.items():
            entry = seen[record.kind].setdefault(name, {"types": set(), "count": 0, "example": jsonable(value)})
            entry["types"].add(type(value).__name__)
            entry["count"] += 1
    for rule in rules:
        for match in clause_matches(rule.clauses):
            seen[match.kind]
            for name in match.fields:
                seen[match.kind].setdefault(name, {"types": set(), "count": 0, "example": None})
    return [
        {
            "kind": kind,
            "reads": sorted({rule.check for rule in rules if kind in {m.kind for m in clause_matches(rule.clauses)}}),
            "fields": [
                {
                    "name": name,
                    "types": sorted(entry["types"]),
                    "optional": entry["count"] < counts[kind],
                    "example": entry["example"],
                    "used_by_rules": sorted(
                        {
                            rule.check
                            for rule in rules
                            for match in clause_matches(rule.clauses)
                            if match.kind == kind and name in match.fields
                        }
                    ),
                }
                for name, entry in sorted(fields.items())
            ],
        }
        for kind, fields in sorted(seen.items())
    ]


def document_terms() -> list[dict]:
    return [{"doc_type": kind.value, "tmf_terms": list(TMF_TERMS.get(kind, ()))} for kind in DocType]


def ontology(sample: Sample) -> dict:
    records = [record for documents, context in sample for record in project(documents, context)]
    return {
        "taxonomy": {"version": TAXONOMY_VERSION, "source": TAXONOMY_SOURCE},
        "document_types": document_terms(),
        "profiles": [
            {
                "id": profile.id.value,
                "version": profile.version,
                "description": profile.description,
                "under_ind": profile.under_ind,
                "records": record_kinds(records, profile.rules),
                "rules": [render_rule(rule) for rule in profile.rules],
            }
            for profile in PROFILES.values()
        ],
    }

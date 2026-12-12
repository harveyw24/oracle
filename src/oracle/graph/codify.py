"""Readable code for the declarative rules and the records they run over."""

import json
from datetime import date

from oracle.graph.contract import Absent, Compare, Match, Record, Rule, Scalar, Var


def term(value: Scalar | Var | None) -> str:
    if isinstance(value, Var):
        return f"?{value.name}"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, tuple):
        return "[" + ", ".join(term(v) for v in value) + "]"
    if isinstance(value, str):
        return json.dumps(value)
    return str(value)


def atom(kind: str, fields: dict) -> str:
    return f"{kind}(" + ", ".join(f"{name}: {term(v)}" for name, v in fields.items()) + ")"


def clause(c: Match | Compare | Absent, depth: int = 1) -> list[str]:
    pad = "  " * depth
    if isinstance(c, Match):
        return [pad + atom(c.kind, c.fields)]
    if isinstance(c, Compare):
        return [f"{pad}{term(c.left)} {c.operator} {term(c.right)}"]
    return [f"{pad}not {{", *(line for inner in c.clauses for line in clause(inner, depth + 1)), pad + "}"]


def rule_text(rule: Rule) -> str:
    head = f"violation {rule.check}({term(rule.subject)})"
    tail = [
        f"  evidence {', '.join(term(v) for v in rule.evidence)}" if rule.evidence else None,
        f"  blocks_on {term(rule.blocks_on)}" if rule.blocks_on else None,
        "  only_under_ind" if rule.requires_ind else None,
        f"  message {json.dumps(rule.message)}" if rule.message else None,
    ]
    return "\n".join([f"{head} :-", *(line for c in rule.clauses for line in clause(c)), *filter(None, tail)])


def record_text(record: Record) -> str:
    return atom(record.kind, record.fields)

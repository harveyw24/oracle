from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from operator import ge, gt, le, lt, ne
from typing import NamedTuple

from networkx import MultiDiGraph

from oracle.findings import CHECKS, Finding, rank
from oracle.graph.contract import Absent, Clause, Compare, Record, Rule, Scalar, Var

OPERATORS = {"<": lt, "<=": le, ">": gt, ">=": ge, "!=": ne}
type Binding = dict[Var, Scalar]


@dataclass(frozen=True)
class RecordNode:
    kind: str
    index: int


class ValueNode(NamedTuple):
    value_type: type[Scalar]
    value: Scalar


class PropertyGraph:
    def __init__(self, records: Iterable[Record]) -> None:
        self.network = MultiDiGraph()
        self.by_kind: dict[str, list[RecordNode]] = defaultdict(list)
        for index, record in enumerate(records):
            node = RecordNode(record.kind, index)
            self.network.add_node(node)
            self.by_kind[node.kind].append(node)
            for predicate, value in record.fields.items():
                self.network.add_edge(node, ValueNode(type(value), value), predicate=predicate)

    def bindings(self, clauses: Sequence[Clause], bound: Binding) -> Iterator[Binding]:
        if not clauses:
            yield bound
            return
        clause, *remaining = clauses
        for extension in self.extend(clause, bound):
            yield from self.bindings(remaining, extension)

    def extend(self, clause: Clause, bound: Binding) -> Iterator[Binding]:
        if isinstance(clause, Compare):
            if OPERATORS[clause.operator](resolve(clause.left, bound), resolve(clause.right, bound)):
                yield bound
            return
        if isinstance(clause, Absent):
            if next(self.bindings(clause.clauses, bound), None) is None:
                yield bound
            return
        for node in self.by_kind[clause.kind]:
            fields = {edge["predicate"]: target.value for _, target, edge in self.network.out_edges(node, data=True)}
            extension = bound.copy()
            for key, term in clause.fields.items():
                if key not in fields:
                    break
                value = fields[key]
                expected = extension.setdefault(term, value) if isinstance(term, Var) else term
                if type(expected) is not type(value) or expected != value:
                    break
            else:
                yield extension


def resolve(term: Scalar | Var, bound: Binding) -> Scalar:
    return bound[term] if isinstance(term, Var) else term


def evidence_paths(rule: Rule, bound: Binding) -> Iterator[str]:
    for var in rule.evidence:
        value = bound[var]
        if isinstance(value, tuple):
            yield from value
        else:
            assert isinstance(value, str)
            yield value


def rule_message(rule: Rule, bound: Binding) -> str:
    if not rule.message:
        return CHECKS[rule.check].title
    return rule.message.format_map({var.name: value for var, value in bound.items()})


def verify(records: list[Record], rules: Sequence[Rule]) -> list[Finding]:
    graph = PropertyGraph(records)
    findings: dict[tuple[str, str], Finding] = {}
    for rule in rules:
        for bound in graph.bindings(rule.clauses, {}):
            subject = str(resolve(rule.subject, bound))
            key = (rule.check, subject)
            evidence = set(evidence_paths(rule, bound))
            if key in findings:
                findings[key].evidence = sorted({*findings[key].evidence, *evidence})
                continue
            blocks_on = bound[rule.blocks_on] if rule.blocks_on is not None else None
            assert blocks_on is None or isinstance(blocks_on, date)
            findings[key] = Finding(
                check=rule.check,
                subject=subject,
                message=rule_message(rule, bound),
                evidence=sorted(evidence),
                blocks_on=blocks_on,
            )
    return rank(list(findings.values()))

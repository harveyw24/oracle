from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from datetime import date
from operator import ge, gt, le, lt, ne

from networkx import MultiDiGraph
from pydantic import BaseModel, ConfigDict

from prototypes.graph_bakeoff.contract import (
    Absent,
    Assertion,
    Clause,
    Compare,
    GraphFinding,
    Record,
    Rule,
    Scalar,
    Var,
    evidence_paths,
)

OPERATORS = {"<": lt, "<=": le, ">": gt, ">=": ge, "!=": ne}
type Binding = dict[Var, Scalar]


class RecordNode(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: str
    index: int


class ValueNode(BaseModel):
    model_config = ConfigDict(frozen=True)

    value: Scalar


class PropertyGraph:
    def __init__(self, records: Iterable[Record]) -> None:
        self.network = MultiDiGraph()
        self.by_kind: dict[str, list[RecordNode]] = defaultdict(list)
        for index, record in enumerate(records):
            node = RecordNode(kind=record.kind, index=index)
            self.network.add_node(node)
            self.by_kind[node.kind].append(node)
            for predicate, value in record.fields.items():
                self.network.add_edge(node, ValueNode(value=value), predicate=predicate)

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
                if isinstance(term, Var):
                    if extension.setdefault(term, value) != value:
                        break
                elif term != value:
                    break
            else:
                yield extension


def resolve(term: Scalar | Var, bound: Binding) -> Scalar:
    return bound[term] if isinstance(term, Var) else term


def verify(records: list[Record], rules: Sequence[Rule]) -> list[GraphFinding]:
    graph = PropertyGraph(records)
    findings: dict[tuple[str, str], set[str]] = defaultdict(set)
    for rule in rules:
        for bound in graph.bindings(rule.clauses, {}):
            key = (rule.check, str(resolve(rule.subject, bound)))
            findings[key].update(evidence_paths(*(str(bound[var]) for var in rule.evidence)))
    return [GraphFinding(check, subject, tuple(sorted(paths))) for (check, subject), paths in sorted(findings.items())]


def assertions_on(assertions: list[Assertion], subject: str, predicate: str, when: date) -> dict[str, tuple[str, ...]]:
    graph = MultiDiGraph()
    for claim in assertions:
        graph.add_edge(("entity", claim.subject), ("value", claim.value), assertion=claim)
    claims: dict[str, set[str]] = defaultdict(set)
    for _, _, edge in graph.out_edges([("entity", subject)], data=True):
        claim = edge["assertion"]
        if claim.predicate != predicate:
            continue
        if (claim.valid_from is None or claim.valid_from <= when) and (
            claim.valid_to is None or when <= claim.valid_to
        ):
            claims[claim.value].add(claim.document)
    return {value: tuple(sorted(documents)) for value, documents in sorted(claims.items())}

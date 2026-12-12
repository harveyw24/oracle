from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from itertools import count

from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace
from rdflib.namespace import RDF, SH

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
    fact,
)

ORACLE = Namespace("urn:oracle:bakeoff:")
ROOT = ORACLE["binder"]


def data_graph(records: list[Record]) -> Graph:
    graph = Graph()
    for record in records:
        node = BNode()
        graph.add((node, RDF.type, ORACLE[record.kind]))
        graph.add((node, ORACLE.binder, ROOT))
        for field, value in record.fields.items():
            graph.add((node, ORACLE[field], Literal(value)))
    return graph


def term(value: Scalar | Var) -> str:
    return f"?{value.name}" if isinstance(value, Var) else Literal(value).n3()


def compile_constraint(rule: Rule) -> str:
    nodes = count()

    def compile_clause(clause: Clause) -> str:
        if isinstance(clause, Absent):
            inner = "\n".join(map(compile_clause, clause.clauses))
            return f"FILTER NOT EXISTS {{ {inner} }}"
        if isinstance(clause, Compare):
            return f"FILTER ({term(clause.left)} {clause.operator} {term(clause.right)})"
        node = f"?record{next(nodes)}"
        return "\n".join(
            [
                f"{node} a <{ORACLE[clause.kind]}> ; <{ORACLE.binder}> $this .",
                *(f"{node} <{ORACLE[field]}> {term(value)} ." for field, value in clause.fields.items()),
            ]
        )

    patterns = "\n".join(map(compile_clause, rule.clauses))
    paths = ', "\\n", '.join(f"STR({term(path)})" for path in rule.evidence)
    message = f'CONCAT("", {paths})' if paths else '""'
    return f"""
        SELECT $this ({term(rule.subject)} AS ?value) ({message} AS ?message)
        WHERE {{ {patterns} }}
    """


def shape_graph(rules: Sequence[Rule]) -> Graph:
    shapes = Graph()
    for rule in rules:
        shape = ORACLE[rule.check]
        constraint = BNode()
        shapes.add((shape, RDF.type, SH.NodeShape))
        shapes.add((shape, SH.targetNode, ROOT))
        shapes.add((shape, SH.sparql, constraint))
        shapes.add((constraint, SH.message, Literal("{?message}")))
        shapes.add((constraint, SH.select, Literal(compile_constraint(rule))))
    return shapes


def verify(records: list[Record], rules: Sequence[Rule]) -> list[GraphFinding]:
    _, report, details = validate(data_graph(records), shacl_graph=shape_graph(rules))
    if not isinstance(report, Graph):
        raise ValueError(details)
    result = []
    for violation in report.subjects(RDF.type, SH.ValidationResult):
        shape = report.value(violation, SH.sourceShape)
        value = report.value(violation, SH.value)
        message = report.value(violation, SH.resultMessage)
        result.append(
            GraphFinding(str(shape).removeprefix(str(ORACLE)), str(value), evidence_paths(str(message or "")))
        )
    return result


def assertions_on(assertions: list[Assertion], subject: str, predicate: str, when: date) -> dict[str, tuple[str, ...]]:
    graph = data_graph(
        [
            fact(
                "assertion",
                subject=c.subject,
                predicate=c.predicate,
                value=c.value,
                path=c.document,
                start=c.valid_from,
                end=c.valid_to,
            )
            for c in assertions
        ]
    )
    claims: dict[str, set[str]] = defaultdict(set)
    for value, path in graph.query(
        """
        SELECT ?value ?path WHERE {
            ?claim a o:assertion ; o:subject ?subject ; o:predicate ?predicate ; o:value ?value ; o:path ?path .
            OPTIONAL { ?claim o:start ?start }
            OPTIONAL { ?claim o:end ?end }
            FILTER ((!BOUND(?start) || ?start <= ?when) && (!BOUND(?end) || ?when <= ?end))
        }
        """,
        initNs={"o": ORACLE},
        initBindings={"subject": Literal(subject), "predicate": Literal(predicate), "when": Literal(when)},
    ):
        claims[str(value)].add(str(path))
    return {value: tuple(sorted(documents)) for value, documents in sorted(claims.items())}

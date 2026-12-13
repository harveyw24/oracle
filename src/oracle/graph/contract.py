from dataclasses import dataclass
from datetime import date
from typing import Literal

from oracle.definitions import requires_ind

type Paths = tuple[str, ...]
type Scalar = str | bool | int | date | Paths


@dataclass(frozen=True)
class Record:
    kind: str
    fields: dict[str, Scalar]


def fact(kind: str, **fields: Scalar | None) -> Record:
    return Record(kind, {name: value for name, value in fields.items() if value is not None})


@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Match:
    kind: str
    fields: dict[str, Scalar | Var]


@dataclass(frozen=True)
class Compare:
    operator: Literal["<", "<=", ">", ">=", "!="]
    left: Scalar | Var
    right: Scalar | Var


@dataclass(frozen=True)
class Absent:
    clauses: tuple[Match | Compare, ...]


type Clause = Match | Compare | Absent


@dataclass(frozen=True)
class Rule:
    check: str
    subject: str | Var
    clauses: tuple[Clause, ...]
    evidence: tuple[Var, ...] = ()
    message: str = ""
    blocks_on: Var | None = None

    @property
    def requires_ind(self) -> bool:
        return requires_ind(self.check)


def match(kind: str, **fields: Scalar | Var) -> Match:
    return Match(kind, fields)


def absent(*clauses: Match | Compare) -> Absent:
    return Absent(clauses)

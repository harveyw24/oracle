from dataclasses import dataclass
from datetime import date

FAMILIES = {
    "IRB coverage": ("irb.",),
    "Investigator statement": ("form1572.", "pi.identity_mismatch"),
    "Credential validity": (
        "license.expired",
        "license.expiring_soon",
        "lab.certificate_",
        "equipment.calibration_",
        "training.gcp_expired",
        "training.gcp_expiring_soon",
    ),
    "Delegation and training": (
        "delegation.",
        "training.protocol_",
        "training.after_delegation_start",
        "training.gcp_missing",
    ),
    "Investigator qualification": ("cv.", "license.missing", "license.state_mismatch", "financial_disclosure."),
}


@dataclass(frozen=True, order=True)
class GraphFinding:
    check: str
    subject: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class Assertion:
    subject: str
    predicate: str
    value: str
    document: str
    valid_from: date | None = None
    valid_to: date | None = None


def family_for(check: str) -> str | None:
    return next((family for family, prefixes in FAMILIES.items() if check.startswith(prefixes)), None)


def in_scope(check: str, *, include_inventory: bool = False) -> bool:
    return family_for(check) is not None or (include_inventory and check == "equipment.id_mismatch")


type Scalar = str | bool | date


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
    operator: str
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


def match(kind: str, **fields: Scalar | Var) -> Match:
    return Match(kind, fields)


def absent(*clauses: Match | Compare) -> Absent:
    return Absent(clauses)


def evidence_paths(*parts: str) -> tuple[str, ...]:
    return tuple(sorted({path for part in parts for path in part.splitlines() if path}))

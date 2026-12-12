"""The binder as a resolved world: documents indexed by type, people, labs and equipment."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from functools import cached_property

from pydantic import BaseModel

from oracle.documents import (
    TASKS,
    Address,
    DelegationEntry,
    DelegationLog,
    Document,
    Form1572,
    IrbLetter,
    LabCertificate,
    NamedSite,
    Protocol,
    ProtocolSignaturePage,
    Role,
)

_CREDENTIALS = {
    "dr",
    "md",
    "do",
    "phd",
    "rn",
    "bsn",
    "msn",
    "np",
    "pa",
    "pac",
    "pharmd",
    "rph",
    "ccrc",
    "ccrp",
    "mph",
    "ms",
    "ma",
    "mba",
    "bs",
    "ba",
    "facp",
    "jr",
    "sr",
    "ii",
    "iii",
    "mt",
    "mls",
    "ascp",
    "cls",
}
_LAB_NOISE = {
    "inc",
    "llc",
    "corp",
    "corporation",
    "co",
    "the",
    "of",
    "and",
    "laboratory",
    "laboratories",
    "lab",
    "labs",
}


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", text.lower().replace(".", "")) if t]


def person_key(name: str) -> str:
    if "," in name:
        head, tail = name.split(",", 1)
        tail_tokens = [t for t in _tokens(tail) if t not in _CREDENTIALS]
        if tail_tokens and len(_tokens(head)) == 1:
            name = f"{tail} {head}"
        else:
            name = head
    tokens = [t for t in _tokens(name) if t not in _CREDENTIALS and len(t) > 1]
    if not tokens:
        return ""
    return f"{tokens[0]}-{tokens[-1]}" if len(tokens) > 1 else tokens[0]


def lab_key(name: str) -> str:
    return "-".join(t for t in _tokens(name) if t not in _LAB_NOISE)


def same_lab_name(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    ta, tb = set(lab_key(a).split("-")), set(lab_key(b).split("-"))
    return len(ta & tb) / max(1, min(len(ta), len(tb))) >= 0.6


def same_address(a: Address | None, b: Address | None) -> bool:
    if not a or not b or not a.line or not b.line:
        return False
    number = lambda addr: next(iter(re.findall(r"\d+", addr.line or "")), None)
    zip5 = lambda addr: (addr.zip or "")[:5]
    return number(a) == number(b) and zip5(a) == zip5(b)


TASK_CODES = {_name: code for code, _name in TASKS.items()}


def task_code(raw: str) -> str:
    """Logs print a code with a legend; models sometimes return the legend text instead."""
    text = raw.strip()
    if named := next((code for name, code in TASK_CODES.items() if name.lower() == text.lower()), None):
        return named
    head = text.split(maxsplit=1)[0].rstrip(".:)-").upper() if text else ""
    return head if head in TASKS else text


def version_key(version: str | None) -> tuple[int, ...]:
    """'Version 2.0 (Amendment 1)' -> (2, 0): only the first dotted number is the version."""
    match = re.search(r"\d+(?:\.\d+)*", version or "")
    return tuple(int(n) for n in match.group().split(".")) if match else ()


def same_version(a: str | None, b: str | None) -> bool:
    ka, kb = version_key(a), version_key(b)
    strip = lambda k: k[: max((i + 1 for i, n in enumerate(k) if n), default=0)]
    return bool(ka) and strip(ka) == strip(kb)


@dataclass(frozen=True)
class Person:
    key: str
    name: str
    roles: frozenset[Role]

    @property
    def subject(self) -> str:
        return f"person:{self.key}"


@dataclass
class Binder:
    documents: list[Document]

    def of[T: BaseModel](self, model: type[T]) -> list[tuple[Document, T]]:
        return [(d, d.facts) for d in self.documents if isinstance(d.facts, model)]

    def first[T: BaseModel](self, model: type[T]) -> tuple[Document, T] | None:
        found = self.of(model)
        return found[0] if found else None

    def paths[T: BaseModel](self, model: type[T], keep=lambda facts: True) -> list[str]:
        return [d.path for d, f in self.of(model) if keep(f)]

    @cached_property
    def protocol(self) -> tuple[Document, Protocol] | None:
        protocols = self.of(Protocol)
        return max(protocols, key=lambda pair: version_key(pair[1].version), default=None)

    @property
    def current_protocol_version(self) -> str | None:
        return self.protocol[1].version if self.protocol else None

    @cached_property
    def under_ind(self) -> bool:
        if self.protocol:
            return bool(self.protocol[1].ind_number)
        return bool(self.of(Form1572))

    @cached_property
    def form_1572(self) -> tuple[Document, Form1572] | None:
        """The operative 1572: the latest signed one; an unsigned draft only when none is signed."""
        forms = self.of(Form1572)
        signed = [(d, f) for d, f in forms if f.signature and f.signature.signed and f.signature.signed_date]
        if signed:
            return max(signed, key=lambda pair: pair[1].signature.signed_date)
        return forms[0] if forms else None

    @cached_property
    def delegation_log(self) -> tuple[Document, DelegationLog] | None:
        return self.first(DelegationLog)

    @cached_property
    def pi_claims(self) -> list[tuple[str, str]]:
        """(document path, PI name) for every record that names the principal investigator."""
        claims = []
        if self.form_1572:
            claims.append((self.form_1572[0].path, self.form_1572[1].investigator_name))
        if self.delegation_log:
            claims.append((self.delegation_log[0].path, self.delegation_log[1].principal_investigator))
        claims += [(d.path, f.investigator_name) for d, f in self.of(ProtocolSignaturePage)]
        claims += [(d.path, f.investigator_name) for d, f in self.of(IrbLetter)]
        return [(path, name) for path, name in claims if name and person_key(name)]

    @cached_property
    def pi_name(self) -> str | None:
        """The PI most records agree on; ties go to the earliest claim (Form 1572 first)."""
        if not self.pi_claims:
            return None
        votes = Counter(person_key(name) for _, name in self.pi_claims)
        winner = max(votes, key=lambda key: votes[key])
        return next(name for _, name in self.pi_claims if person_key(name) == winner)

    @cached_property
    def site(self) -> NamedSite | None:
        if self.form_1572 and self.form_1572[1].facility:
            return self.form_1572[1].facility
        return self.delegation_log[1].site if self.delegation_log else None

    @property
    def site_state(self) -> str | None:
        return self.site.address.state if self.site and self.site.address else None

    @cached_property
    def labs(self) -> list[tuple[str, NamedSite]]:
        if self.form_1572:
            doc, form = self.form_1572
            return [(doc.path, lab) for lab in form.laboratories if lab.name]
        # Without a 1572 the study's labs are the protocol's central lab and the labs whose certificates are filed.
        labs: dict[str, tuple[str, NamedSite]] = {}
        if self.protocol and (central := self.protocol[1].central_laboratory):
            labs[lab_key(central)] = (self.protocol[0].path, NamedSite(name=central))
        for doc, cert in self.of(LabCertificate):
            if cert.laboratory and cert.laboratory.name:
                labs.setdefault(lab_key(cert.laboratory.name), (doc.path, NamedSite(name=cert.laboratory.name)))
        return list(labs.values())

    def delegated(self, on: date) -> list[DelegationEntry]:
        if not self.delegation_log:
            return []
        return [
            e.model_copy(update={"tasks": [task_code(t) for t in e.tasks]})
            for e in self.delegation_log[1].entries
            if e.name and (e.end_date is None or e.end_date >= on)
        ]

    @cached_property
    def investigators(self) -> list[Person]:
        named: dict[str, tuple[str, set[Role]]] = {}

        def add(name: str | None, role: Role) -> None:
            if name and (key := person_key(name)):
                named.setdefault(key, (name, set()))[1].add(role)

        add(self.pi_name, Role.PRINCIPAL_INVESTIGATOR)
        if self.form_1572:
            for name in self.form_1572[1].sub_investigators:
                add(name, Role.SUB_INVESTIGATOR)
        for entry in self.delegation_log[1].entries if self.delegation_log else []:
            if entry.role == Role.SUB_INVESTIGATOR:
                add(entry.name, entry.role)
        return [Person(key, name, frozenset(roles)) for key, (name, roles) in named.items()]

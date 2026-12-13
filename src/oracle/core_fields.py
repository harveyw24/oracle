"""The fields of each document type that the checks read, found by projecting probe documents and recording every
field the projection touches. Every projected record kind is read by some rule, so a field read here feeds a check."""

import types
import typing
from datetime import date
from enum import Enum
from functools import cache

from pydantic import BaseModel

from oracle.context import AuditContext
from oracle.documents import FACT_MODELS, DocType, Document
from oracle.graph.projection import project

GAP_NOTE = (
    "The checks read these fields and extraction found no value. Re-read the page: either a misread or a real gap."
)
PROBE_NAME = "Alex Smith 1"
PROBE_CONTEXT = AuditContext(as_of=date(2026, 1, 1), activation_date=date(2026, 2, 1))
# Dates before and after the audit, with every flag true and then false, reach the branches that read a field only
# once an earlier value allows it (an ended delegation, an unsigned page).
PROBES = [(day, flag) for day in (date(2025, 1, 1), date(2027, 1, 1)) for flag in (True, False)]


def _traced(model: type[BaseModel], reads: set[str], prefix: str) -> type[BaseModel]:
    class Traced(model):
        def __getattribute__(self, name: str):
            if name in model.model_fields and name != "doc_type":
                reads.add(prefix + name)
            return super().__getattribute__(name)

    return Traced


def _value(annotation, reads: set[str], prefix: str, day: date, flag: bool):
    args = [a for a in typing.get_args(annotation) if a is not type(None)]
    origin = typing.get_origin(annotation)
    if origin in (typing.Union, types.UnionType):
        return _value(args[0], reads, prefix, day, flag)
    if origin is list:
        return [_value(args[0], reads, prefix, day, flag)]
    if origin is typing.Literal:
        return args[0]
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return _probe(annotation, reads, prefix, day, flag)
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return next(iter(annotation))
    return {date: day, bool: flag, int: 12}.get(annotation, PROBE_NAME)


def _probe(model: type[BaseModel], reads: set[str], prefix: str, day: date, flag: bool) -> BaseModel:
    values = {
        name: _value(field.annotation, reads, f"{prefix}{name}.", day, flag)
        for name, field in model.model_fields.items()
        if name != "doc_type"
    }
    return _traced(model, reads, prefix).model_construct(**values)


@cache
def core_fields() -> dict[DocType, frozenset[str]]:
    """Dotted field paths per document type; a list's item fields are named through the list (entries.start_date)."""
    reads: dict[DocType, set[str]] = {kind: set() for kind in FACT_MODELS}
    for day, flag in PROBES:
        documents = [
            Document.model_construct(path=f"{kind.value}.pdf", facts=_probe(model, reads[kind], "", day, flag))
            for kind, model in FACT_MODELS.items()
        ]
        project(documents, PROBE_CONTEXT)
    return {kind: frozenset(paths) for kind, paths in reads.items()}


def core_gaps(document: Document) -> list[str]:
    """Core fields the document holds as null, as correct_fact paths (entries.2.start_date). An empty list is not a
    gap, and a null object hides the fields inside it."""
    found: list[str] = []

    def walk(value, parts: list[str], at: str) -> None:
        if value is None:
            if at not in found:
                found.append(at)
            return
        if not parts:
            return
        if isinstance(value, list):
            for index, item in enumerate(value):
                walk(item, parts, f"{at}.{index}")
            return
        name = parts[0]
        walk(getattr(value, name), parts[1:], f"{at}.{name}" if at else name)

    for path in sorted(core_fields()[document.facts.doc_type]):
        walk(document.facts, path.split("."), "")
    return found

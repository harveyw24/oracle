"""World invariants: a generated binder must tell a possible story, whatever defects it carries."""

from collections.abc import Iterator
from datetime import date

from pydantic import BaseModel

from oracle.binder import same_version
from oracle.documents import ConsentForm, Document, IrbDetermination, IrbLetter, Protocol, TrainingLog

FUTURE_FIELDS = {"expiration_date", "next_due_date", "end_date"}
INTERVALS = [
    ("effective_date", "expiration_date"),
    ("issue_date", "expiration_date"),
    ("completion_date", "expiration_date"),
    ("approval_date", "expiration_date"),
    ("calibration_date", "next_due_date"),
    ("start_date", "end_date"),
]


def dated_fields(value: BaseModel, prefix: str = "") -> Iterator[tuple[str, str, date]]:
    for name in type(value).model_fields:
        field = getattr(value, name)
        if isinstance(field, date):
            yield f"{prefix}{name}", name, field
        elif isinstance(field, BaseModel):
            yield from dated_fields(field, f"{prefix}{name}.")
        elif isinstance(field, list):
            for index, item in enumerate(field):
                if isinstance(item, BaseModel):
                    yield from dated_fields(item, f"{prefix}{name}[{index}].")


def records(value: BaseModel) -> Iterator[BaseModel]:
    yield value
    for name in type(value).model_fields:
        field = getattr(value, name)
        if isinstance(field, BaseModel):
            yield from records(field)
        elif isinstance(field, list):
            for item in field:
                if isinstance(item, BaseModel):
                    yield from records(item)


def violations(documents: list[Document], as_of: date) -> list[str]:
    found = []
    for doc in documents:
        for path, name, day in dated_fields(doc.facts):
            if day > as_of and name not in FUTURE_FIELDS:
                found.append(f"{doc.path}: {path} {day} is after the audit date {as_of}")
        for record in records(doc.facts):
            for start, end in INTERVALS:
                first, last = getattr(record, start, None), getattr(record, end, None)
                if isinstance(first, date) and isinstance(last, date) and last < first:
                    found.append(f"{doc.path}: {end} {last} precedes {start} {first}")

    issued = {
        **{("protocol", f.version): f.version_date for f in _facts(documents, Protocol)},
        **{("consent", f.version): f.version_date for f in _facts(documents, ConsentForm)},
    }

    def before_issue(kind: str, version: str | None, day: date | None) -> date | None:
        issue = next((d for (k, v), d in issued.items() if k == kind and same_version(v, version)), None)
        return issue if issue and day and day < issue else None

    for doc in documents:
        f = doc.facts
        if isinstance(f, IrbLetter) and f.determination == IrbDetermination.APPROVED:
            for kind, version in [("protocol", f.approved_protocol_version)] + [
                ("consent", v) for v in f.approved_consent_versions
            ]:
                if issue := before_issue(kind, version, f.approval_date):
                    found.append(
                        f"{doc.path}: approves {kind} {version} on {f.approval_date}, before it was issued {issue}"
                    )
        if isinstance(f, ConsentForm) and f.irb_approval_stamp_date:
            if issue := before_issue("consent", f.version, f.irb_approval_stamp_date):
                found.append(f"{doc.path}: approval stamp {f.irb_approval_stamp_date} precedes version date {issue}")
            if not any(
                letter.approval_date == f.irb_approval_stamp_date
                and any(same_version(f.version, v) for v in letter.approved_consent_versions)
                for letter in _facts(documents, IrbLetter)
                if letter.determination == IrbDetermination.APPROVED
            ):
                found.append(f"{doc.path}: approval stamp {f.irb_approval_stamp_date} matches no IRB approval of it")
        if isinstance(f, TrainingLog):
            for row in f.entries:
                if issue := before_issue("protocol", row.protocol_version, row.training_date):
                    found.append(
                        f"{doc.path}: {row.name} trained on protocol {row.protocol_version} "
                        f"on {row.training_date}, before it was issued {issue}"
                    )
    return found


def _facts[T: BaseModel](documents: list[Document], model: type[T]) -> list[T]:
    return [d.facts for d in documents if isinstance(d.facts, model)]

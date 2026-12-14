"""The binder as a resolved world: documents indexed by type, people, labs and equipment."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property

from pydantic import BaseModel

from oracle.context import months_before
from oracle.documents import (
    INVESTIGATOR_ROLES,
    INVESTIGATOR_TASKS,
    START_UP_RECORDS,
    SYSTEM_TASKS,
    TASKS,
    ActivityLog,
    Address,
    Advertisement,
    Agreement,
    ConsentForm,
    CurriculumVitae,
    DelegationEntry,
    DelegationLog,
    DelegationTaskMatrix,
    DeviationEntry,
    DeviationLog,
    Document,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    InvestigatorBrochure,
    IpAccountabilityLog,
    IrbCorrespondenceLog,
    IrbDetermination,
    IrbLetter,
    IrbMember,
    IrbReview,
    IrbRoster,
    IrbSubmission,
    LabCertificate,
    MedicalLicense,
    NamedSite,
    Other,
    Protocol,
    ProtocolSignaturePage,
    Role,
    ShipmentRecord,
    Signature,
    TaskCredential,
    TrainingEntry,
    TrainingLog,
)
from oracle.sponsor import CredentialRequirement, DeviationWindow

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


_SITE_NOISE = {"inc", "llc", "the", "of", "and", "at"}


def same_site_name(a: str | None, b: str | None) -> bool:
    """Two spellings of one site: equal word sets, one containing the other, or nearly all words shared."""
    if not a or not b:
        return False
    ta, tb = set(_tokens(a)) - _SITE_NOISE, set(_tokens(b)) - _SITE_NOISE
    return bool(ta and tb) and (ta <= tb or tb <= ta or len(ta & tb) / len(ta | tb) >= 0.8)


def protocol_key(number: str | None) -> str:
    """Protocol numbers print as 'ABC-123-01' or 'ABC-123-01: Study title'; only the code identifies the protocol."""
    return re.sub(r"\s+", "", (number or "").split(":")[0]).casefold()


def _edit_distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (ca != cb))
    return row[-1]


def names_conflict(known: str, claimed: str) -> bool:
    """The same person recorded wrongly: one surname with a different given name, or one given name with a
    surname a letter or two off. Formatting differences (initials, credentials, case, order) share a person_key."""
    a, b = person_key(known), person_key(claimed)
    if not a or not b or a == b or "-" not in a or "-" not in b:
        return False
    (first_a, last_a), (first_b, last_b) = a.split("-"), b.split("-")
    if last_a == last_b:
        return first_a[0] == first_b[0]
    return first_a == first_b and _edit_distance(last_a, last_b) <= 2


def version_text(raw: str | None) -> str:
    return ".".join(map(str, version_key(raw))) or "unversioned"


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


BLINDED = re.compile(r"\b(?:single|double|triple)[- ]blind|\bblinded\b|\bmasked\b", re.IGNORECASE)
MIN_IRB_MEMBERS = 5


def roster_gaps(members: list[IrbMember]) -> list[str]:
    """What 21 CFR 56.107(a), (c) and (d) require of a board that its roster does not show."""
    voting = [m for m in members if m.voting is not False]
    gaps = []
    if len(voting) < MIN_IRB_MEMBERS:
        gaps.append(f"{len(voting)} voting members, fewer than {MIN_IRB_MEMBERS}")
    if not any(m.scientific is True for m in voting):
        gaps.append("no scientific member")
    if not any(m.scientific is False for m in voting):
        gaps.append("no nonscientific member")
    if not any(m.affiliated is False for m in voting):
        gaps.append("no member unaffiliated with the institution")
    return gaps


def normalize_signature(signature: Signature | None) -> Signature | None:
    """A name with a date in the signature field is a signature; a blank line carries neither."""
    if signature and not signature.signed and signature.signer and signature.signed_date:
        return signature.model_copy(update={"signed": True})
    return signature


def normalize_document(document: Document) -> Document:
    """A delegation log with no entries is no delegation log; every signature field gets normalize_signature."""
    facts = document.facts
    if isinstance(facts, DelegationLog) and not facts.entries:
        return Document(path=document.path, facts=Other())
    if isinstance(facts, DelegationTaskMatrix):
        return Document(path=document.path, facts=_investigators_together(facts))
    if isinstance(facts, ConsentForm) and facts.language and facts.component in (None, "main"):
        if not facts.language.strip().lower().startswith("en"):
            return Document(path=document.path, facts=facts.model_copy(update={"component": "translation"}))
    updates = {
        name: normalize_signature(getattr(facts, name))
        for name, field in type(facts).model_fields.items()
        if field.annotation in (Signature | None, Signature)
    }
    return Document(path=document.path, facts=facts.model_copy(update=updates)) if updates else document


def _investigators_together(matrix: DelegationTaskMatrix) -> DelegationTaskMatrix:
    """A matrix that names investigators means the PI and sub-investigators alike; models often list one of them."""
    tasks = [
        t.model_copy(update={"roles": sorted({*t.roles, *INVESTIGATOR_ROLES})})
        if INVESTIGATOR_ROLES & set(t.roles)
        else t
        for t in matrix.tasks
    ]
    return matrix.model_copy(update={"tasks": tasks})


def sponsor_task_roles(matrices: list[DelegationTaskMatrix]) -> dict[str, frozenset[Role]]:
    """Task code to the roles a sponsor matrix allows. Two matrices that differ allow the union, so neither is
    stricter than what the binder shows."""
    allowed: dict[str, set[Role]] = {}
    for matrix in matrices:
        for task in matrix.tasks:
            code = (task.code or "").strip().rstrip(".:)").upper()
            if code and task.roles and not task.any_role:
                allowed.setdefault(code, set()).update(task.roles)
    return {code: frozenset(roles) for code, roles in allowed.items()}


def tasks_outside_sponsor_matrix(entry: DelegationEntry, allowed: dict[str, frozenset[Role]]) -> list[str]:
    """Codes the entry holds that the sponsor matrix gives to other roles, leaving out the investigator-only tasks
    that delegation.task_outside_role already reports."""
    if entry.role in (None, Role.OTHER):
        return []
    reported = INVESTIGATOR_TASKS if entry.role not in INVESTIGATOR_ROLES else set()
    held = {t.strip().upper() for t in entry.tasks}
    return sorted(code for code in held - reported if code in allowed and entry.role not in allowed[code])


@dataclass(frozen=True)
class LedgerBreak:
    on: date | None
    recorded: int
    expected: int


def ledger_break(log: IpAccountabilityLog) -> LedgerBreak | None:
    """The first row whose printed balance is not the previous balance plus units in minus units out."""
    balance: int | None = None
    for row in log.entries:
        if row.quantity_in is None and row.quantity_out is None:
            balance = row.balance if row.balance is not None else balance
            continue
        expected = (balance or 0) + (row.quantity_in or 0) - (row.quantity_out or 0)
        if row.balance is not None and row.balance != expected:
            return LedgerBreak(row.entry_date, row.balance, expected)
        balance = expected if row.balance is None else row.balance
    return None


RECEIVED = re.compile(r"receiv", re.IGNORECASE)


def receipt_gap(log: IpAccountabilityLog, shipments: list[ShipmentRecord]) -> tuple[int, int] | None:
    """Units the ledger records as received against units on the investigational product shipment receipts, when
    both are known and differ. Receipt lines count only for lots the ledger names, if it names any."""
    rows = [r for r in log.entries if r.quantity_in]
    received_rows = [r for r in rows if r.transaction and RECEIVED.search(r.transaction)] or rows
    recorded = sum(r.quantity_in or 0 for r in received_rows)
    lots = {r.lot.strip().upper() for r in log.entries if r.lot}
    lines = [line for s in shipments if s.kind == "investigational_product" for line in s.lines if line.quantity]
    if lots and any(line.lot and line.lot.strip().upper() in lots for line in lines):
        lines = [line for line in lines if line.lot and line.lot.strip().upper() in lots]
    shipped = sum(line.quantity or 0 for line in lines)
    return (recorded, shipped) if recorded and shipped and recorded != shipped else None


def add_working_days(start: date, days: int) -> date:
    """The date `days` Monday-to-Friday days after start. Holidays are not modeled."""
    day = start
    while days > 0:
        day += timedelta(days=1)
        days -= day.weekday() < 5
    return day


@dataclass(frozen=True)
class LateDeviation:
    reference: str
    description: str | None
    starts: date
    due: date
    submission: str | None
    submitted: date | None

    @property
    def message(self) -> str:
        what = f"{self.reference}" + (f" ({self.description})" if self.description else "")
        if self.submitted:
            return (
                f"Major deviation {what} was reported to the IRB as {self.submission} on {self.submitted}, after the "
                f"sponsor's window ended on {self.due} (aware {self.starts})"
            )
        return (
            f"Major deviation {what} has no IRB submission, and the sponsor's window ended on {self.due} "
            f"(aware {self.starts})"
        )


def _ref(text: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (text or "").upper())


def _reports(entry: DeviationEntry, submission: IrbSubmission) -> bool:
    """A submission reports a deviation when the log names its reference, or its summary names the deviation's."""
    if _ref(entry.irb_reference) and _ref(entry.irb_reference) == _ref(submission.reference):
        return True
    if not (entry.reference and submission.summary):
        return False
    return bool(
        re.search(rf"(?<![A-Za-z0-9]){re.escape(entry.reference.strip())}(?![A-Za-z0-9])", submission.summary, re.I)
    )


def late_deviation_reports(
    logs: list[DeviationLog], correspondence: list[IrbCorrespondenceLog], window: DeviationWindow, as_of: date
) -> list[LateDeviation]:
    """Deviations of the window's category not reported to the IRB within the window. A report is late when its date is
    after the due date; a missing one counts once the due date has passed. A reference the IRB log does not list is
    not judged: the submission date is unknown."""
    submissions = [s for log in correspondence for s in log.entries]
    late = []
    for log in logs:
        for entry in log.entries:
            starts = entry.aware if window.from_awareness else entry.occurred
            if starts is None or window.category not in (entry.category or "").lower():
                continue
            due = add_working_days(starts, window.days) if window.working else starts + timedelta(days=window.days)
            reports = [s for s in submissions if _reports(entry, s) and s.submitted]
            dated = min(reports, key=lambda s: s.submitted) if reports else None
            if dated and dated.submitted > due:
                late.append(
                    LateDeviation(
                        entry.reference or "", entry.description, starts, due, dated.reference, dated.submitted
                    )
                )
            elif not dated and not _ref(entry.irb_reference) and due < as_of:
                late.append(LateDeviation(entry.reference or "", entry.description, starts, due, None, None))
    return late


_NOT_A_TASK = {
    "central", "laboratory", "lab", "certificate", "certification", "credential", "course", "training", "module",
    "log", "record", "sheet", "study", "protocol", "site", "and", "the", "of", "for", "to", "in", "a", "by", "with",
}  # fmt: skip


_IP_NAME = re.compile(
    r"\b(?:investigational|investigative)\s+(?:medicinal\s+)?(?:product|drug|agent)s?\b|\bimps?\b", re.IGNORECASE
)


def _stems(text: str | None) -> frozenset[str]:
    """Words of a task or credential name that say what it is, with endings cut so processing meets process. The legend
    abbreviates investigational product to IP, so a log title that spells it out is read as IP."""
    words = (t for t in _tokens(_IP_NAME.sub("IP", text or "")) if t not in _NOT_A_TASK)
    return frozenset(re.sub(r"(?:ing|es|ed|s)$", "", t) if len(t) > 5 else t for t in words)


def task_vocabulary(matrices: list[DelegationTaskMatrix]) -> dict[str, str]:
    """Task code to its name: the legend the delegation logs print, and any name a sponsor matrix gives the code."""
    names = dict(TASKS)
    for matrix in matrices:
        for task in matrix.tasks:
            code = (task.code or "").strip().rstrip(".:)").upper()
            if code in names and task.task:
                names[code] = task.task
    return names


def codes_for_activity(phrase: str | None, vocabulary: dict[str, str]) -> frozenset[str]:
    """The task codes whose names share the most words with the phrase; none when no word is shared. A phrase that is
    itself a task code names it."""
    code = (phrase or "").strip().rstrip(".:)").upper()
    if code in vocabulary:
        return frozenset({code})
    words = _stems(phrase)
    scores = {c: len(words & _stems(name)) for c, name in vocabulary.items()}
    best = max(scores.values(), default=0)
    return frozenset(c for c, n in scores.items() if best and n == best)


def _given_names(name: str) -> list[str]:
    if "," in name:
        head, tail = name.split(",", 1)
        extra = [t for t in _tokens(tail) if t not in _CREDENTIALS]
        name = f"{tail} {head}" if extra and len(_tokens(head)) == 1 else head
    return [t for t in _tokens(name) if t not in _CREDENTIALS]


def _initials(name: str) -> set[str]:
    tokens = _given_names(name)
    if len(tokens) < 2:
        return set()
    first, *middle, last = tokens
    return {(first[0] + last[0]).upper(), (first[0] + "".join(t[0] for t in middle) + last[0]).upper()}


def known_people(documents: list[Document]) -> dict[str, str]:
    """Person key to name for everyone the binder names: delegation rows, the PI, 1572 sub-investigators, and the person
    on each staff record."""
    found: dict[str, str] = {}
    binder = Binder(documents)

    def add(name: str | None) -> None:
        if name and (key := person_key(name)) and "-" in key:
            found.setdefault(key, name)

    if binder.delegation_log:
        for entry in binder.delegation_log[1].entries:
            add(entry.name)
    add(binder.pi_name)
    if binder.form_1572:
        for name in binder.form_1572[1].sub_investigators:
            add(name)
    for doc in documents:
        add(getattr(doc.facts, "person_name", None))
        for row in getattr(doc.facts, "entries", []):
            if isinstance(row, TrainingEntry):
                add(row.name)
    return found


def person_for(text: str | None, people: dict[str, str]) -> str | None:
    """The one known person a printed name or set of initials points to; None when it matches nobody or several."""
    raw = (text or "").strip()
    if not raw:
        return None
    letters = re.sub(r"[\s.\-]", "", raw)
    if letters.isalpha() and letters.isupper() and 2 <= len(letters) <= 4:
        matches = [key for key, name in people.items() if letters in _initials(name)]
    else:
        matches = [key for key in people if key == person_key(raw)]
    return matches[0] if len(matches) == 1 else None


def tasks_held(log: DelegationLog, key: str, on: date) -> set[str]:
    """Task codes the person holds on a date, across every row of the delegation log that covers it."""
    held: set[str] = set()
    for entry in log.entries:
        if entry.name and person_key(entry.name) == key:
            if (entry.start_date is None or entry.start_date <= on) and (
                entry.end_date is None or entry.end_date >= on
            ):
                held |= {task_code(t) for t in entry.tasks}
    return held


@dataclass(frozen=True)
class UndelegatedEntry:
    key: str
    name: str
    log_path: str
    log_kind: str
    codes: tuple[str, ...]
    count: int
    first: date
    activity: str | None

    @property
    def message(self) -> str:
        times = "an entry" if self.count == 1 else f"{self.count} entries"
        what = f" ({self.activity})" if self.activity else ""
        return (
            f"{self.name} made {times} in the {self.log_kind}, the first on {self.first}{what}, but is not delegated "
            f"task {' or '.join(self.codes)} on that date"
        )


def undelegated_entries(
    logs: list[tuple[Document, ActivityLog]],
    delegation: DelegationLog,
    matrices: list[DelegationTaskMatrix],
    people: dict[str, str],
) -> list[UndelegatedEntry]:
    """Log entries made by someone the delegation log does not give the log's task on the entry's date. A log whose task
    the legend does not name, and initials that fit nobody or several people, are not judged."""
    vocabulary = task_vocabulary(matrices)
    found: dict[str, list[tuple[date, str | None, Document, ActivityLog, frozenset[str]]]] = {}
    for doc, log in logs:
        codes = codes_for_activity(log.task or log.log_kind, vocabulary)
        if not codes:
            continue
        for row in log.entries:
            key = person_for(row.performed_by, people)
            if key and row.entry_date and not codes & tasks_held(delegation, key, row.entry_date):
                found.setdefault(key, []).append((row.entry_date, row.activity, doc, log, codes))
    result = []
    for key, rows in found.items():
        day, activity, doc, log, codes = min(rows, key=lambda r: r[0])
        result.append(
            UndelegatedEntry(
                key,
                people[key],
                doc.path,
                log.log_kind or "activity log",
                tuple(sorted(codes)),
                len(rows),
                day,
                activity,
            )
        )
    return result


def credential_valid_until(credential: TaskCredential, months: int) -> date:
    ends = [credential.expiration_date] if credential.expiration_date else []
    if credential.issued_date:
        ends.append(months_before(credential.issued_date, -months))
    return min(ends)


@dataclass(frozen=True)
class CredentialGap:
    key: str
    name: str
    credential: str
    codes: tuple[str, ...]
    months: int
    issued: date | None
    valid_until: date | None
    path: str | None

    @property
    def message(self) -> str:
        held = f"task {' or '.join(self.codes)}"
        if self.issued is None:
            return f"{self.name} is delegated {held} but has no {self.credential} on file"
        return (
            f"{self.name} is delegated {held}; the {self.credential} was issued {self.issued} and is valid through "
            f"{self.valid_until}, before activation (the sponsor reissues it every {self.months} months)"
        )


def credential_gaps(
    documents: list[Document], requirements: list[CredentialRequirement], activation: date
) -> list[CredentialGap]:
    """Delegated staff holding a task a sponsor ties to a credential, without one valid at activation. The credential
    is valid for the sponsor's reissue period from issue, or to the expiry it prints if that is earlier."""
    binder = Binder(documents)
    if not binder.delegation_log or not requirements:
        return []
    vocabulary = task_vocabulary([m for _, m in binder.of(DelegationTaskMatrix)])
    credentials = binder.of(TaskCredential)
    gaps = []
    for rule in requirements:
        codes = codes_for_activity(rule.task or rule.credential, vocabulary)
        wanted = _stems(rule.credential)
        if not codes or not wanted:
            continue
        for entry in binder.delegated(activation):
            held = sorted(codes & set(entry.tasks))
            if not held:
                continue
            key = person_key(entry.name)
            owned = [
                f
                for _, f in credentials
                if f.person_name and person_key(f.person_name) == key and wanted <= _stems(f.credential or f.scope)
            ]
            dated = [f for f in owned if f.issued_date or f.expiration_date]
            if owned and not dated:
                continue

            best = max(dated, key=lambda f: credential_valid_until(f, rule.months), default=None)
            until = credential_valid_until(best, rule.months) if best else None
            if best is None or until < activation:
                gaps.append(
                    CredentialGap(
                        key,
                        entry.name,
                        rule.credential,
                        tuple(held),
                        rule.months,
                        best.issued_date if best else None,
                        until,
                        next((d.path for d, f in credentials if f is best), None),
                    )
                )
    return gaps


def system_duties(tasks: list[str]) -> list[str]:
    return [system for system, codes in SYSTEM_TASKS.items() if set(codes) & set(tasks)]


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
    def start_up_file(self) -> bool:
        """Whether the binder carries the Appendix C start-up records, so that a missing one is reportable."""
        return any(isinstance(d.facts, START_UP_RECORDS) for d in self.documents)

    @cached_property
    def blinded(self) -> bool:
        return bool(self.protocol and BLINDED.search(self.protocol[1].title or ""))

    @cached_property
    def roster(self) -> tuple[Document, IrbRoster] | None:
        return max(self.of(IrbRoster), key=lambda pair: pair[1].effective_date or date.min, default=None)

    @cached_property
    def agreements(self) -> list[tuple[Document, Agreement]]:
        return [(d, f) for d, f in self.of(Agreement) if f.kind == "clinical_trial_agreement"]

    @cached_property
    def advertisements(self) -> list[tuple[Document, Advertisement]]:
        """Advertisements whose approval stamp is absent or predates the version printed on them."""
        return [
            (d, f)
            for d, f in self.of(Advertisement)
            if not f.irb_approval_stamp_date or (f.version_date and f.irb_approval_stamp_date < f.version_date)
        ]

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

    @cached_property
    def approvals(self) -> list[tuple[Document, IrbLetter]]:
        return [(d, f) for d, f in self.of(IrbLetter) if f.determination == IrbDetermination.APPROVED]

    def amendment_approval(self, version: str | None) -> tuple[Document, date] | None:
        """When the IRB first approved a protocol version, if that approval was an amendment.

        Initial approvals are excluded: sites train for the first version before its letter is filed."""
        dated = [
            (d, f, f.approval_date or f.letter_date)
            for d, f in self.approvals
            if same_version(f.approved_protocol_version, version) and (f.approval_date or f.letter_date)
        ]
        if not dated:
            return None
        doc, letter, day = min(dated, key=lambda row: row[2])
        return (doc, day) if letter.review == IrbReview.AMENDMENT else None

    @cached_property
    def name_conflicts(self) -> list[tuple[str, str, str, str]]:
        """(subject, known name, claimed name, path) for staff records whose name nearly matches a known person's."""
        known: dict[str, str] = {p.key: p.name for p in self.investigators}
        for entry in self.delegation_log[1].entries if self.delegation_log else []:
            if entry.name and (key := person_key(entry.name)):
                known.setdefault(key, entry.name)
        records = [
            (d.path, f.person_name)
            for model in (CurriculumVitae, MedicalLicense, GcpCertificate)
            for d, f in self.of(model)
        ]
        records += [(d.path, f.person_name) for d, f in self.of(FinancialDisclosure)]
        records += [(d.path, row.name) for d, log in self.of(TrainingLog) for row in log.entries]
        found = {}
        for path, claimed in records:
            if not claimed or person_key(claimed) in known:
                continue
            for key, name in known.items():
                if names_conflict(name, claimed):
                    found[(key, claimed, path)] = (f"person:{key}", name, claimed, path)
        return sorted(found.values())

    @cached_property
    def consent_components(self) -> list[tuple[Document, ConsentForm]]:
        """Assent forms, parental permission pages, translations and short forms: parts of a consent version, not
        consents of their own."""
        return [(d, f) for d, f in self.of(ConsentForm) if f.component not in (None, "main")]

    @cached_property
    def main_consents(self) -> list[tuple[Document, ConsentForm]]:
        return [(d, f) for d, f in self.of(ConsentForm) if f.component in (None, "main")]

    @cached_property
    def consents(self) -> list[tuple[Document, ConsentForm]]:
        """The consents judged against the IRB: the main forms, or when none is marked main, the components that carry
        a version, so a binder with only a translation is still checked."""
        return self.main_consents or [(d, f) for d, f in self.consent_components if version_key(f.version)]

    def consent_version(self, form: ConsentForm) -> str | None:
        """A component's own version, else the version of the latest consent it belongs to."""
        if form.version or not self.consents:
            return form.version
        return max(self.consents, key=lambda pair: version_key(pair[1].version))[1].version

    @cached_property
    def versioned_documents(self) -> list[tuple[str, str, str, bool]]:
        """(subject, kind, path, complete) for each protocol, consent and brochure edition."""
        rows = []
        for kind, items in (
            ("protocol", [(d, f.version, f.version_date) for d, f in self.of(Protocol)]),
            ("consent", [(d, f.version, f.version_date) for d, f in self.main_consents]),
            ("ib", [(d, f.edition, f.edition_date) for d, f in self.of(InvestigatorBrochure)]),
        ):
            for doc, version, day in items:
                rows.append(
                    (f"document:{kind}-{version_text(version)}", kind, doc.path, bool(version_key(version) and day))
                )
        return rows

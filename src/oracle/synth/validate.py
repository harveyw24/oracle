"""Generator invariants.

`clean_world_violations` states what an unmodified manifest must satisfy, independently of the audit checks,
so a generator bug cannot hide behind a check that shares its assumption. `violations` checks that the final
documents tell a possible story, whatever defects they carry.
"""

import re
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path

from pydantic import BaseModel

from oracle.binder import person_key, same_version
from oracle.documents import (
    INVESTIGATOR_TASKS,
    ConsentForm,
    CurriculumVitae,
    DelegationLog,
    Document,
    EquipmentKind,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    MonitoringReport,
    Other,
    Protocol,
    ProtocolSignaturePage,
    Role,
    ShipmentRecord,
    SystemTrainingLog,
    TrainingLog,
)
from oracle.extract import read_pdf
from oracle.synth.world import CLIA_STATE_CODES, GCP_YEARS, World

CLEAN_MARGIN = timedelta(days=90)

FUTURE_FIELDS = {"expiration_date", "next_due_date", "end_date", "coverage_end", "expiry_date"}
INTERVALS = [
    ("effective_date", "expiration_date"),
    ("issue_date", "expiration_date"),
    ("completion_date", "expiration_date"),
    ("approval_date", "expiration_date"),
    ("calibration_date", "next_due_date"),
    ("start_date", "end_date"),
    ("coverage_start", "coverage_end"),
    ("ship_date", "received_date"),
    ("received_date", "may_proceed_date"),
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

    for log in _facts(documents, DelegationLog):
        active = {t for e in log.entries if e.end_date is None or e.end_date >= as_of for t in e.tasks}
        ever = {t for e in log.entries for t in e.tasks}
        if orphaned := sorted(ever - active):
            found.append(f"delegation log: task(s) {', '.join(orphaned)} have no active delegate on {as_of}")
    for cv in _facts(documents, CurriculumVitae):
        printed = {t.strip(" .") for t in (cv.person_name or "").split(",")[1:]}
        if extra := sorted(printed - set(cv.degrees) - {"Jr", "Sr", "II", "III"}):
            found.append(f"CV for {cv.person_name}: header credential(s) {extra} appear nowhere in its degrees")
    ended = {
        person_key(e.name or ""): e.end_date
        for log in _facts(documents, DelegationLog)
        for e in log.entries
        if e.end_date
    }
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
                if (end := ended.get(person_key(row.name or ""))) and row.training_date and row.training_date > end:
                    found.append(f"{doc.path}: {row.name} trained on {row.training_date}, after leaving on {end}")
        if isinstance(f, ProtocolSignaturePage) and f.signature and f.signature.signed_date:
            if issue := before_issue("protocol", f.protocol_version, f.signature.signed_date):
                found.append(f"{doc.path}: signed {f.signature.signed_date}, before protocol {issue} was issued")
    return found


def _facts[T: BaseModel](documents: list[Document], model: type[T]) -> list[T]:
    return [d.facts for d in documents if isinstance(d.facts, model)]


def clean_world_violations(w: World) -> list[str]:
    found = []

    def need(ok: bool, message: str) -> None:
        if not ok:
            found.append(message)

    horizon = w.activation_date + CLEAN_MARGIN
    protocols, consents = dict(w.protocol_versions), dict(w.consent_versions)
    current_protocol, current_consent = w.protocol_versions[-1][0], w.consent_versions[-1][0]
    need(w.ib_edition[1] < w.approval(IrbReview.INITIAL).letter_date, "IB edition is newer than the first IRB approval")
    need(w.siv_date < w.as_of < w.activation_date, "SIV, audit date and activation are out of order")

    for a in w.approvals:
        need(a.approved, f"{a.review} letter is not an approval")
        need(a.letter_date <= w.as_of, f"{a.review} approval is dated after the audit")
        need(protocols[a.protocol_version] <= a.letter_date, f"{a.review} approves an unissued protocol")
        need(all(consents[v] <= a.letter_date for v in a.consent_versions), f"{a.review} approves an unissued consent")
    need(any(a.protocol_version == current_protocol for a in w.approvals), "current protocol is not approved")
    need(w.consent_stamp(current_consent) is not None, "current consent is not approved")
    need(max(a.expires for a in w.approvals if a.expires) > horizon, "IRB approval lapses near activation")
    need(set(w.protocol_signed) == set(protocols), "a protocol version has no signature page")
    need(all(protocols[v] <= day <= w.as_of for v, day in w.protocol_signed.items()), "protocol signed out of order")
    need(w.form1572_signed <= w.as_of and w.disclosures_signed <= w.as_of, "1572 or disclosures signed after audit")

    need([p.role for p in w.people].count(Role.PRINCIPAL_INVESTIGATOR) == 1, "not exactly one PI")
    need(len({p.name for p in w.people}) == len(w.people), "two people share a name")
    for p in w.people:
        trained = [day for version, day in p.trainings if version == current_protocol]
        need(trained and all(day <= p.delegation_start for day in trained), f"{p.name} untrained at delegation")
        need(p.pi_authorized_on == p.delegation_start, f"{p.name} authorized on a different day than start")
        need(p.delegation_start <= w.as_of and p.delegation_end is None, f"{p.name} delegation window")
        need(p.is_investigator or not INVESTIGATOR_TASKS & set(p.tasks), f"{p.name} holds investigator tasks")
        need(p.cv_signed <= w.as_of and w.activation_date - p.cv_signed < timedelta(days=730), f"{p.name} CV age")
        need(p.degree_year < p.site_start_year <= p.cv_signed.year, f"{p.name} career out of order")
        valid_until = p.gcp_completed + timedelta(days=GCP_YEARS * 365)
        need(p.gcp_expires in (None, valid_until) and valid_until > horizon, f"{p.name} GCP validity")
        if p.is_investigator:
            need(p.license_state == w.site_address.state, f"{p.name} licensed in another state")
            need(p.license_issued < w.as_of and p.license_expires > horizon, f"{p.name} license validity")
            need(p.degree_year < p.license_issued.year, f"{p.name} licensed before their degree")
    for lab in w.labs:
        need(lab.clia_effective <= w.as_of and lab.clia_expires > horizon, f"{lab.name} CLIA validity")
    need(len({lab.clia_number for lab in w.labs}) == len(w.labs), "two labs share a CLIA number")
    for lab in w.labs:
        need(
            lab.clia_number[:2] == f"{CLIA_STATE_CODES[lab.address.state]:02d}",
            f"{lab.name} CLIA number does not carry its state code",
        )
    for a in w.assets:
        need(a.calibrated <= w.as_of and a.next_due > horizon, f"{a.asset_id} calibration validity")
    need(
        not any("J" in p.tasks for p in w.people) or EquipmentKind.BP_MONITOR in w.required_equipment,
        "vital signs are delegated but the site holds no blood pressure monitor",
    )
    for version, signed_on in w.protocol_signed.items():
        stamp = min((a.letter_date for a in w.approvals if a.protocol_version == version), default=None)
        need(stamp is None or signed_on <= stamp, f"protocol {version} was signed after the IRB approved it")
    mail = w.correspondence
    need(
        mail["cda_signed"] < mail["welcome_letter"] < w.siv_date and mail["siv_confirmation"] < w.siv_date,
        "sponsor correspondence is out of order",
    )
    need(mail["ip_notice"] <= w.as_of, "shipment notice is dated after the audit")
    need(w.required_equipment == w.implied_equipment, "assets differ from the equipment the procedures imply")
    need(len({a.asset_id for a in w.assets}) == len(w.assets), "two assets share an id")
    need(len({a.serial for a in w.assets}) == len(w.assets), "two assets share a serial number")
    local_tests = set(w.protocol_tests["local"]), set(w.protocol_tests["central"])
    for lab, tests in zip(w.labs, local_tests, strict=True):
        need(tests <= set(lab.analytes), f"{lab.name} ranges omit {sorted(tests - set(lab.analytes))}")
    if w.records:
        found += start_up_world_violations(w)
    return found


def start_up_world_violations(w: World) -> list[str]:
    """Chronology of the start-up records, stated from the manifest and independent of any check."""
    found = []

    def need(ok: bool, message: str) -> None:
        if not ok:
            found.append(message)

    plan, mail = w.records, w.correspondence
    initial = w.approval(IrbReview.INITIAL).letter_date
    first_protocol, current_protocol = w.protocol_versions[0][1], w.protocol_versions[-1][1]
    horizon = w.activation_date + CLEAN_MARGIN
    voting = [m for m in plan.irb_members if m.voting]
    need(len(voting) >= 5, "IRB roster has fewer than five voting members")
    need(
        any(m.scientific for m in voting) and any(not m.scientific for m in voting),
        "IRB roster lacks a scientist or a nonscientist",
    )
    need(any(not m.affiliated for m in voting), "IRB roster has no member unaffiliated with the institution")
    need(plan.roster_effective <= initial, "IRB roster took effect after the first approval")
    need(
        mail["cda_signed"] < plan.site_selection_visit < mail["welcome_letter"], "site selection visit is out of order"
    )
    need(plan.site_selection_report < initial, "site was selected after the IRB approved it")
    need(
        plan.site_selection_visit < plan.site_selection_report <= plan.budget_date < plan.cta_executed,
        "selection report, budget and agreement are out of order",
    )
    need(
        mail["welcome_letter"] <= plan.cta_executed < w.siv_date,
        "agreement was executed outside the window between welcome letter and SIV",
    )
    need(plan.service_agreement < initial, "IRB services agreement is dated after the first approval")
    need(w.siv_date <= plan.initiation_report <= w.as_of, "initiation report is out of order")
    need(
        plan.insurance_start <= plan.ip_ship_date and plan.insurance_issued <= w.as_of,
        "insurance does not cover the first shipment",
    )
    need(plan.insurance_end > horizon, "insurance lapses near activation")
    for name in (
        "ad_version_date",
        "material_date",
        "pharmacy_manual_date",
        "label_date",
        "unblinding_date",
        "system_manual_date",
    ):
        need(getattr(plan, name) < initial, f"{name} is after the first IRB approval")
    need(current_protocol < plan.crf_date <= w.as_of, "sample CRF predates the protocol version it matches")
    need(
        plan.ind_received + timedelta(days=30) == plan.ind_may_proceed < first_protocol,
        "IND is not in effect before the first protocol",
    )
    need(plan.ind_received < plan.ind_letter < plan.ind_may_proceed, "IND acknowledgment dates are out of order")
    for name in ("materials_ship_date", "ip_ship_date"):
        shipped = getattr(plan, name)
        need(
            max(w.siv_date, plan.cta_executed, w.form1572_signed) <= shipped < w.as_of,
            f"{name} is before the agreement, 1572 or SIV",
        )
    need(
        plan.coa_release < plan.ip_ship_date and plan.lot_expiry > horizon,
        "certificate of analysis dates are out of order",
    )
    return found


def _same_name(a: str, b: str) -> bool:
    """A misspelled training-log name (`staff_name_mismatch`) still names someone who attended."""
    return SequenceMatcher(None, a, b).ratio() >= 0.85


def start_up_violations(documents: list[Document], world: World) -> list[str]:
    """Staff-dependent facts of the start-up records, checked after the world's defects have been applied."""
    found = []
    held = {person_key(p.name): p for p in world.people}
    for doc in documents:
        f = doc.facts
        if isinstance(f, ShipmentRecord) and f.received_date:
            task = "M" if f.kind == "investigational_product" else "I"
            if person_key(f.received_by or "") not in {
                person_key(p.name) for p in world.on_duty(f.received_date, task)
            }:
                found.append(
                    f"{doc.path}: received by {f.received_by}, who did not hold task {task} on {f.received_date}"
                )
        if isinstance(f, ShipmentRecord) and not f.received_date:
            found.append(f"{doc.path}: nobody was delegated to receive the shipment before the audit")
        if isinstance(f, MonitoringReport) and f.kind == "initiation":
            attended = {person_key(n) for n in f.attendees}
            trained = {
                person_key(row.name or "")
                for d in documents
                if isinstance(d.facts, TrainingLog)
                for row in d.facts.entries
                if row.training_date == f.visit_date
            }
            absent = sorted(t for t in trained if not any(_same_name(t, a) for a in attended))
            if absent:
                found.append(f"{doc.path}: trained at the SIV but absent from its attendee list: {absent}")
        if isinstance(f, SystemTrainingLog):
            manual = world.records.system_manual_date
            for row in f.entries:
                if row.training_date and row.training_date < manual:
                    found.append(
                        f"{doc.path}: {row.name} trained on {row.training_date}, before the manual of {manual}"
                    )
                if person_key(row.name or "") not in held:
                    found.append(f"{doc.path}: {row.name} is not on the staff")
    return found


PRINTED_DATES = {
    r"\b\d{4}-\d{2}-\d{2}\b": "%Y-%m-%d",
    r"\b\d{2}/\d{2}/\d{4}\b": "%m/%d/%Y",
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}\b": (
        "%B %d, %Y"
    ),
    r"\b\d{2}-(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-\d{4}\b": "%d-%b-%Y",
}
PRINTED_IDS = re.compile(r"\b(?:[A-Z]{2,4}-\d{2,}(?:-\d{2})?|\d{2}D\d{7}|SN\d{8}|\d{2,3},\d{3}|25MA\d{6})\b")
LOG_WINDOW_DAYS = 28


def _values(value, dates: set[date], strings: set[str]) -> None:
    if isinstance(value, dict):
        for item in value.values():
            _values(item, dates, strings)
    elif isinstance(value, list | tuple):
        for item in value:
            _values(item, dates, strings)
    elif isinstance(value, date):
        dates.add(value)
    elif isinstance(value, str):
        strings.add(value)
        strings.update(PRINTED_IDS.findall(value))


def provenance_violations(binder: Path, documents: list[Document], world: World) -> list[str]:
    """Every date and identifier printed in a PDF must come from a document fact or the manifest.

    Equipment logs are the exception: their daily readings run from four weeks before the SIV to the audit date.
    """
    dates, strings = set(), set()
    _values([d.facts.model_dump() for d in documents], dates, strings)
    _values(world.model_dump(), dates, strings)
    readings = (world.siv_date - timedelta(days=LOG_WINDOW_DAYS), world.as_of)
    found = []
    for doc in documents:
        text = read_pdf(binder / doc.path)
        log = isinstance(doc.facts, Other) and "Log" in doc.facts.description
        for pattern, fmt in PRINTED_DATES.items():
            for printed in re.findall(pattern, text):
                day = datetime.strptime(printed, fmt).date()
                if day not in dates and not (log and readings[0] <= day <= readings[1]):
                    found.append(f"{doc.path}: date {printed} comes from no fact")
        found += [
            f"{doc.path}: identifier {i} comes from no fact" for i in PRINTED_IDS.findall(text) if i not in strings
        ]
    return found


from oracle.synth.truth.verify import DEVLOG, HANDLING, IRBLOG  # noqa: E402

RECORDS_WITH_OWN_RULES = {HANDLING, DEVLOG, IRBLOG}


def log_violations(binder: Path, documents: list[Document], world: World) -> list[str]:
    """Every initialled log row must be signed by someone delegated on the row's date."""
    found = []
    for doc in documents:
        if not (isinstance(doc.facts, Other) and "Log" in (doc.facts.description or "")):
            continue
        if doc.facts.description in RECORDS_WITH_OWN_RULES:
            continue
        lines = read_pdf(binder / doc.path).splitlines()
        for i, line in enumerate(lines):
            for pattern, fmt in PRINTED_DATES.items():
                if re.fullmatch(pattern, line.strip()) and i + 5 < len(lines) and lines[i + 5].strip().isupper():
                    day, mark = datetime.strptime(line.strip(), fmt).date(), lines[i + 5].strip()
                    task = "K" if "Freezer" in doc.facts.description else "M"
                    if mark not in {p.initials for p in world.on_duty(day, task)}:
                        found.append(f"{doc.path}: {day} initialled {mark}, who did not hold task {task} that day")
    return found


EQUIPMENT_PHRASES = {
    EquipmentKind.BP_MONITOR: "automated monitor",
    EquipmentKind.ECG: "12-lead ecg",
    EquipmentKind.CENTRIFUGE: "centrifuge",
    EquipmentKind.FREEZER: "ultra-low freezer",
    EquipmentKind.REFRIGERATOR: "pharmacy refrigerator",
    EquipmentKind.SCALE: "calibrated scale",
}


def equipment_violations(binder: Path, documents: list[Document], world: World) -> list[str]:
    """The protocol prints a procedure for exactly the equipment the site holds (W-01).

    An unprinted requirement is invisible to an auditor, and a printed procedure with no asset is a true
    finding the labels do not carry.
    """
    found = []
    held = set(world.required_equipment)
    for doc in documents:
        if not isinstance(doc.facts, Protocol):
            continue
        text = " ".join(read_pdf(binder / doc.path).lower().split())
        for kind, phrase in EQUIPMENT_PHRASES.items():
            if (phrase in text) != (kind in held):
                found.append(f"{doc.path}: protocol {'prints' if phrase in text else 'omits'} {kind} procedures")
        for kind in held - set(doc.facts.required_equipment):
            found.append(f"{doc.path}: required_equipment omits {kind}")
    return found

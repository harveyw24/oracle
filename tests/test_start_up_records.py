from datetime import timedelta

import pytest

from oracle.binder import Binder, roster_gaps
from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import START_UP_RECORDS, IrbMember, Protocol, ShipmentRecord
from oracle.synth.dataset import SPECS, make
from oracle.synth.validate import clean_world_violations, start_up_violations
from oracle.synth.world import generate

NEW_CHECKS = {
    "irb.composition_invalid",
    "advertisement.not_irb_approved",
    "ip_label.caution_statement_missing",
    "agreement.cta_missing",
    "agreement.cta_not_executed",
    "blinding.emergency_procedure_missing",
    "training.system_missing",
    "training.system_after_access",
}
RECORD_SPECS = [s for s in SPECS if s.records]


def test_only_the_new_dev_and_f_series_binders_carry_start_up_records():
    assert {s.id for s in RECORD_SPECS} == {"f01", "f02", "f03", "f04", "f05", "dev-16", "dev-17", "dev-18", "dev-19"}
    assert all(s.split == "dev" for s in RECORD_SPECS)


def test_legacy_worlds_are_unchanged_by_the_records_option():
    legacy = generate(205)
    assert legacy.records is None
    assert '"records"' not in legacy.model_dump_json()
    with_records = generate(205, records=True)
    assert with_records.model_copy(update={"records": None}).model_dump_json() == legacy.model_dump_json()


def test_every_new_check_is_declared_by_some_binder_and_no_legacy_binder_holds_a_record():
    declared = {e.check for s in RECORD_SPECS for e in make(s)[0].expected}
    assert NEW_CHECKS <= declared
    for spec in SPECS:
        if not spec.records:
            truth, _ = make(spec)
            assert not any(isinstance(d.facts, START_UP_RECORDS) for d in truth.documents), spec.id


def test_the_clean_binder_reports_nothing_and_holds_every_record_type():
    spec = next(s for s in SPECS if s.id == "dev-16")
    truth, world = make(spec)
    held = {type(d.facts) for d in truth.documents}
    assert set(START_UP_RECORDS) <= held
    assert audit(truth.documents, AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)) == []


@pytest.mark.parametrize(
    "field,shift",
    [("cta_executed", 400), ("ip_ship_date", -60), ("insurance_end", -900), ("system_manual_date", 400)],
)
def test_validator_rejects_incoherent_start_up_dates(field, shift):
    world = generate(116, records=True)
    assert clean_world_violations(world) == []
    setattr(world.records, field, getattr(world.records, field) + timedelta(days=shift))
    assert clean_world_violations(world)


def test_validator_rejects_a_roster_that_cannot_qualify():
    world = generate(116, records=True)
    world.records.irb_members = [m for m in world.records.irb_members if m.scientific]
    assert any("scientist" in problem for problem in clean_world_violations(world))


def test_validator_rejects_a_shipment_received_by_someone_not_delegated():
    spec = next(s for s in SPECS if s.id == "dev-16")
    truth, world = make(spec)
    assert start_up_violations(truth.documents, world) == []
    shipment = next(d.facts for d in truth.documents if isinstance(d.facts, ShipmentRecord))
    shipment.received_by = world.person(world.pi.role).formal
    assert start_up_violations(truth.documents, world)


def test_roster_gaps_follow_21_cfr_56_107():
    def member(scientific=True, affiliated=False):
        return IrbMember(scientific=scientific, affiliated=affiliated, voting=True)

    assert roster_gaps([member() for _ in range(4)] + [member(False)]) == []
    assert any("fewer" in g for g in roster_gaps([member(), member(False)]))
    assert roster_gaps([member(affiliated=True) for _ in range(4)] + [member(False, True)]) == [
        "no member unaffiliated with the institution"
    ]
    assert roster_gaps([member() for _ in range(5)]) == ["no nonscientific member"]
    alternate = IrbMember(scientific=False, affiliated=False, voting=False)
    assert roster_gaps([member() for _ in range(5)] + [alternate]) == ["no nonscientific member"]


def test_an_open_label_study_needs_no_unblinding_procedure():
    spec = next(s for s in SPECS if s.id == "dev-18")
    truth, _ = make(spec)
    for doc in truth.documents:
        if isinstance(doc.facts, Protocol):
            doc.facts.title = doc.facts.title.replace("Double-Blind", "Open-Label")
    assert not Binder(truth.documents).blinded
    findings = audit(truth.documents, AuditContext(as_of=truth.as_of, activation_date=truth.activation_date))
    assert "blinding.emergency_procedure_missing" not in {f.check for f in findings}

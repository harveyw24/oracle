from collections import Counter
from datetime import date, timedelta

import pytest

from oracle.binder import person_key
from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import Document, Role, TrainingEntry, TrainingLog
from oracle.graph.profiles import ProfileId
from oracle.graph.workflow import verify_binder
from oracle.synth.catalog import expected_findings
from oracle.synth.dataset import SPECS, make
from oracle.synth.render import render
from oracle.synth.v2 import SPECS as V2_SPECS
from oracle.synth.validate import clean_world_violations, provenance_violations, violations
from oracle.synth.world import World, generate


@pytest.mark.parametrize("spec", SPECS + V2_SPECS, ids=lambda spec: spec.id)
def test_rules_on_truth_reproduce_each_binders_expected_findings(spec):
    truth, _ = make(spec)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    found = Counter((f.check, f.subject) for f in audit(truth.documents, context))
    assert found == Counter((e.check, e.subject) for e in truth.expected)


@pytest.mark.parametrize("spec", SPECS + V2_SPECS, ids=lambda spec: spec.id)
def test_manifest_catalog_derives_each_binders_declared_findings(spec):
    truth, world = make(spec)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    assert expected_findings(world, truth.documents, context) == {(e.check, e.subject) for e in truth.expected}


def test_catalog_catches_undeclared_world_and_record_changes():
    truth, world = make(next(s for s in SPECS if s.id == "d02"))
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    sub = world.person(Role.SUB_INVESTIGATOR)
    sub.license_expires = world.activation_date - timedelta(days=1)
    documents = [d for d in truth.documents if not (d.facts.doc_type == "cv" and world.pi.last in d.path)]
    key = lambda p: f"person:{person_key(p.name)}"
    assert expected_findings(world, documents, context) == {
        ("license.expired", key(sub)),
        ("cv.missing", key(world.pi)),
    }


def test_validator_rejects_training_after_the_audit_date():
    log = TrainingLog(entries=[TrainingEntry(name="Ann Lee", protocol_version="2.0", training_date=date(2026, 12, 20))])
    problems = violations([Document(path="training.pdf", facts=log)], as_of=date(2026, 12, 10))
    assert problems == ["training.pdf: entries[0].training_date 2026-12-20 is after the audit date 2026-12-10"]


def test_clean_world_rejects_a_license_that_lapses_at_activation():
    world = generate(7)
    pi = world.pi
    pi.license_expires = world.activation_date
    assert clean_world_violations(world) == [f"{pi.name} license validity"]


def test_manifest_round_trips_without_the_name_generator():
    world = generate(7)
    world.people[0].trainings.append(("3.0", world.as_of - timedelta(days=4)))
    restored = World.model_validate_json(world.model_dump_json())
    assert restored.model_dump() == world.model_dump()
    assert restored.faker is None


def test_provenance_flags_a_printed_date_no_fact_supplies(tmp_path):
    truth, world = make(next(s for s in SPECS if s.id == "d02"))
    form = [d for d in truth.documents if d.facts.doc_type == "form_1572" and d.facts.signature.signed]
    render(world, form[0], tmp_path)
    assert provenance_violations(tmp_path, form, world) == []
    world.form1572_omb_expires = date(2032, 1, 31)
    assert provenance_violations(tmp_path, form, world) == [
        f"{form[0].path}: date September 30, 2029 comes from no fact"
    ]


@pytest.mark.parametrize("spec", SPECS + V2_SPECS, ids=lambda spec: spec.id)
def test_graph_rules_on_truth_reproduce_each_binders_expected_findings(spec):
    truth, _ = make(spec)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    profile = ProfileId.US_IND if spec.under_ind else ProfileId.US_NON_IND
    findings, _ = verify_binder(truth.documents, context, profile)
    found = Counter((f.check, f.subject) for f in findings)
    assert found == Counter((e.check, e.subject) for e in truth.expected)

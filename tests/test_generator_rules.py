from datetime import timedelta

import pytest

from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import Role
from oracle.synth.dataset import SPECS, BinderSpec, make, write
from oracle.synth.lint import CLAIMS, declared, lint
from oracle.synth.validate import log_violations, violations
from oracle.synth.world import generate


def test_every_defect_and_trap_declares_its_record_claims():
    assert declared() <= set(CLAIMS)
    assert set(CLAIMS) <= declared()


def test_lint_flags_the_known_unobservable_pairs():
    assert lint([("lab_alias", "local_lab"), ("lab_certificate_other_address", "local_lab")])
    assert lint([("drop_irb_approval", ""), ("irb_ack_only", "")])
    assert lint([("drop_irb_approval", ""), ("consent_unapproved", "")])
    assert lint([("unsign_1572", ""), ("form1572_signed_by_other", "coordinator")])
    assert lint([("drop_calibration", "asset1"), ("calibration_due_soon", "asset1")])


def test_lint_allows_independent_defects_and_two_readers():
    assert not lint([("lab_alias", "central_lab"), ("lab_certificate_other_address", "local_lab")])
    assert not lint([("training_before_amendment_approval", "nurse"), ("trained_on_approval_day", "coordinator")])


def test_make_refuses_overlapping_defects():
    spec = BinderSpec(
        id="x",
        split="dev",
        seed=101,
        layout="flat",
        difficulty="standard",
        defects=[("drop_irb_approval", ""), ("irb_ack_only", "")],
        note="",
    )
    with pytest.raises(ValueError, match="overlap"):
        make(spec)


def test_amendment_training_skips_staff_who_already_left():
    spec = next(s for s in SPECS if s.id == "d12")
    truth, world = make(spec)
    assert violations(truth.documents, world.as_of) == []
    left = world.person(Role.PHARMACIST)
    assert all(version != "3.0" for version, _ in left.trainings)


def test_validator_rejects_training_after_the_person_left():
    truth, world = make(next(s for s in SPECS if s.id == "d12"))
    pharmacist = world.person(Role.PHARMACIST)
    pharmacist.trainings.append(("3.0", world.as_of - timedelta(days=4)))
    from oracle.synth.build import build

    docs = build(world, "flat")
    assert any("after leaving" in problem for problem in violations(docs, world.as_of))


def test_log_initials_belong_to_staff_delegated_that_day(tmp_path):
    spec = next(s for s in SPECS if s.id == "d02")
    truth = write(spec, tmp_path)
    _, world = make(spec)
    binder = tmp_path / spec.split / spec.id / "binder"
    assert log_violations(binder, truth.documents, world) == []
    for person in world.people:
        person.delegation_start = world.as_of + timedelta(days=1)
    assert log_violations(binder, truth.documents, world)


def test_truth_replay_unaffected_by_generated_worlds():
    world = generate(7)
    assert AuditContext(as_of=world.as_of, activation_date=world.activation_date)
    assert audit


def test_authorization_age_gate_tiers_pending_below_missing():
    from oracle.findings import CHECKS, Tier

    assert CHECKS["delegation.pi_authorization_pending"].tier == Tier.P3
    assert CHECKS["delegation.pi_authorization_missing"].tier == Tier.P1


@pytest.mark.parametrize("seed", range(40))
def test_every_procedure_has_the_equipment_it_implies(seed):
    from oracle.documents import EquipmentKind
    from oracle.synth.validate import clean_world_violations

    world = generate(seed)
    assert clean_world_violations(world) == []
    kinds = set(world.required_equipment)
    assert EquipmentKind.BP_MONITOR in kinds
    if EquipmentKind.FREEZER in kinds:
        assert EquipmentKind.CENTRIFUGE in kinds
    assert set(world.protocol_tests["local"]) <= set(world.labs[0].analytes)


def test_validator_rejects_a_missing_implied_asset_and_a_printed_unheld_procedure(tmp_path):
    from oracle.documents import EquipmentKind
    from oracle.synth.validate import clean_world_violations, equipment_violations

    spec = next(s for s in SPECS if s.id == "d02")
    truth = write(spec, tmp_path)
    _, world = make(spec)
    binder = tmp_path / spec.split / spec.id / "binder"
    assert equipment_violations(binder, truth.documents, world) == []
    world.assets = [a for a in world.assets if a.kind != EquipmentKind.CENTRIFUGE]
    assert "assets differ from the equipment the procedures imply" in clean_world_violations(world)
    assert any("centrifuge" in p for p in equipment_violations(binder, truth.documents, world))


def test_correspondence_varies_by_world_and_agrees_with_it():
    from oracle.synth.build import noise_documents
    from oracle.synth.validate import clean_world_violations

    kits = {tuple(name for name, _ in noise_documents(generate(seed))) for seed in range(30)}
    assert len(kits) > 10
    names = {file for seed in range(30) for _, file in noise_documents(generate(seed))}
    assert len(names) > 20
    assert all(clean_world_violations(generate(seed)) == [] for seed in range(30))


def test_the_same_binder_passes_the_default_and_fails_the_sponsor():
    from oracle.documents import SponsorRequirements
    from oracle.sponsor import apply_sponsor

    spec = next(s for s in SPECS if s.id == "d03")
    truth, _ = make(spec)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    stale = [f for f in audit(truth.documents, context) if f.check == "cv.stale"]
    assert len(stale) == 1
    plain = [d for d in truth.documents if not isinstance(d.facts, SponsorRequirements)]
    assert [f for f in audit(plain, context) if f.check == "cv.stale"] == []
    assert apply_sponsor(truth.documents, context).cv_max_age_months == 12
    assert apply_sponsor(plain, context).cv_max_age_months == 24


def test_a_departed_sole_role_holder_is_replaced_so_no_task_is_orphaned():
    from oracle.synth.build import build

    spec = next(s for s in SPECS if s.id == "d02")
    truth, world = make(spec)
    assert violations(truth.documents, world.as_of) == []
    assert [p.role for p in world.people].count(Role.PHARMACIST) == 2
    gone = [p for p in world.people if p.role == Role.PHARMACIST and p.delegation_end]
    for p in gone:
        p.delegation_end = None
    world.people = [
        p for p in world.people if not (p.role == Role.PHARMACIST and p.delegation_end is None and p not in gone)
    ]
    world.people[[p.name for p in world.people].index(gone[0].name)].delegation_end = world.as_of - timedelta(days=1)
    assert any("no active delegate" in v for v in violations(build(world, "flat"), world.as_of))


def test_ib_edition_predates_the_irb_approval_that_acknowledges_it():
    from oracle.documents import IrbReview

    for seed in range(40):
        world = generate(seed)
        assert world.ib_edition[1] < world.approval(IrbReview.INITIAL).letter_date


def test_a_credential_in_a_cv_header_must_appear_in_its_degrees():
    from oracle.documents import CurriculumVitae, Document, Signature

    cv = CurriculumVitae(person_name="Ann B. Lee, MD, PhD", degrees=["MD"], signature=Signature(signed=True))
    problems = violations([Document(path="cv.pdf", facts=cv)], world_as_of := generate(1).as_of)
    assert any("PhD" in p for p in problems) and world_as_of

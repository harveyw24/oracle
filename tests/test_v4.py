from pathlib import Path

import pytest

from oracle.evaluate import replay_truth
from oracle.findings import CHECKS
from oracle.synth.dataset import binder_dirs, load_truth
from oracle.synth.truth.verify import HELD_OUT
from oracle.synth.v4 import ROOT, SPECS

V4 = Path(__file__).parents[1] / ROOT
NEW = {
    "ip.handling_undelegated",
    "ip.shipment_excursion_unresolved",
    "deviation.irb_report_late",
    "training.sponsor_certification_lapsed",
    "dea.registration_inadequate",
    "consent.assent_missing",
    "consent.translation_missing",
}


@pytest.mark.parametrize("binder", binder_dirs(V4, "all"), ids=lambda p: p.name)
def test_rules_and_held_out_verifiers_reproduce_every_v4_key(binder):
    replay = replay_truth(binder)
    assert (replay.missing, replay.unexpected) == ([], [])


def test_v4_types_are_held_out_and_appear_in_both_splits():
    assert NEW <= HELD_OUT.keys() and not NEW & CHECKS.keys()
    for split in ("dev", "holdout"):
        seen = {e.check for s in SPECS if s.split == split for e in load_truth(V4 / split / s.id).expected}
        assert NEW <= seen


def test_v4_ids_are_new_and_sized():
    assert [s.id for s in SPECS if s.split == "dev"] == [f"p{i:02d}" for i in range(1, 19)]
    assert [s.id for s in SPECS if s.split == "holdout"] == [f"q{i:02d}" for i in range(1, 7)]
    assert {s.staffing for s in SPECS} == {"xlarge"}

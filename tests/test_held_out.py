from pathlib import Path

import pytest

from oracle.evaluate import replay_truth
from oracle.findings import CHECKS
from oracle.synth.dataset import binder_dirs, load_truth
from oracle.synth.truth.verify import HELD_OUT
from oracle.synth.v3 import ROOT, SPECS

V3 = Path(__file__).parents[1] / ROOT


@pytest.mark.parametrize("binder", binder_dirs(V3, "all"), ids=lambda p: p.name)
def test_rules_and_held_out_verifiers_reproduce_every_v3_key(binder):
    replay = replay_truth(binder)
    assert (replay.missing, replay.unexpected) == ([], [])


def test_held_out_checks_are_unknown_to_the_auditor():
    assert not HELD_OUT.keys() & CHECKS.keys()


def test_every_held_out_check_cites_a_verified_source():
    verified = (Path(__file__).parents[1] / "docs/research/verified/held-out-issue-types.md").read_text()
    for check in HELD_OUT:
        assert f"`{check}`" in verified


def test_held_out_findings_carry_their_title_and_tier():
    for binder in binder_dirs(V3, "all"):
        for e in load_truth(binder).expected:
            if e.check in HELD_OUT:
                assert (e.title, e.tier) == (HELD_OUT[e.check].title, int(HELD_OUT[e.check].tier))


def test_hazmat_is_held_out_of_dev_to_test_generalization():
    by_split = {
        split: {e.check for s in SPECS if s.split == split for e in load_truth(V3 / split / s.id).expected}
        for split in ("dev", "holdout")
    }
    assert "shipping.hazmat_training_lapsed" in by_split["holdout"] - by_split["dev"]
    assert {"delegation.sponsor_matrix_task", "ip.accountability_discrepancy"} <= by_split["dev"] & by_split["holdout"]

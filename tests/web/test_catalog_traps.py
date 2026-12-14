from oracle.synth.defects import TRAPS, WORLD_TRAPS
from oracle.synth.truth import defects as held_out
from oracle.web.catalog import TRAP_LABELS


def test_every_trap_has_a_short_label():
    traps = set(TRAPS) | set(WORLD_TRAPS) | set(held_out.TRAPS) | set(held_out.WORLD_TRAPS) | set(held_out.V4_TRAPS)
    assert set(TRAP_LABELS) == traps

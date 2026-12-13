from oracle.synth.defects import TRAPS, WORLD_TRAPS
from oracle.web.catalog import TRAP_LABELS


def test_every_trap_has_a_short_label():
    assert set(TRAP_LABELS) == set(TRAPS) | set(WORLD_TRAPS)

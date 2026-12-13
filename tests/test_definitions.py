import re
from pathlib import Path

from oracle.definitions import CHECKS, REQUIREMENTS, sources
from oracle.graph.requirements import RULES

CHECK_CODE = Path(__file__).parents[1] / "src" / "oracle" / "checks"


def test_ids_are_unique_and_each_check_has_one_requirement():
    assert len({r.id for r in REQUIREMENTS}) == len(REQUIREMENTS)
    assert sum(len(r.checks) for r in REQUIREMENTS) == len(CHECKS)


def test_every_rule_has_a_definition_and_every_defined_check_has_a_rule():
    assert sorted(rule.check for rule in RULES) == sorted(CHECKS)


def test_every_procedural_check_is_defined():
    named = {m for f in CHECK_CODE.glob("*.py") for m in re.findall(r'"([a-z0-9_]+\.[a-z0-9_]+)"', f.read_text())}
    assert named == set(CHECKS)


def test_every_definition_is_complete():
    for r in REQUIREMENTS:
        assert r.statement and r.evidence and r.chip.label and sources(r.id), r.id
        assert r.status == "checked" or r.id.startswith("planned."), r.id
        for check in r.checks:
            assert check.title and check.action.endswith(".") and sources(check.id), check.id

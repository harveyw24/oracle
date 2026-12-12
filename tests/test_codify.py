from datetime import date

from oracle.graph.codify import record_text, rule_text
from oracle.graph.contract import fact
from oracle.graph.requirements import RULES


def test_a_rule_reads_as_clauses_over_records():
    rule = next(r for r in RULES if r.check == "delegation.authorized_after_start")
    assert rule_text(rule) == (
        "violation delegation.authorized_after_start(?subject) :-\n"
        "  delegate(subject: ?subject, name: ?name, start: ?start, authorized_on: ?authorized_on, path: ?path)\n"
        "  ?authorized_on > ?start\n"
        "  evidence ?path\n"
        "  blocks_on ?start\n"
        '  message "{name} starts delegated duties on {start} but the PI authorized them on {authorized_on}"'
    )


def test_absent_clauses_nest_under_not():
    rule = next(r for r in RULES if r.check == "protocol.missing")
    assert rule_text(rule).splitlines()[1:5] == ["  study()", "  not {", "    protocol()", "  }"]


def test_a_record_prints_its_fields_in_order():
    record = fact("delegate", subject="person:ann", start=date(2026, 1, 2), tasks=("consent",), signed=True)
    assert record_text(record) == 'delegate(subject: "person:ann", start: 2026-01-02, tasks: ["consent"], signed: true)'

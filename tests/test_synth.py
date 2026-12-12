from collections import Counter
from datetime import date

import pytest

from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import Document, TrainingEntry, TrainingLog
from oracle.synth.dataset import SPECS, make
from oracle.synth.validate import violations


@pytest.mark.parametrize("spec", SPECS, ids=lambda spec: spec.id)
def test_rules_on_truth_reproduce_each_binders_expected_findings(spec):
    truth, _ = make(spec)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    found = Counter((f.check, f.subject) for f in audit(truth.documents, context))
    assert found == Counter((e.check, e.subject) for e in truth.expected)


def test_validator_rejects_training_after_the_audit_date():
    log = TrainingLog(entries=[TrainingEntry(name="Ann Lee", protocol_version="2.0", training_date=date(2026, 12, 20))])
    problems = violations([Document(path="training.pdf", facts=log)], as_of=date(2026, 12, 10))
    assert problems == ["training.pdf: entries[0].training_date 2026-12-20 is after the audit date 2026-12-10"]

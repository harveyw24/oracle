import hashlib
import json
from datetime import date

import pytest

from oracle.binder import add_working_days
from oracle.checks import audit
from oracle.context import AuditContext
from oracle.definitions import CHECKS, Tier
from oracle.documents import (
    DeviationEntry,
    DeviationLog,
    DocType,
    Document,
    IrbCorrespondenceLog,
    IrbSubmission,
    SponsorRequirements,
)
from oracle.extract import DESCRIPTIONS, FACT_MODELS, VARIANTS, classify_head, fact_schema
from oracle.graph.profiles import ProfileId
from oracle.graph.workflow import verify_binder

CHECK = "deviation.irb_submission_overdue"
CTX = AuditContext(as_of=date(2026, 12, 11), activation_date=date(2026, 12, 20))


def entry(ref, aware, category="Major", irb=None, occurred=None):
    return DeviationEntry(
        reference=ref, occurred=occurred or aware, aware=aware, category=category, irb_reference=irb, description=ref
    )


def submission(ref, submitted, summary):
    return IrbSubmission(reference=ref, submitted=submitted, type="Protocol deviation report", summary=summary)


def binder(entries, submissions, days=10, basis="working", category=None):
    docs = [
        Document(path="11/Deviation_Log.pdf", facts=DeviationLog(entries=entries)),
        Document(path="11/IRB_Log.pdf", facts=IrbCorrespondenceLog(entries=submissions)),
    ]
    if days:
        docs.append(
            Document(
                path="11/Plan.pdf",
                facts=SponsorRequirements(
                    deviation_report_days=days, deviation_report_day_basis=basis, deviation_report_category=category
                ),
            )
        )
    return docs


def found(documents):
    rules = [(f.check, f.message) for f in audit(documents, CTX) if f.check == CHECK]
    graph, _ = verify_binder(documents, CTX, ProfileId.US_IND)
    assert [(f.check, f.message) for f in graph if f.check == CHECK] == rules
    return rules


@pytest.mark.parametrize(
    ("start", "days", "due"),
    [
        (date(2026, 8, 31), 10, date(2026, 9, 14)),
        (date(2026, 8, 30), 1, date(2026, 8, 31)),
        (date(2026, 9, 4), 1, date(2026, 9, 7)),
        (date(2026, 9, 5), 5, date(2026, 9, 11)),
        (date(2026, 9, 7), 0, date(2026, 9, 7)),
    ],
)
def test_working_days_skip_weekends(start, days, due):
    assert add_working_days(start, days) == due


def test_late_submission_is_reported_with_dates():
    documents = binder(
        [entry("DV-005", date(2026, 8, 31), irb="IRB-S1140")],
        [submission("IRB-S1140", date(2026, 9, 15), "DV-005: worksheet")],
    )
    assert found(documents) == [
        (
            CHECK,
            "Major deviation DV-005 (DV-005) was reported to the IRB as IRB-S1140 on 2026-09-15, after the sponsor's "
            "window ended on 2026-09-14 (aware 2026-08-31)",
        )
    ]


def test_submission_on_the_due_date_is_on_time():
    documents = binder(
        [entry("DV-005", date(2026, 8, 31), irb="IRB-S1140")],
        [submission("IRB-S1140", date(2026, 9, 14), "DV-005")],
    )
    assert found(documents) == []


def test_calendar_days_count_every_day():
    documents = binder(
        [entry("DV-005", date(2026, 8, 31), irb="IRB-S1140")],
        [submission("IRB-S1140", date(2026, 9, 11), "DV-005")],
        basis="calendar",
    )
    assert [m for _, m in found(documents)] == [
        "Major deviation DV-005 (DV-005) was reported to the IRB as IRB-S1140 on 2026-09-11, after the sponsor's "
        "window ended on 2026-09-10 (aware 2026-08-31)"
    ]


def test_missing_submission_after_the_window_has_passed():
    documents = binder([entry("DV-015", date(2026, 10, 1), irb=None)], [])
    assert [m for _, m in found(documents)] == [
        "Major deviation DV-015 (DV-015) has no IRB submission, and the sponsor's window ended on 2026-10-15 "
        "(aware 2026-10-01)"
    ]


def test_a_dash_is_no_submission():
    assert len(found(binder([entry("DV-015", date(2026, 10, 1), irb="-")], []))) == 1


def test_summary_naming_the_reference_links_a_submission_the_log_leaves_blank():
    documents = binder(
        [entry("DV-015", date(2026, 10, 1))], [submission("IRB-S2000", date(2026, 10, 12), "DV-015: kit relabeled")]
    )
    assert found(documents) == []


def test_reference_prefix_does_not_link():
    documents = binder(
        [entry("DV-01", date(2026, 10, 1))], [submission("IRB-S2000", date(2026, 10, 12), "DV-015: kit relabeled")]
    )
    assert len(found(documents)) == 1


def test_minor_deviation_is_ignored():
    assert found(binder([entry("DV-001", date(2026, 8, 31), category="Minor")], [])) == []


def test_window_not_yet_elapsed_by_the_audit_date():
    assert found(binder([entry("DV-020", date(2026, 12, 4))], [])) == []
    assert len(found(binder([entry("DV-020", date(2026, 11, 26))], []))) == 1


def test_no_sponsor_window_no_check():
    assert found(binder([entry("DV-015", date(2026, 10, 1))], [], days=None)) == []


def test_two_sponsor_windows_that_differ_state_none():
    documents = binder([entry("DV-015", date(2026, 10, 1))], [])
    documents.append(Document(path="x.pdf", facts=SponsorRequirements(deviation_report_days=5)))
    assert found(documents) == []


def test_window_from_occurrence():
    documents = binder([entry("DV-006", date(2026, 9, 1), occurred=date(2026, 8, 15), irb="IRB-S1042")], [])
    documents[2].facts.deviation_report_from = "occurrence"
    documents[1].facts.entries.append(submission("IRB-S1042", date(2026, 9, 10), "DV-006"))
    assert len(found(documents)) == 1


def test_definition():
    check = CHECKS[CHECK]
    assert (check.tier, check.title) == (Tier.P1, "Major protocol deviation reported to the IRB late or not at all")


PINNED = {
    "v1": "869bca0ff6b7171854e59f69b674b35c633347812c7384e8c977d55561118daf",
    "v2": "d3ed186685226f86e894cf1cab21e8837705be1348bf28945142fa3f9e2941ae",
    "v3": "0a82d96d240b29330490214f086686faa3b5b63a51d9210112127936aa011b8d",
    "v4": "5dac45c44c180e5ecfc61dd2a74e84d7a04f86cc65e830ba2158ea22f521d89c",
    "v5": "e1f8cba22cc6c1ac64027aa9f5b5cbb6f700d764c86c68ae37c58fb263238398",
    "v5-medium": "36b1cd9b74b914ccfd00d415b9a5c426e78b2c50e81433ac135410c2fb36f512",
    "v5-batch": "a3fa1df92b9a9674ff6f1e96836d7a1aff04a7e0088f27577b7f472de06c1f72",
    "v5-firstpage": "e1f8cba22cc6c1ac64027aa9f5b5cbb6f700d764c86c68ae37c58fb263238398",
    "v5.1": "b320fbd903c36edd7dc740eff060c0c0c624f86bf17e1fa06dbb4d127309df9e",
    "v5.2": "a3c7ed4288fdf5bc7b175f801fed21d2463de81052b3cf02bfd024ee034065fc",
    "v5.3": "4b7a1b71405dcac8055f11621ae42bb7ca31c89ad1e93587844d4e0d719977f1",
}
NEW_TYPES = {DocType.DEVIATION_LOG, DocType.IRB_CORRESPONDENCE_LOG, DocType.TASK_CREDENTIAL, DocType.ACTIVITY_LOG}


def request_fingerprint(name):
    variant = VARIANTS[name]
    known = {**DESCRIPTIONS, **variant.descriptions, **variant.refinements}
    payload = {
        "head": classify_head(variant)[1],
        "refinements": {t.value: d for t, d in variant.refinements.items()},
        "refinable": sorted(t.value for t in variant.refinable),
        "system": variant.system,
        "prompt": variant.prompt,
        "effort": variant.effort,
        "batch": variant.batch,
        "schemas": {t.value: fact_schema(t, variant) for t in DocType if t not in NEW_TYPES and t in FACT_MODELS},
        "described": {t.value: variant.described(t) for t in DocType if t not in NEW_TYPES and t in known},
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


@pytest.mark.parametrize("name", PINNED)
def test_earlier_extraction_variants_keep_their_requests(name):
    assert request_fingerprint(name) == PINNED[name]


def test_v5_2_adds_the_two_types_and_the_window_fields():
    variant = VARIANTS["v5.2"]
    assert {DocType.DEVIATION_LOG, DocType.IRB_CORRESPONDENCE_LOG} <= set(variant.refinements)
    assert "deviation_report_days" in fact_schema(DocType.SPONSOR_REQUIREMENTS, variant)["properties"]
    assert "deviation_report_days" not in fact_schema(DocType.SPONSOR_REQUIREMENTS, VARIANTS["v5.1"])["properties"]
    assert (variant.system, variant.prompt, variant.batch) == (
        VARIANTS["v5.1"].system,
        VARIANTS["v5.1"].prompt,
        VARIANTS["v5.1"].batch,
    )

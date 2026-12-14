from datetime import date

import pytest

from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import (
    ActivityEntry,
    ActivityLog,
    CredentialRule,
    DelegationEntry,
    DelegationLog,
    DelegationTaskMatrix,
    DocType,
    Document,
    GcpCertificate,
    Role,
    SponsorRequirements,
    TaskCredential,
    TaskEligibility,
)
from oracle.extract import VARIANTS, fact_schema
from oracle.graph.profiles import ProfileId
from oracle.graph.workflow import verify_binder

LAPSED = "training.task_credential_lapsed"
NOT_DELEGATED = "delegation.log_entry_not_delegated"
CTX = AuditContext(as_of=date(2026, 10, 1), activation_date=date(2026, 10, 20))
RULE = CredentialRule(credential="central laboratory processing certificate", reissue_months=12)


def row(name, tasks, start=date(2026, 10, 1), end=None, role=Role.NURSE):
    return DelegationEntry(
        name=name, role=role, tasks=tasks, start_date=start, end_date=end, staff_signed=True, pi_authorized=True
    )


def cert(name, issued, expires=None, title="Central Laboratory Processing Certification"):
    return Document(
        path=f"05/{name}.pdf",
        facts=TaskCredential(person_name=name, credential=title, issued_date=issued, expiration_date=expires),
    )


def binder(entries, extra=(), rules=(RULE,)):
    docs = [Document(path="05/Delegation.pdf", facts=DelegationLog(entries=entries)), *extra]
    if rules:
        docs.append(Document(path="11/Plan.pdf", facts=SponsorRequirements(credential_rules=list(rules))))
    return docs


def found(documents, check):
    rules = [(f.subject, f.message) for f in audit(documents, CTX) if f.check == check]
    graph, _ = verify_binder(documents, CTX, ProfileId.US_IND)
    assert [(f.subject, f.message) for f in graph if f.check == check] == rules
    return rules


NURSES = [row("Kevin J. Frank, RN", ["J", "K"]), row("Emily K. Patel, RN", ["J", "K"])]


def test_credential_older_than_the_reissue_period_at_activation_is_lapsed():
    docs = binder(NURSES, [cert("Kevin J. Frank", date(2025, 10, 19)), cert("Emily K. Patel", date(2025, 10, 20))])
    assert found(docs, LAPSED) == [
        (
            "person:kevin-frank",
            "Kevin J. Frank, RN is delegated task K; the central laboratory processing certificate was issued "
            "2025-10-19 and is valid through 2026-10-19, before activation (the sponsor reissues it every 12 months)",
        )
    ]


def test_current_credential_is_clean_and_a_printed_earlier_expiry_wins():
    docs = binder(NURSES, [cert("Kevin J. Frank", date(2026, 6, 15)), cert("Emily K. Patel", date(2026, 6, 15))])
    assert found(docs, LAPSED) == []
    docs = binder(NURSES, [cert("Kevin J. Frank", date(2026, 6, 15), expires=date(2026, 9, 1))])
    assert [s for s, _ in found(docs, LAPSED)] == ["person:emily-patel", "person:kevin-frank"]


def test_missing_credential_is_reported():
    docs = binder([row("Kevin J. Frank, RN", ["K"])])
    assert found(docs, LAPSED) == [
        (
            "person:kevin-frank",
            "Kevin J. Frank, RN is delegated task K but has no central laboratory processing certificate on file",
        )
    ]


def test_newest_credential_counts():
    docs = binder(
        [row("Kevin J. Frank, RN", ["K"])],
        [cert("Kevin J. Frank", date(2024, 1, 1)), cert("Kevin J. Frank", date(2026, 5, 1))],
    )
    assert found(docs, LAPSED) == []


def test_person_not_delegated_the_task_needs_no_credential():
    assert found(binder([row("Kevin J. Frank, RN", ["J", "L"])]), LAPSED) == []


def test_ended_delegation_before_activation_needs_no_credential():
    assert found(binder([row("Kevin J. Frank, RN", ["K"], end=date(2026, 10, 10))]), LAPSED) == []


def test_credential_of_another_kind_does_not_count():
    gcp = Document(
        path="05/gcp.pdf", facts=GcpCertificate(person_name="Kevin J. Frank", completion_date=date(2026, 6, 1))
    )
    other = cert("Kevin J. Frank", date(2026, 6, 1), title="Hazardous materials shipping certificate")
    assert len(found(binder([row("Kevin J. Frank, RN", ["K"])], [gcp, other]), LAPSED)) == 1


def test_rule_not_stated_no_check():
    assert found(binder([row("Kevin J. Frank, RN", ["K"])], rules=()), LAPSED) == []
    assert (
        found(
            binder([row("Kevin J. Frank, RN", ["K"])], rules=(CredentialRule(credential="x", reissue_months=None),)),
            LAPSED,
        )
        == []
    )


def test_two_periods_for_one_credential_state_none():
    other = CredentialRule(credential=RULE.credential, reissue_months=6)
    assert found(binder([row("Kevin J. Frank, RN", ["K"])], rules=(RULE, other)), LAPSED) == []


def test_the_rules_task_wording_selects_the_task():
    rule = CredentialRule(credential="Device certificate", task="vital signs", reissue_months=12)
    assert len(found(binder([row("Kevin J. Frank, RN", ["J"])], rules=(rule,)), LAPSED)) == 1
    assert found(binder([row("Kevin J. Frank, RN", ["K"])], rules=(rule,)), LAPSED) == []


STAFF = [
    row("Christine D. Thompson, PharmD", ["M", "N"], role=Role.PHARMACIST),
    row("Alexandra K. Frye, PharmD", ["M"], start=date(2026, 10, 22), role=Role.PHARMACIST),
    row("Joseph R. Hernandez, RN", ["J", "K", "L"]),
    row("David K. Parker, CCRC", ["A", "G"], role=Role.COORDINATOR),
]
GCP = [
    Document(path=f"05/{n}.pdf", facts=GcpCertificate(person_name=n, completion_date=date(2026, 1, 1)))
    for n in ("Danielle J. Adams", "Dennis K. Pace")
]


def ip_log(*rows, kind="IP handling log", task=None):
    entries = [ActivityEntry(entry_date=d, performed_by=who, activity="Kit count") for d, who in rows]
    return Document(path="08/IP_Handling_Log.pdf", facts=ActivityLog(log_kind=kind, task=task, entries=entries))


def test_entry_by_someone_not_delegated_the_task_is_reported():
    docs = binder(
        STAFF, [ip_log((date(2026, 10, 26), "CDT"), (date(2026, 10, 26), "JRH"), (date(2026, 10, 27), "JRH"))]
    )
    assert found(docs, NOT_DELEGATED) == [
        (
            "person:joseph-hernandez",
            "Joseph R. Hernandez, RN made 2 entries in the IP handling log, the first on 2026-10-26 (Kit count), "
            "but is not delegated task M on that date",
        )
    ]


def test_entry_before_the_delegation_started_is_reported():
    docs = binder(STAFF, [ip_log((date(2026, 10, 21), "AKF"), (date(2026, 10, 22), "AKF"))], rules=())
    assert [m for _, m in found(docs, NOT_DELEGATED)] == [
        "Alexandra K. Frye, PharmD made an entry in the IP handling log, the first on 2026-10-21 (Kit count), but is "
        "not delegated task M on that date"
    ]


def test_names_are_matched_like_delegation_names():
    docs = binder(
        STAFF, [ip_log((date(2026, 10, 26), "Hernandez, Joseph"), (date(2026, 10, 26), "Christine Thompson"))]
    )
    assert [s for s, _ in found(docs, NOT_DELEGATED)] == ["person:joseph-hernandez"]


def test_initials_that_match_nobody_or_several_people_are_not_judged():
    staff = [*STAFF, row("Jane R. Hunter, RN", ["J"])]
    docs = binder(staff, [ip_log((date(2026, 10, 26), "ZZZ"), (date(2026, 10, 26), "JRH"))])
    assert found(docs, NOT_DELEGATED) == []


def test_initials_of_staff_known_only_from_other_records_are_judged():
    docs = binder(STAFF, [*GCP, ip_log((date(2026, 10, 26), "DJA"))])
    assert [s for s, _ in found(docs, NOT_DELEGATED)] == ["person:danielle-adams"]


def test_log_whose_task_the_legend_does_not_name_is_not_judged():
    assert found(binder(STAFF, [ip_log((date(2026, 10, 26), "JRH"), kind="Screening log")]), NOT_DELEGATED) == []


def test_the_log_may_name_its_task_by_code_and_a_sponsor_matrix_names_it_by_words():
    docs = binder(STAFF, [ip_log((date(2026, 10, 26), "JRH"), kind="Daily log", task="M")])
    assert len(found(docs, NOT_DELEGATED)) == 1
    matrix = Document(
        path="11/Matrix.pdf",
        facts=DelegationTaskMatrix(
            tasks=[TaskEligibility(code="M", task="Drug supply control", roles=[Role.PHARMACIST])]
        ),
    )
    docs = binder(STAFF, [matrix, ip_log((date(2026, 10, 26), "JRH"), kind="Drug supply log")])
    assert len(found(docs, NOT_DELEGATED)) == 1


@pytest.mark.parametrize(
    "title",
    [
        "Investigational product handling log",
        "INVESTIGATIONAL PRODUCT HANDLING LOG",
        "Investigational Drug Accountability Log",
        "Investigational Medicinal Products log",
        "IMP handling log",
    ],
)
def test_a_log_title_that_spells_out_investigational_product_names_the_ip_task(title):
    from oracle.binder import codes_for_activity
    from oracle.documents import TASKS

    assert codes_for_activity(title, TASKS) == {"M"}


def test_spelled_out_investigational_product_log_is_judged():
    docs = binder(STAFF, [ip_log((date(2026, 10, 26), "JRH"), kind="Investigational product handling log")])
    assert [s for s, _ in found(docs, NOT_DELEGATED)] == ["person:joseph-hernandez"]


def test_other_logs_still_name_no_task():
    from oracle.binder import codes_for_activity
    from oracle.documents import TASKS

    assert codes_for_activity("Temperature log: pharmacy refrigerator (2-8 C)", TASKS) == frozenset()
    assert codes_for_activity("Visitor log", TASKS) == frozenset()


def test_no_delegation_log_no_check():
    assert found([ip_log((date(2026, 10, 26), "JRH"))], NOT_DELEGATED) == []


def test_definitions():
    from oracle.definitions import CHECKS, Tier

    assert CHECKS[LAPSED].tier == Tier.P2
    assert CHECKS[NOT_DELEGATED].tier == Tier.P1
    assert CHECKS[LAPSED].title == "Staff delegated a task have no sponsor-required credential current at activation"
    assert CHECKS[NOT_DELEGATED].title == "Task log entry made by someone not delegated the task"


@pytest.mark.parametrize("name", ["v5", "v5.1", "v5.2"])
def test_earlier_variants_do_not_ask_for_the_new_fields(name):
    assert "credential_rules" not in fact_schema(DocType.SPONSOR_REQUIREMENTS, VARIANTS[name])["properties"]
    assert "CredentialRule" not in fact_schema(DocType.SPONSOR_REQUIREMENTS, VARIANTS[name]).get("$defs", {})


def test_v5_3_adds_the_types_and_the_rule_fields():
    variant = VARIANTS["v5.3"]
    assert {DocType.TASK_CREDENTIAL, DocType.ACTIVITY_LOG} <= set(variant.refinements)
    assert "credential_rules" in fact_schema(DocType.SPONSOR_REQUIREMENTS, variant)["properties"]
    assert VARIANTS["v5.2"].refinements.keys() < variant.refinements.keys()
    assert (variant.system, variant.prompt, variant.batch) == (
        VARIANTS["v5.2"].system,
        VARIANTS["v5.2"].prompt,
        VARIANTS["v5.2"].batch,
    )


def test_agent_v5_5_uses_extraction_v5_3_over_v5_4():
    from dataclasses import replace

    from oracle.agents import AGENTS

    new, old = AGENTS["v6.6"], AGENTS["v6.5"]
    assert (new.base, new.extraction) == ("v6.5", "v5.3")
    assert (
        replace(new, name=old.name, base=old.base, title=old.title, extraction=old.extraction, changes=old.changes)
        == old
    )

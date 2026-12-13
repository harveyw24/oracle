from oracle.agents import AGENTS
from oracle.binder import normalize_document
from oracle.documents import Agreement, DelegationLog, Document, Other, Signature
from oracle.extract import VARIANTS, fact_schema
from oracle.harness import answer_type, assign_findings, reinstate


def test_a_name_with_a_date_is_signed_and_a_blank_line_is_not():
    named = Document(
        path="a.pdf",
        facts=Agreement(
            institution_signature=Signature(signed=False, signer="Ann Lee", signed_date="2026-01-02"),
            counterparty_signature=Signature(signed=False),
        ),
    )
    facts = normalize_document(named).facts
    assert facts.institution_signature.signed and not facts.counterparty_signature.signed


def test_a_delegation_log_with_no_entries_is_no_log():
    assert isinstance(normalize_document(Document(path="d.pdf", facts=DelegationLog())).facts, Other)


def test_the_schema_variant_changes_the_signature_description_only_for_v2():
    from oracle.documents import DocType

    plain = fact_schema(DocType.AGREEMENT)["$defs"]["Signature"]["properties"]["signed"]["description"]
    sharper = fact_schema(DocType.AGREEMENT, VARIANTS["v2"])["$defs"]["Signature"]["properties"]["signed"][
        "description"
    ]
    assert "printed or italic name" in sharper and "printed or italic name" not in plain


def test_the_issue_cap_follows_the_version_and_its_prompt():
    assert answer_type(AGENTS["v3"]).model_json_schema()["properties"]["issues"]["maxItems"] == 10
    assert answer_type(AGENTS["v4"]).model_json_schema()["properties"]["issues"]["maxItems"] == 20
    assert "at most 20 issues" in AGENTS["v4"].instructions()
    assert "older CV" not in AGENTS["v4"].instructions()


def finding(rank, check, subject):
    return {
        "rank": rank,
        "check": check,
        "subject": subject,
        "message": f"{check} {subject}",
        "severity": "critical",
        "documents": [],
    }


def test_reinstate_keeps_unrejected_findings_in_engine_order(tmp_path):
    findings = [finding(1, "cv.stale", "person:ann-lee"), finding(2, "cv.stale", "person:bo-kim")]
    kept = [{"title": "Bo Kim CV is stale", "check": "cv.stale", "severity": "x", "documents": []}]
    assert assign_findings(kept, findings)[0]["subject"] == "person:bo-kim"
    issues, log = reinstate(tmp_path, kept, findings, [], 20)
    assert [i["title"] for i in issues] == ["cv.stale person:ann-lee", "Bo Kim CV is stale"]
    assert len(log["reinstated"]) == 1
    rejection = {
        "check": "cv.stale",
        "subject": "person:ann-lee",
        "reason": "x",
        "citation": {"path": "none.pdf", "page": 1, "quote": "q"},
    }
    again, log = reinstate(tmp_path, kept, findings, [rejection], 20)
    assert len(again) == 2 and not log["rejections"][0]["accepted"]

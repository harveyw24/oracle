from datetime import date
from pathlib import Path

from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from oracle.agents import AGENTS, LATER_FIELDS
from oracle.context import AuditContext
from oracle.documents import Document, Other
from oracle.findings import CHECKS
from oracle.graph.profiles import ProfileId
from oracle.harness import (
    TIER_SEVERITY,
    Binder,
    TieredIssue,
    answer_type,
    ceiling,
    reinstate,
    run_session,
    settle,
    tool_definitions,
)

V6_1 = AGENTS["v6.1"]


def check_of(tier: str) -> str:
    return next(check for check, definition in CHECKS.items() if definition.tier.name == tier)


def finding(rank, check, subject):
    return {
        "rank": rank,
        "check": check,
        "subject": subject,
        "message": f"{check} {subject}",
        "severity": TIER_SEVERITY[CHECKS[check].tier.name],
        "documents": [],
    }


def binder(tmp_path: Path) -> Binder:
    return Binder(
        root=tmp_path,
        context=AuditContext(as_of=date(2027, 1, 4), activation_date=date(2027, 1, 18)),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=tmp_path / "cache",
        documents=[Document(path="note.pdf", facts=Other())],
    )


def test_versions_before_v6_1_keep_their_manifest_fields():
    for name in ("v1", "v6"):
        assert not LATER_FIELDS & set(AGENTS[name].manifest())
    stated = V6_1.manifest()
    assert stated["max_issues"] == 40 and stated["max_session_usd"] == 3.0 and stated["timeout_seconds"] == 900
    assert AGENTS["v6.1"].parent == "v6" and AGENTS["v6.2"].parent == "v6.1"


def test_the_v6_1_prompt_takes_its_issue_limit_from_the_version():
    text = V6_1.instructions()
    assert "{max_issues}" not in text and "at most 40," in text
    assert "20" not in text.split("WORLD MODEL")[0]


def test_the_v5_answer_has_an_overview_a_count_and_tiered_issues():
    schema = answer_type(V6_1).model_json_schema()
    assert {"overview", "total_found", "truncated"} <= set(schema["required"])
    assert schema["properties"]["issues"]["maxItems"] == 40
    assert schema["$defs"]["TieredIssue"]["properties"]["tier"]["enum"] == ["P0", "P1", "P2", "P3"]
    review = next(tool for tool in tool_definitions(V6_1) if tool["name"] == "review_issues")
    assert "TieredIssue" in str(review["parameters"])


def test_a_check_keeps_its_catalog_tier_and_a_model_tier_sets_the_severity():
    check = check_of("P0")
    issues = [
        TieredIssue(title="a", tier="P3", documents=[], check=check),
        TieredIssue(title="b", tier="P2", documents=[], check=None),
        TieredIssue(title="c", tier="P1", documents=[], check="made.up"),
    ]
    rows = settle(issues, 40)
    assert [(r["tier"], r["severity"], r["check"]) for r in rows] == [
        ("P0", "blocker", check),
        ("P2", "important", None),
        ("P1", "critical", None),
    ]


def test_order_is_by_tier_with_reinstated_findings_last_in_their_tier(tmp_path):
    p0, p1 = check_of("P0"), check_of("P1")
    findings = [finding(1, p0, "study"), finding(2, p1, "person:ann-lee"), finding(3, p1, "person:bo-kim")]
    kept = [
        {"title": "own P2", "tier": "P2", "severity": "important", "check": None, "documents": []},
        {"title": f"{p1} person:bo-kim", "tier": "P1", "severity": "critical", "check": p1, "documents": []},
        {"title": "own P1", "tier": "P1", "severity": "critical", "check": None, "documents": []},
    ]
    issues, log = reinstate(tmp_path, kept, findings, [], 40, by_tier=True)
    assert [i["title"] for i in issues] == [
        f"{p0} study",
        f"{p1} person:bo-kim",
        "own P1",
        f"{p1} person:ann-lee",
        "own P2",
    ]
    capped, log = reinstate(tmp_path, kept, findings, [], 2, by_tier=True)
    assert [i["tier"] for i in capped] == ["P0", "P1"] and log["over_limit"][-1] == "own P2"


def test_a_failed_session_falls_back_to_the_ranked_checks(tmp_path):
    def broken(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise RuntimeError("no answer")

    session = run_session(binder(tmp_path), FunctionModel(broken), "task", version=V6_1)
    assert session["error"] and session["report"]["agent_incomplete"]
    assert session["report"]["agent_error"] == session["error"]
    assert session["findings"] and all(f["check"] in CHECKS for f in session["findings"])
    tiers = [f["tier"] for f in session["findings"]]
    assert tiers == sorted(tiers)


def test_a_v5_session_reports_overview_count_and_reinstated_checks(tmp_path):
    def scripted(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        returns = [part for message in messages for part in message.parts if isinstance(part, ToolReturnPart)]
        if not returns:
            return ModelResponse(parts=[ToolCallPart("run_checks", {})])
        output = {"overview": "Nothing is filed.", "issues": [], "total_found": 0, "truncated": False}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, output)])

    session = run_session(binder(tmp_path), FunctionModel(scripted), "task", version=V6_1)
    assert session["error"] is None and session["report"]["overview"] == "Nothing is filed."
    assert not session["report"]["agent_incomplete"]
    assert session["findings"] and session["report"]["total_found"] >= len(session["findings"])
    assert session["report"]["truncated"] == (len(session["checks_at_end"]) > 40)


def test_a_version_limit_caps_the_caller():
    assert ceiling(None, None, 40) == 40
    assert ceiling(5, 60, 40) == 5 and ceiling(None, 60, 40) == 60 and ceiling(3.0, 2.0, 1.0) == 2.0

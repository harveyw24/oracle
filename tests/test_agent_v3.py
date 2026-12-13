import json
from ast import literal_eval
from pathlib import Path

from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from oracle import review
from oracle.agents import AGENTS, V3, parse_spec
from oracle.calibrate import TASK, agent_manifest
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.graph.profiles import ProfileId
from oracle.harness import Binder, run_session
from oracle.synth.dataset import load_truth

HARD_03 = Path("data/hard/hard-03")
LOG = "Tab 07 - Delegation of Authority/Signature and Delegation Log.pdf"
LICENSE = "Tab 06 - Study Personnel/Licenses/William Morgan License.pdf"
LATE = ("delegation.authorized_after_start", "person:tara-sandoval")


def misread_binder() -> Binder:
    """hard-03's true documents, except the PI authorization date for Tara Sandoval was misread as her start date."""
    truth = load_truth(HARD_03)
    documents = [Document.model_validate(d.model_dump()) for d in truth.documents]
    log = next(d for d in documents if d.path == LOG)
    log.facts.entries[1].pi_authorized_on = log.facts.entries[1].start_date
    return Binder(
        root=HARD_03 / "binder",
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=Path("unused"),
        documents=documents,
    )


def returns(messages: list[ModelMessage]) -> list[ToolReturnPart]:
    return [part for message in messages for part in message.parts if isinstance(part, ToolReturnPart)]


DRAFT = [
    {"title": "Tara D. Sandoval started before the PI authorized her", "severity": "warning", "documents": [LOG],
     "check": LATE[0]},
    {"title": "William Morgan's medical license expires at activation", "severity": "warning", "documents": [LICENSE],
     "check": None, "evidence": [{"path": LICENSE, "page": 1, "quote": "a sentence the page does not contain"}]},
    {"title": "Delegation log lists task codes for each person", "severity": "warning", "documents": [LOG],
     "check": None, "evidence": [{"path": LOG, "page": 1, "quote": "Sandoval WKM 2026-11-04"}]},
    {"title": "The binder looks untidy", "severity": "important", "documents": [], "check": None},
]  # fmt: skip


def scripted(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    done = returns(messages)
    if len(done) == 0:
        return ModelResponse(parts=[ToolCallPart("run_checks", {})])
    if len(done) == 1:
        arguments = {"path": LOG, "field": "entries.1.pi_authorized_on", "value": "2026-11-04", "quote": "nowhere"}
        return ModelResponse(parts=[ToolCallPart("correct_fact", arguments)])
    if len(done) == 2:
        arguments = {"path": LOG, "field": "entries.1.pi_authorized_on", "value": "2026-11-04",
                     "quote": "Tara D.\nSandoval WKM 2026-11-04"}  # fmt: skip
        return ModelResponse(parts=[ToolCallPart("correct_fact", arguments)])
    if len(done) == 3:
        return ModelResponse(parts=[ToolCallPart("review_issues", {"issues": DRAFT})])
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"issues": DRAFT})])


def test_v3_corrects_a_misread_fact_reviews_the_draft_and_cites_evidence():
    binder = misread_binder()
    assert LATE not in {(f.check, f.subject) for f in binder.findings()}

    trace = run_session(binder, FunctionModel(scripted), TASK, request_limit=8, version=V3)

    assert trace["error"] is None
    assert trace["agent_version"] == "v3"
    assert [c["tool"] for c in trace["tool_calls"]] == ["run_checks", "correct_fact", "correct_fact", "review_issues"]
    assert "quote is not in" in trace["tool_calls"][1]["result"]

    [correction] = trace["corrections"]
    assert (correction["old"], correction["new"], correction["page"]) == ("2026-10-29", "2026-11-04", 1)
    assert [(f["check"], f["subject"]) for f in correction["findings_added"]] == [LATE]
    assert LATE in {(f["check"], f["subject"]) for f in trace["checks_at_end"]}

    statuses = [row["status"] for row in literal_eval(trace["tool_calls"][3]["result"])]
    assert statuses == ["check_confirmed", "possible_repeat", "cited", "needs_citation"]

    late, cited = trace["findings"]
    assert (late["check"], late["severity"]) == (LATE[0], "critical")
    assert late["evidence"][0]["page"] == 1 and "Sandoval" in late["evidence"][0]["quote"]
    assert late["requirement"]["statement"] and late["requirement"]["source"]
    assert cited["check"] is None and cited["evidence"][0]["page"] == 1
    assert [d["title"] for d in trace["dropped"]] == [DRAFT[1]["title"], DRAFT[3]["title"]]


class Verifier:
    name = "fake"

    def __init__(self):
        self.prompts = []

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        self.prompts.append(prompt)
        return {"verdicts": [{"index": 1, "keep": False, "reason": "file name only", "quote": None}]}


def test_verifier_pass_drops_model_only_issues_and_keeps_checked_ones():
    issues = [
        {"title": "late authorization", "severity": "critical", "documents": [LOG], "check": LATE[0]},
        {"title": "the only 1572 is a draft", "severity": "warning", "documents": [LOG], "check": None},
    ]
    verifier = Verifier()
    kept, record = review.verify_pass(verifier, HARD_03 / "binder", issues, [])
    assert kept == issues[:1]
    assert record["dropped"] == ["the only 1572 is a draft"]
    assert "SITE SIGNATURE AND DELEGATION OF AUTHORITY LOG" in verifier.prompts[0]
    assert review.verify_pass(verifier, HARD_03 / "binder", issues[:1], [])[0] == issues[:1]
    assert len(verifier.prompts) == 1


def test_quotes_are_found_across_line_breaks_and_refused_elsewhere():
    root = HARD_03 / "binder"
    assert review.find_quote(root, LOG, "Michelle K.  Padilla WKM 2026-10-20") == 1
    assert review.find_quote(root, LOG, "Padilla was never authorized") is None
    assert review.find_quote(root, "../truth.json", "anything") is None


def test_agent_specs_name_immutable_versions():
    assert parse_spec("agent:claude:claude-haiku-5-5") == (AGENTS["v1"], "claude:claude-haiku-5-5")
    assert parse_spec("agent+onto:claude:claude-haiku-5-5")[0].name == "v2"
    assert parse_spec("agent-v3:claude:claude-haiku-5-5") == (V3, "claude:claude-haiku-5-5")
    assert parse_spec("agent-v9:claude:x") is None and parse_spec("claude:claude-haiku-5-5") is None
    manifest = agent_manifest(["agent-v3:claude:claude-haiku-5-5", "claude:claude-haiku-5-5"])
    [entry] = manifest.values()
    assert json.loads(json.dumps(manifest)) == manifest
    assert entry["name"] == "v3" and entry["parent"] == "v2" and entry["changes"]
    assert "correct_fact" in entry["tools"] and len(entry["prompt_sha256"]) == 64
    assert AGENTS["v2"].instructions().startswith(AGENTS["v1"].instructions())


def test_review_sources_show_the_page_row_behind_a_check_issue():
    finding = {"check": LATE[0], "subject": LATE[1], "message": "starts on 2026-10-29, authorized on 2026-11-04",
               "documents": [LOG]}  # fmt: skip
    issue = {"title": "Tara D. Sandoval was authorized late", "check": LATE[0]}
    [plain] = review.review(HARD_03 / "binder", [issue], [finding])
    [sourced] = review.review(HARD_03 / "binder", [issue], [finding], sources=True)
    assert plain["notes"] == []
    assert "Sandoval" in sourced["notes"][0] and "2026-11-04" in sourced["notes"][0]
    assert AGENTS["v3.1"].review_sources and not V3.review_sources

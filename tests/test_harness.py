import json
from pathlib import Path

from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from oracle.agents import V1
from oracle.calibrate import TASK
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.graph.profiles import ProfileId
from oracle.harness import Binder, answer_type, run_session
from oracle.synth.dataset import load_truth

D11 = Path("data/dev/d11")


def scripted(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    returns = [part for message in messages for part in message.parts if isinstance(part, ToolReturnPart)]
    if not returns:
        return ModelResponse(parts=[ToolCallPart("run_checks", {})])
    late = next(f for f in returns[0].content if f["check"] == "delegation.authorized_after_start")
    output = {
        "issues": [
            {"title": late["message"], "severity": "warning", "documents": late["documents"], "check": late["check"]},
            {"title": "Expired fire extinguisher", "severity": "blocker", "documents": [], "check": "made.up"},
        ]
    }
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, output)])


def test_agent_runs_checks_and_code_settles_check_severities():
    truth = load_truth(D11)
    binder = Binder(
        root=D11 / "binder",
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=Path("unused"),
        documents=[Document.model_validate(d.model_dump()) for d in truth.documents],
    )
    trace = run_session(binder, FunctionModel(scripted), TASK, request_limit=5)
    assert trace["error"] is None
    assert [(f["severity"], f["check"]) for f in trace["findings"]] == [
        ("critical", "delegation.authorized_after_start"),
        ("blocker", None),
    ]
    assert trace["tool_calls"][0]["tool"] == "run_checks"
    assert trace["num_turns"] == 2


def test_first_chat_question_gets_a_reply_with_audit_findings_and_live_activity():
    truth = load_truth(D11)
    binder = Binder(
        root=D11 / "binder",
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=Path("unused"),
        documents=truth.documents,
    )
    events = []

    def answer(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        response = scripted(messages, info)
        (call,) = response.parts
        if isinstance(call, ToolCallPart) and call.tool_name != "run_checks":
            call.args = {**call.args_as_dict(), "reply": "Confirm the delegation authorization first."}
        return response

    trace = run_session(
        binder,
        FunctionModel(answer),
        TASK,
        request_limit=5,
        audit_reply=True,
        activity=lambda kind, label: events.append((kind, label)),
    )
    assert trace["error"] is None
    assert trace["reply"] == "Confirm the delegation authorization first."
    assert trace["findings"][0]["check"] == "delegation.authorized_after_start"
    assert events == [
        ("model", "Waiting for the model"),
        ("tool", "Running binder checks"),
        ("model", "Waiting for the model"),
    ]
    assert "reply" not in answer_type(V1).model_json_schema()["properties"]


def test_pydantic_session_logs_every_model_call_and_the_inputs_sent():
    truth = load_truth(D11)
    binder = Binder(
        root=D11 / "binder",
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=Path("unused"),
        documents=[Document.model_validate(d.model_dump()) for d in truth.documents],
    )
    session = run_session(binder, FunctionModel(scripted), TASK, request_limit=5)
    assert [call["tools"] for call in session["model_calls"]] == [["run_checks"], []]
    assert all(call["input_tokens"] for call in session["model_calls"])
    (usage,) = session["model_usage"].values()
    assert usage["inputTokens"] == sum(call["input_tokens"] for call in session["model_calls"])
    assert [t["name"] for t in session["tool_definitions"]][0] == "run_checks"
    assert session["system_prompt"].startswith("You audit a US clinical-trial site")


def test_follow_up_turn_resumes_the_prior_messages_and_answers_with_a_reply():
    truth = load_truth(D11)
    binder = Binder(
        root=D11 / "binder",
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=Path("unused"),
        documents=[Document.model_validate(d.model_dump()) for d in truth.documents],
    )
    audit = run_session(binder, FunctionModel(scripted), TASK, request_limit=5)
    seen = []

    def answer(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        seen.append(messages)
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"reply": "It lapses first."})])

    follow = run_session(
        binder, FunctionModel(answer), TASK, follow_up="Why first?", resume={"messages": audit["messages"]}
    )
    assert follow["reply"] == "It lapses first." and follow["findings"] == []
    assert len(seen[0]) > 1 and "Planned site activation date" in json.dumps(audit["messages"][0])
    assert follow["messages"][: len(audit["messages"])] == audit["messages"]
    assert follow["tool_calls"] == [] and len(follow["messages"]) > len(audit["messages"])
    assert follow["answer_schema"]["title"] == "Reply"


def test_codex_ollama_and_anthropic_chat_models_are_built_without_calling_them(monkeypatch):
    from oracle.harness import pydantic_model

    codex, settings = pydantic_model("codex:gpt-5.6-terra@medium", None)
    assert codex.model_name == "gpt-5.6-terra" and settings["thinking"] == "medium"
    monkeypatch.setattr("oracle.harness.ollama_models", lambda *args, **kwargs: ["qwen3:8b-oracle-ctx32k"])
    local, _ = pydantic_model("ollama:qwen3:8b", None)
    assert local.model_name == "qwen3:8b-oracle-ctx32k"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    hosted, _ = pydantic_model("anthropic:claude-haiku-5-5", None)
    assert hosted.model_name == "claude-haiku-5-5"


def test_chat_findings_come_only_from_a_turn_that_ran_the_checks():
    from oracle.agents import AGENTS

    truth = load_truth(D11)

    def binder() -> Binder:
        return Binder(
            root=D11 / "binder",
            context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
            profile=ProfileId.US_IND,
            extraction_model="unused",
            cache=Path("unused"),
            documents=[Document.model_validate(d.model_dump()) for d in truth.documents],
        )

    def greet(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        issue = {"title": "Guessed issue", "severity": "blocker", "documents": [], "tier": "P0"}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"reply": "Hello.", "issues": [issue]})])

    def audit(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        response = scripted(messages, info)
        (call,) = response.parts
        if call.tool_name != "run_checks":
            call.args = {"reply": "Fix the delegation first.", "issues": []}
        return response

    version = AGENTS["v7"]
    hello = run_session(binder(), FunctionModel(greet), "The coordinator says: Hi", version=version, chat="<chat/>")
    assert hello["error"] is None and hello["reply"] == "Hello." and hello["findings"] == []
    assert hello["system_prompt"] == f"<chat/>\n\n{version.instructions()}"
    assert set(hello["answer_schema"]["required"]) == {"reply"}
    plain = FunctionModel(lambda messages, info: ModelResponse(parts=[TextPart("Hi there.")]))
    texted = run_session(binder(), plain, "The coordinator says: Hi", version=version, chat="<chat/>")
    assert texted["error"] is None and texted["reply"] == "Hi there." and texted["findings"] == []
    fixes = run_session(
        binder(), FunctionModel(audit), "The coordinator says: What to fix?", version=version, chat="<chat/>"
    )
    assert fixes["reply"] == "Fix the delegation first."
    assert "delegation.authorized_after_start" in {f["check"] for f in fixes["findings"]}
    assert run_session(binder(), FunctionModel(scripted), TASK, version=version)["system_prompt"] == (
        version.instructions()
    )


def ocr_binder(root: Path, scanned: bool) -> Binder:
    import pymupdf

    from oracle.synth.scan import rasterize

    source = pymupdf.open()
    source.new_page().insert_text((72, 100), "CERTIFICATE OF CALIBRATION\nAsset ID FRZ-659", fontsize=18)
    path = root / "doc.pdf"
    source.save(path)
    if scanned:
        rasterize(path)
    truth = load_truth(D11)
    return Binder(
        root=root,
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=root.parent / "cache",
    )


def statuses(binder: Binder, monkeypatch) -> list[str]:
    import pytest

    from oracle import harness
    from oracle.agents import AGENTS
    from oracle.extract import VARIANTS

    def stop(*args, **kwargs):
        raise RuntimeError("stop")

    monkeypatch.setattr(harness, "run_pydantic", stop)
    seen: list[str] = []
    version = next(v for v in AGENTS.values() if VARIANTS[v.extraction].ocr)
    with pytest.raises(RuntimeError, match="stop"):
        harness.run_session(binder, "ollama:x", TASK, version=version, activity=lambda kind, label: seen.append(label))
    return seen


def test_searchable_pdf_status_is_reported_only_when_a_page_needs_a_text_layer(tmp_path, monkeypatch):
    (tmp_path / "text").mkdir()
    assert "Preparing searchable PDFs" not in statuses(ocr_binder(tmp_path / "text", scanned=False), monkeypatch)
    (tmp_path / "scan").mkdir()
    scan = ocr_binder(tmp_path / "scan", scanned=True)
    assert statuses(scan, monkeypatch).count("Preparing searchable PDFs") == 1
    assert "Preparing searchable PDFs" not in statuses(scan, monkeypatch)

from pathlib import Path

from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from oracle.calibrate import TASK
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.graph.profiles import ProfileId
from oracle.harness import Binder, run_session
from oracle.synth.dataset import load_truth

HARD_03 = Path("data/hard/hard-03")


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
    truth = load_truth(HARD_03)
    binder = Binder(
        root=HARD_03 / "binder",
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


def test_pydantic_session_logs_every_model_call_and_the_inputs_sent():
    truth = load_truth(HARD_03)
    binder = Binder(
        root=HARD_03 / "binder",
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

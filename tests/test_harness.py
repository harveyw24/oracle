from pathlib import Path

from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from oracle.context import AuditContext
from oracle.documents import Document
from oracle.graph.profiles import ProfileId
from oracle.harness import Binder, run
from oracle.synth.dataset import load_truth

HARD_03 = Path("data/hard/hard-03")


def scripted(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    returns = [part for message in messages for part in message.parts if isinstance(part, ToolReturnPart)]
    if not returns:
        return ModelResponse(parts=[ToolCallPart("run_checks", {})])
    late = next(f for f in returns[0].content if f["check"] == "delegation.authorized_after_start")
    output = {
        "issues": [
            {"title": "Expired fire extinguisher", "severity": "blocker", "documents": [], "check": None},
            {"title": late["message"], "severity": "warning", "documents": late["documents"], "check": late["check"]},
        ]
    }
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, output)])


def test_oracle_arm_runs_checks_and_code_ranks_the_answer():
    truth = load_truth(HARD_03)
    binder = Binder(
        root=HARD_03 / "binder",
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="unused",
        cache=Path("unused"),
        documents=[Document.model_validate(d.model_dump()) for d in truth.documents],
    )
    trace = run(binder, arm="oracle", model=FunctionModel(scripted), effort=None, request_limit=5)
    assert trace["error"] is None
    assert [(f["severity"], f["check"]) for f in trace["findings"]] == [
        ("blocker", None),
        ("critical", "delegation.authorized_after_start"),
    ]
    assert trace["usage"]["requests"] == 2

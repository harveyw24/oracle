"""Our own audit agent: one chat prompt, a per-arm model and toolset, deterministic ranking, and a full trace."""

import argparse
import json
import os
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext, capture_run_messages
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic_ai.models import Model
from pydantic_ai.settings import ModelSettings
from pydantic_ai.toolsets import FunctionToolset
from pydantic_ai.usage import UsageLimits

from oracle.calibrate import MAX_FINDINGS, TASK
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.extract import Cached, extract_binder, read_pdf
from oracle.findings import CHECKS
from oracle.graph.profiles import ProfileId
from oracle.graph.workflow import verify_binder
from oracle.llm import connect

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")
PAGE_CHARS = 8000
SEVERITIES = ("blocker", "critical", "important", "warning")
TIER_SEVERITY = {"P0": "blocker", "P1": "critical", "P2": "important", "P3": "warning"}

INSTRUCTIONS = {
    "raw": "You review clinical-trial site regulatory binders. Use the tools to read the binder before answering.",
    "oracle": (
        "You review clinical-trial site regulatory binders. Call run_checks first: it extracts every document and "
        "runs the deterministic activation checks. Report its findings, citing their check ids. Read documents only "
        "to confirm a finding or to look for problems the checks cannot see; mark those with no check id."
    ),
}


class Issue(BaseModel):
    title: str = Field(description="One sentence naming the person, record or version affected")
    severity: Literal["blocker", "critical", "important", "warning"]
    documents: list[str] = Field(description="Binder files that show the issue")
    check: str | None = Field(None, description="Check id from run_checks, if the issue came from it")


class Answer(BaseModel):
    issues: list[Issue] = Field(max_length=MAX_FINDINGS)


class NoCalls:
    """Stands in for the extraction model so a run uses cached extractions only."""

    def __init__(self, name: str) -> None:
        self.name = name

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        raise RuntimeError(f"{self.name}: extraction not cached and live extraction is off")


@dataclass
class Binder:
    root: Path
    context: AuditContext
    profile: ProfileId
    extraction_model: str
    cache: Path
    live_extraction: bool = False
    documents: list[Document] | None = field(default=None, repr=False)

    def path(self, relative: str) -> Path:
        resolved = (self.root / relative).resolve()
        if not resolved.is_relative_to(self.root.resolve()) or resolved.suffix.lower() != ".pdf":
            raise ValueError("Give a PDF path relative to the binder")
        return resolved

    def extracted(self) -> list[Document]:
        if self.documents is None:
            llm = connect(self.extraction_model) if self.live_extraction else NoCalls(self.extraction_model)
            self.documents = extract_binder(Cached(llm, self.cache), self.root, workers=8).documents
        return self.documents


def list_documents(ctx: RunContext[Binder]) -> list[str]:
    """List every PDF in the binder, relative to its root."""
    return sorted(p.relative_to(ctx.deps.root).as_posix() for p in ctx.deps.root.rglob("*.pdf"))


def read_document(ctx: RunContext[Binder], path: str, page: int = 1) -> str:
    """Read one PDF's text, PAGE_CHARS characters per page. Pages count from 1."""
    text = read_pdf(ctx.deps.path(path))
    pages = max(1, -(-len(text) // PAGE_CHARS))
    chunk = text[(page - 1) * PAGE_CHARS : page * PAGE_CHARS]
    return f"[{path} page {page} of {pages}]\n{chunk}"


def run_checks(ctx: RunContext[Binder]) -> list[dict]:
    """Extract every document and run the deterministic activation checks. Returns findings with check ids."""
    findings, _ = verify_binder(ctx.deps.extracted(), ctx.deps.context, ctx.deps.profile)
    return [
        {
            "check": f.check,
            "severity": TIER_SEVERITY[CHECKS[f.check].tier.name],
            "subject": f.subject,
            "message": f.message,
            "documents": f.evidence,
        }
        for f in findings
    ]


def get_facts(ctx: RunContext[Binder], path: str) -> dict:
    """Return the facts extracted from one document, to compare against its text."""
    for document in ctx.deps.extracted():
        if document.path == path:
            return document.facts.model_dump(mode="json")
    raise ValueError(f"No extracted document at {path}")


TOOLSETS = {
    "raw": FunctionToolset([list_documents, read_document]),
    "oracle": FunctionToolset([list_documents, read_document, run_checks, get_facts]),
}


def model_for(spec: str, effort: str | None) -> tuple[Model, ModelSettings]:
    provider, _, name = spec.partition(":")
    settings = ModelSettings(thinking=effort) if effort else ModelSettings()
    if provider == "ollama":
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.ollama import OllamaProvider

        base = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        return OpenAIChatModel(name, provider=OllamaProvider(base_url=f"{base}/v1")), settings
    if provider == "codex":
        from pydantic_ai.models.openai_codex import OpenAICodexModel

        return OpenAICodexModel(name), settings
    if provider == "claude":
        from pydantic_ai.models.anthropic import AnthropicModel

        return AnthropicModel(name), settings
    raise ValueError(f"model spec must start with ollama:, codex: or claude:, got {spec!r}")


def rank(answer: Answer) -> list[Issue]:
    """Code decides: a known check keeps its catalogued severity, and issues sort by severity, checks first."""
    issues = [
        issue.model_copy(update={"severity": TIER_SEVERITY[CHECKS[issue.check].tier.name]})
        if issue.check in CHECKS
        else issue.model_copy(update={"check": None})
        for issue in answer.issues
    ]
    return sorted(issues, key=lambda issue: (SEVERITIES.index(issue.severity), issue.check is None))


def run(binder: Binder, *, arm: str, model: str | Model, effort: str | None, request_limit: int) -> dict:
    llm, settings = (model, ModelSettings()) if isinstance(model, Model) else model_for(model, effort)
    agent = Agent(llm, deps_type=Binder, output_type=Answer, instructions=INSTRUCTIONS[arm], toolsets=[TOOLSETS[arm]])
    prompt = (
        f"Today's date: {binder.context.as_of.isoformat()}\n"
        f"Planned site activation date: {binder.context.activation_date.isoformat()}\n\n{TASK}"
    )
    started = time.monotonic()
    error, result = None, None
    with capture_run_messages() as messages:
        try:
            result = agent.run_sync(
                prompt, deps=binder, model_settings=settings, usage_limits=UsageLimits(request_limit=request_limit)
            )
        except Exception as failure:
            error = f"{type(failure).__name__}: {failure}"
    usage = result.usage if result else None
    return {
        "arm": arm,
        "model": model if isinstance(model, str) else llm.model_name,
        "effort": effort,
        "prompt": prompt,
        "seconds": round(time.monotonic() - started, 1),
        "error": error,
        "usage": usage
        and {
            "requests": usage.requests,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "tool_calls": usage.tool_calls,
        },
        "findings": [issue.model_dump() for issue in rank(result.output)] if result else [],
        "messages": ModelMessagesTypeAdapter.dump_python(result.all_messages() if result else messages, mode="json"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binder", type=Path, help="data/<split>/<id> folder with binder/ and truth.json")
    parser.add_argument("--arm", choices=sorted(INSTRUCTIONS), default="oracle")
    parser.add_argument("--model", default="ollama:qwen3.5:9b")
    parser.add_argument("--effort")
    parser.add_argument("--requests", type=int, default=30, help="model request limit for the session")
    parser.add_argument("--extraction-model", default="codex:gpt-5.6-terra@medium")
    parser.add_argument("--live-extraction", action="store_true", help="call the extraction model on cache misses")
    parser.add_argument("--cache", type=Path, default=Path(".cache/extract"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    truth = json.loads((args.binder / "truth.json").read_text())
    binder = Binder(
        root=args.binder / "binder",
        context=AuditContext(
            as_of=date.fromisoformat(truth["as_of"]), activation_date=date.fromisoformat(truth["activation_date"])
        ),
        profile=ProfileId.US_IND if truth["spec"]["under_ind"] else ProfileId.US_NON_IND,
        extraction_model=args.extraction_model,
        cache=args.cache,
        live_extraction=args.live_extraction,
    )
    trace = run(binder, arm=args.arm, model=args.model, effort=args.effort, request_limit=args.requests)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(trace, indent=1, default=str))
    print(json.dumps({k: trace[k] for k in ("arm", "model", "seconds", "error", "usage")}, default=str))
    for issue in trace["findings"]:
        print(f"  {issue['severity']:9} {issue['check'] or '-':38} {issue['title']}")


if __name__ == "__main__":
    main()

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, computed_field

from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.extract import extract_binder
from oracle.findings import CHECKS, Finding
from oracle.graph.profiles import ProfileId, requirement_source
from oracle.graph.workflow import GraphCoverage, verify_binder
from oracle.llm import LLM


class Recommendation(Finding):
    action: str
    requirement_source: str | None = Field(default=None, exclude_if=lambda value: value is None)
    provisional: bool = Field(default=False, exclude_if=lambda value: not value)

    @computed_field
    @property
    def priority(self) -> str:
        return self.tier.name


class AuditReport(BaseModel):
    model: str
    context: AuditContext
    documents_extracted: int
    extraction_errors: dict[str, str]
    recommendations: list[Recommendation]
    graph: GraphCoverage | None = Field(default=None, exclude_if=lambda value: value is None)
    documents: list[Document] = Field(default=[], exclude=True)

    @computed_field
    @property
    def status(self) -> Literal["complete", "incomplete"]:
        graph_issue = self.graph and (self.graph.issue or self.graph.selection.issue)
        return "incomplete" if self.extraction_errors or graph_issue else "complete"


def run_audit(
    binder: Path, context: AuditContext, llm: LLM, *, workers: int = 4, profile: ProfileId | None = None
) -> AuditReport:
    if not binder.is_dir():
        raise ValueError(f"Binder is not a directory: {binder}")
    extracted = extract_binder(llm, binder, workers=workers)
    if not (extracted.documents or extracted.errors):
        raise ValueError(f"Binder contains no PDFs: {binder}")
    graph = None
    if profile is not None:
        findings, graph = verify_binder(extracted.documents, context, profile, extraction_complete=not extracted.errors)
    else:
        findings = audit(extracted.documents, context) if extracted.documents else []
    return AuditReport(
        model=llm.name,
        context=context,
        documents_extracted=len(extracted.documents),
        extraction_errors=dict(sorted(extracted.errors.items())),
        graph=graph,
        documents=extracted.documents,
        recommendations=[
            Recommendation(
                **finding.model_dump(),
                action=CHECKS[finding.check].action,
                requirement_source=requirement_source(finding.check) if graph else None,
                provisional=graph is not None and bool(extracted.errors),
            )
            for finding in findings
        ],
    )

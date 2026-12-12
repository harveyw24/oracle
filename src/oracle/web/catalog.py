"""What the viewer shows about a binder, built from the files on disk and its truth.json.

The folder tree comes from the PDFs themselves, so it keeps working for binders without ground truth.
Everything derived from truth.json beyond the header lives in `GroundTruth`.
"""

from datetime import date
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from oracle.binder import lab_key, person_key
from oracle.documents import DocType, Document
from oracle.findings import CHECKS
from oracle.synth.dataset import Truth, binder_dirs, load_truth

D = DocType

EVIDENCE_TYPES: dict[str, set[DocType]] = {
    "irb": {D.IRB_LETTER},
    "irb.protocol_version_not_approved": {D.IRB_LETTER, D.PROTOCOL},
    "irb.consent_version_not_approved": {D.IRB_LETTER, D.CONSENT_FORM},
    "form1572": {D.FORM_1572},
    "form1572.subinvestigator_not_listed": {D.FORM_1572, D.DELEGATION_LOG},
    "form1572.irb_mismatch": {D.FORM_1572, D.IRB_LETTER},
    "protocol": {D.PROTOCOL, D.PROTOCOL_SIGNATURE_PAGE},
    "pi": {D.FORM_1572, D.DELEGATION_LOG, D.PROTOCOL_SIGNATURE_PAGE, D.IRB_LETTER},
    "cv": {D.CV},
    "license": {D.MEDICAL_LICENSE},
    "financial_disclosure": {D.FINANCIAL_DISCLOSURE},
    "delegation": {D.DELEGATION_LOG},
    "training": {D.TRAINING_LOG, D.DELEGATION_LOG},
    "training.gcp_missing": {D.DELEGATION_LOG},
    "training.gcp_expired": {D.GCP_CERTIFICATE},
    "training.gcp_expiring_soon": {D.GCP_CERTIFICATE},
    "lab": {D.LAB_CERTIFICATE},
    "lab.normal_ranges_missing": {D.LAB_NORMAL_RANGES},
    "lab.identity_mismatch": {D.LAB_CERTIFICATE, D.FORM_1572},
    "equipment": {D.EQUIPMENT_CALIBRATION, D.EQUIPMENT_INVENTORY},
    "equipment.calibration_missing": {D.EQUIPMENT_INVENTORY, D.PROTOCOL},
    "ib": {D.INVESTIGATOR_BROCHURE},
}


class BinderSummary(BaseModel):
    id: str
    split: str
    layout: str
    under_ind: bool
    note: str
    as_of: date
    activation_date: date
    findings_by_tier: dict[str, int]
    defects: list[str]


class Folder(BaseModel):
    path: str
    documents: list[str]


class BinderDetail(BaseModel):
    summary: BinderSummary
    folders: list[Folder]


class Injection(BaseModel):
    name: str
    target: str


class ExpectedFinding(BaseModel):
    check: str
    subject: str
    tier: str
    title: str
    documents: list[str]


class GroundTruth(BaseModel):
    defects: list[Injection]
    traps: list[Injection]
    expected: list[ExpectedFinding]
    facts: dict[str, dict[str, Any]]


def find_binder(data_root: Path, binder_id: str) -> Path | None:
    return next((d for d in binder_dirs(data_root, "all") if d.name == binder_id), None)


def summarize(truth: Truth) -> BinderSummary:
    tiers = {f"P{tier}": 0 for tier in range(4)}
    for e in truth.expected:
        tiers[CHECKS[e.check].tier.name] += 1
    spec = truth.spec
    return BinderSummary(
        id=spec.id,
        split=spec.split,
        layout=spec.layout,
        under_ind=spec.under_ind,
        note=spec.note,
        as_of=truth.as_of,
        activation_date=truth.activation_date,
        findings_by_tier=tiers,
        defects=[name for name, _ in spec.defects],
    )


def list_binders(data_root: Path) -> list[BinderSummary]:
    return [summarize(load_truth(d)) for d in binder_dirs(data_root, "all")]


def folders(binder_root: Path) -> list[Folder]:
    by_folder: dict[str, list[str]] = {}
    for pdf in sorted(binder_root.rglob("*.pdf")):
        path = pdf.relative_to(binder_root)
        by_folder.setdefault(path.parent.as_posix(), []).append(path.as_posix())
    return [Folder(path=folder, documents=docs) for folder, docs in sorted(by_folder.items())]


def detail(binder_dir: Path) -> BinderDetail:
    return BinderDetail(summary=summarize(load_truth(binder_dir)), folders=folders(binder_dir / "binder"))


def document_subject(doc: Document) -> str | None:
    facts = doc.facts
    if name := getattr(facts, "person_name", None):
        return f"person:{person_key(name)}"
    lab = getattr(facts, "laboratory", None)
    if lab_name := getattr(facts, "laboratory_name", None) or (lab and lab.name):
        return f"lab:{lab_key(lab_name)}"
    if asset := getattr(facts, "asset_id", None):
        return f"equipment:{asset}"
    return None


def evidence(check: str, subject: str, documents: list[Document]) -> list[str]:
    types = EVIDENCE_TYPES.get(check) or EVIDENCE_TYPES.get(check.split(".")[0], set())
    return [doc.path for doc in documents if doc.facts.doc_type in types and document_subject(doc) in (None, subject)]


def ground_truth(truth: Truth) -> GroundTruth:
    expected = [
        ExpectedFinding(
            check=e.check,
            subject=e.subject,
            tier=CHECKS[e.check].tier.name,
            title=CHECKS[e.check].title,
            documents=evidence(e.check, e.subject, truth.documents),
        )
        for e in sorted(truth.expected, key=lambda e: (CHECKS[e.check].tier, e.check, e.subject))
    ]
    return GroundTruth(
        defects=[Injection(name=n, target=t) for n, t in truth.spec.defects],
        traps=[Injection(name=n, target=t) for n, t in truth.spec.traps],
        expected=expected,
        facts={doc.path: doc.facts.model_dump(mode="json") for doc in truth.documents},
    )


def resolve_document(binder_dir: Path, relative: str) -> Path | None:
    root = (binder_dir / "binder").resolve()
    target = (root / relative).resolve()
    if target.is_relative_to(root) and target.is_file() and target.suffix == ".pdf":
        return target
    return None

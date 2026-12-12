"""Concept graphs for a generated binder's truth documents and for the documents a run extracted."""

from pathlib import Path

from oracle.context import AuditContext
from oracle.documents import Document
from oracle.graph.catalog_requirements import assignment
from oracle.graph.concepts import instance
from oracle.graph.profiles import ProfileId
from oracle.graph.trace import build_trace
from oracle.synth.dataset import load_truth
from oracle.web.catalog import find_binder
from oracle.web.runs import child, read_object
from oracle.web.site_view import site_binder

SPLITS = {"dev", "holdout", "hard"}


def with_assignment(graph: dict) -> dict:
    board = site_binder(graph, ProfileId(graph["profile"] or ProfileId.US_IND.value))
    return {**graph, "assignment": assignment(graph), "board": board}


def truth_graph(binder_dir: Path) -> dict:
    truth = load_truth(binder_dir)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    choice = ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND
    return with_assignment(instance(truth.documents, context, build_trace(truth.documents, context, choice)))


def dataset_concepts(data_root: Path, split: str, binder_id: str) -> dict | None:
    folder = data_root / split / binder_id
    if split not in SPLITS or not (folder / "truth.json").exists():
        return None
    return truth_graph(folder)


def run_concepts(runs_root: Path, data_root: Path, run_id: str, model: str, binder_id: str) -> dict | None:
    run = child(runs_root, run_id)
    folder = child(run, model) if run is not None else None
    trace = read_object(folder, f"{binder_id}.graph.json") if folder is not None else None
    if not trace:
        return None
    documents = [Document(path=row["path"], facts=row["facts"]) for row in trace["documents"]]
    context = AuditContext.model_validate(trace["context"])
    binder = find_binder(data_root, binder_id)
    return {
        "extracted": with_assignment(instance(documents, context, trace)),
        "truth": truth_graph(binder) if binder is not None else None,
    }

import json
from pathlib import Path

from oracle import harness
from oracle.calibrate import backfill_graphs
from oracle.context import AuditContext
from oracle.extract import Extraction
from oracle.graph.profiles import ProfileId
from oracle.harness import Binder, graph_trace
from oracle.synth.dataset import load_truth

D11 = Path("data/dev/d11")


def binder_for_d11(cache: Path) -> Binder:
    truth = load_truth(D11)
    return Binder(
        root=D11 / "binder",
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND,
        extraction_model="claude:unused",
        cache=cache,
        extraction="v5.4",
    )


def test_a_trace_rebuilds_from_cached_extractions_and_never_calls_a_model(tmp_path, monkeypatch):
    truth = load_truth(D11)
    monkeypatch.setattr(harness.ocr, "add_text_layers", lambda *_: None)
    seen = []

    def cached_only(llm, root, workers, variant):
        seen.append(llm.llm.name)
        return Extraction(documents=list(truth.documents))

    monkeypatch.setattr(harness, "extract_binder", cached_only)
    trace = graph_trace(binder_for_d11(tmp_path), {"corrections": [], "extraction": {"calls": 7, "cost_usd": 0.1}})
    assert trace["extraction_calls"] == 7 and trace["requested_profile"] == "us-ind"
    assert len(trace["documents"]) == len(truth.documents) and trace["findings"] is not None
    assert seen == ["claude:unused"] and type(trace["context"]) is dict


def test_a_cache_miss_gives_no_trace_instead_of_a_model_call(tmp_path, monkeypatch):
    monkeypatch.setattr(harness.ocr, "add_text_layers", lambda *_: None)
    assert graph_trace(binder_for_d11(tmp_path), {}) is None


def test_backfill_writes_missing_traces_skips_present_ones_and_lists_misses(tmp_path, monkeypatch):
    run = tmp_path / "run"
    arm = run / "agent-v7:claude:claude-haiku-5-5@medium"
    arm.mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({"split": "dev"}))
    (arm / "d11.session.json").write_text(json.dumps({"binder": "d11", "corrections": []}))
    monkeypatch.setattr(harness, "graph_trace", lambda binder, session: {"documents": [], "marker": binder.extraction})
    first = backfill_graphs(run, Path("data"), tmp_path / "cache")
    assert (
        first["written"] == [f"{arm.name}/d11"] and json.loads((arm / "d11.graph.json").read_text())["marker"] == "v5.4"
    )
    assert backfill_graphs(run, Path("data"), tmp_path / "cache")["present"] == [f"{arm.name}/d11"]
    (arm / "d11.graph.json").unlink()
    monkeypatch.setattr(harness, "graph_trace", lambda binder, session: None)
    assert backfill_graphs(run, Path("data"), tmp_path / "cache")["missed"] == [f"{arm.name}/d11"]

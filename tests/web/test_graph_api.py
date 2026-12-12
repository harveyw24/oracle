import json
from pathlib import Path

from fastapi.testclient import TestClient

from oracle.context import AuditContext
from oracle.graph.trace import build_trace
from oracle.synth.dataset import load_truth
from oracle.web.app import create_app

DATA = Path(__file__).parents[2] / "data"
WILSON = "06_Staff/Wilson_Garrett/Medical_License_Wilson.pdf"
MODEL = "claude:fake+oracle"


def test_ontology_api_lists_profiles_rules_and_terms():
    body = TestClient(create_app(DATA)).get("/api/ontology").json()
    profiles = {profile["id"]: profile for profile in body["profiles"]}
    assert set(profiles) == {"us-ind", "us-non-ind"}
    ind_checks = {rule["check"] for rule in profiles["us-ind"]["rules"]}
    assert {rule["check"] for rule in profiles["us-non-ind"]["rules"]} < ind_checks
    assert "license" in {kind["kind"] for kind in profiles["us-ind"]["records"]}
    assert {"doc_type": "form_1572", "tmf_terms": ["C54623"]} in body["document_types"]


def test_graph_endpoint_serves_trace_and_truth_diff(tmp_path):
    truth = load_truth(DATA / "dev" / "dev-04")
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    trace = build_trace([doc for doc in truth.documents if doc.path != WILSON], context)
    folder = tmp_path / "run" / MODEL
    folder.mkdir(parents=True)
    (folder / "dev-04.graph.json").write_text(json.dumps({"extraction_model": "claude:fake", **trace}))
    client = TestClient(create_app(DATA, runs_root=tmp_path))

    body = client.get(f"/api/runs/run/models/{MODEL}/binders/dev-04/graph").json()

    assert body["extracted"]["extraction_model"] == "claude:fake"
    assert body["diff"]["documents"]["missing"] == [WILSON]
    assert {row["check"]: row["cause"] for row in body["diff"]["expected"]}["license.expiring_soon"] == "extraction"
    assert "documents" not in body["truth"] and body["truth"]["records"]
    assert "person:garrett-wilson" in body["truth"]["links"]
    assert client.get(f"/api/runs/run/models/{MODEL}/binders/dev-05/graph").status_code == 404


def test_concept_endpoints_serve_schema_and_dataset_and_run_graphs(tmp_path):
    client = TestClient(create_app(DATA, tmp_path))
    schema = client.get("/api/ontology").json()["profiles"][0]["schema"]
    assert {"study", "people", "facilities", "documents", "requirements"} <= {g["id"] for g in schema["groups"]}
    graph = client.get("/api/data/hard/hard-03/concepts").json()
    assert any(e["rel"] == "violated_by" and e["target"] == "person:tara-sandoval" for e in graph["edges"])
    assert client.get("/api/data/hard/missing/concepts").status_code == 404

    truth = load_truth(DATA / "dev" / "dev-04")
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    folder = tmp_path / "run" / MODEL
    folder.mkdir(parents=True)
    (folder / "dev-04.graph.json").write_text(json.dumps(build_trace(truth.documents, context)))
    both = client.get(f"/api/runs/run/models/{MODEL}/binders/dev-04/concepts").json()
    assert both["extracted"]["nodes"] and both["truth"]["nodes"]

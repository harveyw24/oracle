import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from oracle.web import runs
from oracle.web.app import create_app

DATA = Path(__file__).parents[2] / "data"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(DATA, dataset="v1"))


def test_binder_list_spans_both_splits(client):
    binders = {b["id"]: b["split"] for b in client.get("/api/binders").json()}
    assert binders["d01"] == "dev"
    assert binders["h01"] == "holdout"
    assert set(binders.values()) == {"dev", "holdout"}


def test_document_is_served_as_pdf(client):
    response = client.get("/api/binders/d09/files/03_IRB/Initial_Approval_2026-04-17.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_path_escaping_the_binder_is_refused(client):
    inside = "01_Protocol/Protocol_LMP-276-04_v2.0.pdf"
    escaping = "..%2F..%2Fd01%2Fbinder%2F01_Protocol%2FProtocol_LMP-276-04_v2.0.pdf"
    assert client.get(f"/api/binders/d01/files/{inside}").status_code == 200
    response = client.get(f"/api/binders/d09/files/{escaping}")
    assert response.status_code == 404
    assert response.json() == {"detail": "No such document in this binder"}


def test_ground_truth_links_findings_to_their_documents(client):
    expected = client.get("/api/binders/d09/truth").json()["expected"]
    assert [(f["tier"], f["check"]) for f in expected] == [
        ("P2", "advertisement.not_irb_approved"),
        ("P2", "blinding.emergency_procedure_missing"),
        ("P2", "ip_label.caution_statement_missing"),
        ("P2", "training.system_after_access"),
        ("P3", "license.expiring_soon"),
    ]
    assert expected[4]["documents"] == ["06_Staff/Ruiz_Shelia/Medical_License_Ruiz.pdf"]


def test_evaluation_view_keeps_saved_and_reviewed_scores_separate(tmp_path):
    run = tmp_path / "test-run"
    model = "codex:auditor"
    out = run / model
    out.mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({"models": [model], "binders": {"d12": {}, "d18": {}}}))
    (out / "d12.session.json").write_text(
        json.dumps(
            {
                "findings": [{"description": "Unsigned Form FDA 1572", "severity": "blocker", "documents": []}],
            }
        )
    )
    (out / "d12.judge.json").write_text(
        json.dumps(
            {
                "expected": [
                    {"index": 0, "prediction": None},
                    {"index": 1, "prediction": None},
                    {"index": 2, "prediction": 0},
                    {"index": 3, "prediction": None},
                ],
                "unmatched": [],
                "judge": "saved judge",
            }
        )
    )
    (run / "reviewed-label-matches.json").write_text(json.dumps({"models": {model: {"d12": [0, None]}}}))
    (run / "reviewed-summary.json").write_text(
        json.dumps(
            {
                "models": {
                    model: {
                        "matches": 1,
                        "labels": 2,
                        "severity_correct_matches": 1,
                        "by_class": {"1": {"matches": 1, "labels": 1, "severity_correct": 1}},
                    }
                }
            }
        )
    )
    (run / "summary.json").write_text(
        json.dumps(
            {
                "judge": "saved judge",
                "models": {
                    model: {
                        "binders": ["d12"],
                        "found": 1,
                        "expected": 2,
                        "recall_by_class": {"2": {"found": 1, "expected": 1}},
                        "severity_confusion": {"2->1": 1},
                        "headline": {"score": 0.8, "top_blocker_first": 1.0},
                        "per_binder": {"d12": {"expected": 2, "found": 1, "top1_hit": True, "false_positives": 3}},
                    }
                },
            }
        )
    )
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        listed = client.get("/api/runs").json()[0]
        assert listed["legacy"] is False
        overview = listed["models"][0]
        assert (overview["requested"], overview["audited"], overview["graded"]) == (2, 1, 1)
        assert overview["cases"][1]["status"] == "Pending"
        reviewed, saved = overview["scores"]
        assert (reviewed["source"], reviewed["severity_correct"]) == ("Reviewed matches", 1)
        assert (saved["source"], saved["severity_correct"]) == ("saved judge", 0)
        assert saved["headline"] == {"score": 0.8, "top_blocker_first": 1.0}
        assert (overview["cases"][0]["top1_hit"], overview["cases"][0]["false_positives"]) == (True, 3)
        result = client.get("/api/runs/test-run/models/codex%3Aauditor/binders/d12").json()
        assert result["key_source"] == "Rebuilt from benchmark fixture"
        assert result["key"]["expected_findings"][0]["check"] == "irb.consent_version_not_approved"
        assert result["predictions"][0]["description"] == "Unsigned Form FDA 1572"
        assert [(g["source"], g["found"], g["severity_correct"]) for g in result["grades"]] == [
            ("Reviewed matches", 1, 1),
            ("saved judge", 1, 0),
        ]
        assert client.get("/api/runs/test-run/models/codex%3Aauditor/binders/d08").status_code == 404


def test_evaluation_view_reads_the_answer_key_snapshot_during_an_incomplete_run(tmp_path):
    run = tmp_path / "test-run"
    out, keys = run / "model", run / "answer-keys"
    out.mkdir(parents=True)
    keys.mkdir()
    (run / "manifest.json").write_text(json.dumps({"models": ["model"], "binders": {"dev-04": {}}}))
    (keys / "dev-04.json").write_text(json.dumps({"expected_findings": [{"title": "Saved answer key"}]}))
    (out / "dev-04.session.json").write_text(json.dumps({"findings": []}))
    (tmp_path / "alias").symlink_to(run, target_is_directory=True)
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        assert [r["id"] for r in client.get("/api/runs").json()] == ["test-run"]
        assert client.get("/api/runs/alias/models/model/binders/dev-04").status_code == 404
        result = client.get("/api/runs/test-run/models/model/binders/dev-04").json()
        assert result["key_source"] == "Saved with run"
        assert result["key"]["expected_findings"] == [{"title": "Saved answer key"}]
        assert result["grades"] == []
        assert result["predictions"] == []


def test_evaluation_case_exposes_allowlisted_model_trace_and_legacy_input(tmp_path):
    run = tmp_path / "trace-run"
    out = run / "model"
    out.mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({"models": ["model"], "binders": {"dev-04": {}}}))
    (out / "dev-04.session.json").write_text(
        json.dumps(
            {
                "model": "model",
                "trace": [
                    {
                        "stage": "Auditor",
                        "model": "model",
                        "input_kind": "captured",
                        "input": {"prompt": "exact input"},
                        "output": {"findings": []},
                        "secret": "must not escape",
                    }
                ],
                "findings": [],
            }
        )
    )
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        result = client.get("/api/runs/trace-run/models/model/binders/dev-04").json()
        assert result["trace"] == {
            "turns": [
                {
                    "stage": "Auditor",
                    "model": "model",
                    "input_kind": "captured",
                    "input": {"prompt": "exact input"},
                    "output": {"findings": []},
                }
            ]
        }
        assert "secret" not in json.dumps(result["trace"])

    legacy = tmp_path / "legacy-run"
    legacy_out = legacy / "model"
    legacy_out.mkdir(parents=True)
    (legacy / "manifest.json").write_text(json.dumps({"models": ["model"], "binders": {"dev-04": {}}}))
    (legacy_out / "dev-04.session.json").write_text(json.dumps({"prompt": "saved brief", "findings": []}))
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        result = client.get("/api/runs/legacy-run/models/model/binders/dev-04").json()
        assert result["trace"]["turns"][0]["input_kind"] == "saved_brief"


def test_runs_on_retired_binders_load_and_are_labelled_legacy(tmp_path):
    run = tmp_path / "old-hard-run"
    out, keys = run / "model", run / "answer-keys"
    out.mkdir(parents=True)
    keys.mkdir()
    manifest = {"models": ["model"], "split": "hard", "binders": {"hard-03": {"truth.json": "0" * 64}}}
    (run / "manifest.json").write_text(json.dumps(manifest))
    key = {"expected_findings": [{"index": 0, "severity": "critical", "issue": "Saved answer key"}]}
    (keys / "hard-03.json").write_text(json.dumps(key))
    (out / "hard-03.session.json").write_text(json.dumps({"findings": [{"title": "x", "severity": "warning"}]}))
    (out / "hard-03.judge.json").write_text(json.dumps({"expected": [{"index": 0, "prediction": 0}], "unmatched": []}))
    with TestClient(create_app(DATA, tmp_path, dataset="v1")) as client:
        [listed] = client.get("/api/runs").json()
        assert listed["legacy"] is True
        result = client.get("/api/runs/old-hard-run/models/model/binders/hard-03").json()
        assert result["legacy"] is True
        assert result["key_source"] == "Saved with run"
        assert result["available_paths"] == []
        assert client.get("/api/runs/old-hard-run/models/model/binders/hard-03/graph").status_code == 404


def test_ontology_graph_links_rules_documents_and_entities():
    with TestClient(create_app(DATA, dataset="v1")) as client:
        profiles = {p["id"]: p["graph"] for p in client.get("/api/ontology").json()["profiles"]}
    ind = {n["id"]: n for n in profiles["us-ind"]["nodes"]}
    assert "doc:financial_disclosure" in ind and ind["doc:financial_disclosure"]["ind_only"]
    assert "doc:investigator_brochure" not in {n["id"] for n in profiles["us-non-ind"]["nodes"]}
    edges = {(e["source"], e["target"], e["kind"]) for e in profiles["us-ind"]["edges"]}
    assert ("rule:cv.stale", "doc:cv", "checks") in edges
    assert ("entity:pi", "doc:cv", "relates") in edges


def test_trace_steps_summarize_tools_and_parse_truncated_results():
    row = {"priority": "P1", "check": "cv.stale", "subject": "person:a", "message": "Old"}
    inner = json.dumps({"findings": [row, row]})[:-12]
    calls = [
        {
            "tool": "Read",
            "input": {"file_path": "/x/binder/03_1572.pdf"},
            "result": json.dumps([{"type": "text", "text": "PDF file read"}, {"type": "document"}]),
        },
        {
            "tool": "mcp__oracle__audit_binder",
            "input": {"profile": "auto"},
            "result": json.dumps([{"type": "text", "text": inner}])[:90],
        },
    ]
    steps = runs.trace_steps({"tool_calls": calls})
    assert [s["summary"] for s in steps] == ["Read 03_1572.pdf", "audit_binder(profile=auto)"]
    assert steps[0]["result"]["kind"] == "pdf"
    assert steps[1]["result"]["kind"] in {"findings", "text"}
    assert runs.trace_steps({"commands": [{"command": "ls", "exit_code": 0}]})[0]["tool"] == "shell"


def test_every_document_type_has_a_binder_section_so_every_binder_opens():
    from oracle.documents import DocType
    from oracle.web.catalog import SECTIONS

    assert [t.value for t in DocType if t not in SECTIONS] == []
    for binder in ("d03", "d07", "h01"):
        assert TestClient(create_app(DATA, dataset="v1")).get(f"/api/binders/{binder}").status_code == 200


def test_a_cookie_or_query_picks_the_dataset_version(tmp_path):
    client = TestClient(create_app(DATA, tmp_path))
    info = client.get("/api/datasets").json()
    assert [v["name"] for v in info["versions"]][:2] == ["v1", "v2"]
    assert info["current"] == info["latest"]
    assert client.get("/api/binders?dataset=v1").json()[0]["id"] == "d01"
    client.cookies.set("dataset", "v2")
    assert client.get("/api/binders").json()[0]["id"] == "e01"
    client.cookies.set("dataset", "no-such-version")
    assert client.get("/api/datasets").json()["current"] == info["latest"]


def test_extraction_quality_runs_are_listed_newest_first(tmp_path):
    folder = tmp_path / "extraction-quality"
    folder.mkdir()
    (folder / "old.json").write_text(json.dumps({"overall": {"docs": 1}}))
    (folder / "new.json").write_text(json.dumps({"overall": {"docs": 2}}))
    (folder / "old.json").touch()
    (folder / "new.json").touch()
    client = TestClient(create_app(DATA, runs_root=tmp_path))
    assert [(r["label"], r["overall"]["docs"]) for r in client.get("/api/extraction").json()] == [
        ("new", 2),
        ("old", 1),
    ]


def test_extraction_story_marks_versions_no_run_measured(tmp_path):
    folder = tmp_path / "extraction-quality"
    folder.mkdir()

    def run(variant, field, binders=("p03",)):
        overall = {"docs": 10, "classification_accuracy": 0.9, "field_accuracy": field, "null_on_required": 1}
        return json.dumps(
            {"overall": overall, "data": "data/v4", "split": "dev", "variant": variant, "binders": list(binders),
             "extraction_model": "claude:claude-haiku-5-5", "created": "2026-12-13T15:00:00", "fresh": True, "cost": None}
        )  # fmt: skip

    (folder / "a.json").write_text(run("v4", 0.90))
    (folder / "b.json").write_text(run("v5", 0.93))
    story = TestClient(create_app(DATA, runs_root=tmp_path)).get("/api/extraction/story").json()
    versions = {v["id"]: v for v in story["versions"]}
    assert versions["v3"]["measured"] is None and versions["v5.4"]["measured"] is None
    assert versions["v5"]["change_from"] == "v4" and round(versions["v5"]["change"]["field_accuracy"], 2) == 0.03
    assert versions["v5.4"]["agents"] == ["v7"] and versions["v5.4"]["production"]
    assert story["walkthrough"]["check"]["tier"] == "P1"

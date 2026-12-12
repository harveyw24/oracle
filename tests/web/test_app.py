from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from oracle.web.app import create_app

DATA = Path(__file__).parents[2] / "data"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(DATA))


def test_binder_list_spans_both_splits(client):
    binders = {b["id"]: b["split"] for b in client.get("/api/binders").json()}
    assert binders["dev-01"] == "dev"
    assert binders["hold-01"] == "holdout"


def test_document_is_served_as_pdf(client):
    response = client.get("/api/binders/dev-04/files/03_IRB/Approval_Letter_2026-08-29.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_path_escaping_the_binder_is_refused(client):
    inside = "01_Protocol/Protocol_ALP-228-06_v2.0.pdf"
    escaping = "..%2F..%2Fdev-01%2Fbinder%2F01_Protocol%2FProtocol_ALP-228-06_v2.0.pdf"
    assert client.get(f"/api/binders/dev-01/files/{inside}").status_code == 200
    response = client.get(f"/api/binders/dev-04/files/{escaping}")
    assert response.status_code == 404
    assert response.json() == {"detail": "No such document in this binder"}


def test_ground_truth_links_findings_to_their_documents(client):
    expected = client.get("/api/binders/dev-04/truth").json()["expected"]
    assert [(f["tier"], f["check"], f["documents"]) for f in expected] == [
        ("P0", "form1572.unsigned", ["05_Regulatory_Forms/FDA_1572_Smith_FINAL_signed.pdf"]),
        ("P1", "lab.certificate_expired", ["08_Laboratory/Covalent_Central_Laboratories/CLIA_Certificate.pdf"]),
    ]

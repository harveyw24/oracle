import json
from pathlib import Path

import pymupdf
from typer.testing import CliRunner

from oracle import cli
from oracle.agent import ACTIONS
from oracle.findings import CHECKS


class ProtocolReader:
    name = "test:protocol-reader"

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        if prompt.startswith("Classify"):
            return {"doc_type": "protocol"}
        return {"version": "2.0", "ind_number": "123456"}


def test_audit_prints_ranked_provisional_recommendations_for_partial_extraction(tmp_path, monkeypatch):
    protocol = tmp_path / "Protocol.PDF"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Protocol version 2.0, IND 123456")
        pdf.save(protocol)
    (tmp_path / "unreadable.pdf").write_bytes(b"invalid PDF")
    monkeypatch.setattr(cli, "connect", lambda spec: ProtocolReader())

    report = audit_json(tmp_path)

    assert ACTIONS.keys() == CHECKS.keys()
    assert report["status"] == "incomplete"
    assert report["documents_extracted"] == 1
    assert list(report["extraction_errors"]) == ["unreadable.pdf"]
    recs = report["recommendations"]
    assert [rec["priority"] for rec in recs] == sorted(rec["priority"] for rec in recs)
    assert recs[0]["check"] == "form1572.missing"
    assert recs[0]["action"] == ACTIONS["form1572.missing"]
    signature = next(rec for rec in recs if rec["check"] == "protocol.signature_missing")
    assert signature["evidence"] == ["Protocol.PDF"]


def test_audit_does_not_report_absence_findings_when_no_pdf_was_read(tmp_path):
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(tmp_path / "scan.pdf")

    report = audit_json(tmp_path)

    assert report["status"] == "incomplete"
    assert report["documents_extracted"] == 0
    assert report["recommendations"] == []
    assert "OCR" in report["extraction_errors"]["scan.pdf"]


def test_graph_audit_selects_profile_from_protocol_and_defers_missing_checks_for_unreadable_pdfs(tmp_path, monkeypatch):
    protocol = tmp_path / "Arbitrary folder" / "record.pdf"
    protocol.parent.mkdir()
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Protocol version 2.0, IND 123456")
        pdf.save(protocol)
    monkeypatch.setattr(cli, "connect", lambda spec: ProtocolReader())

    report = audit_json(tmp_path, "--profile", "auto")

    assert report["status"] == "complete"
    assert report["graph"]["selection"]["profile"]["id"] == "us-ind"
    assert report["graph"]["selection"]["evidence"] == ["Arbitrary folder/record.pdf"]
    finding = next(rec for rec in report["recommendations"] if rec["check"] == "protocol.signature_missing")
    assert finding["evidence"] == ["Arbitrary folder/record.pdf"]
    assert finding["action"] == ACTIONS["protocol.signature_missing"]
    assert "Annex 1, section 2.5.1" in finding["requirement_source"]
    assert any(rec["check"] == "form1572.missing" for rec in report["recommendations"])

    (tmp_path / "unreadable.pdf").write_bytes(b"invalid PDF")
    partial = audit_json(tmp_path, "--profile", "auto")
    assert partial["status"] == "incomplete"
    assert "form1572.missing" in partial["graph"]["deferred_checks"]
    assert all(rec["check"] != "form1572.missing" for rec in partial["recommendations"])

    conflicting = audit_json(tmp_path, "--profile", "us-non-ind")
    assert conflicting["status"] == "incomplete"
    assert conflicting["graph"]["selection"]["profile"] is None
    assert "identifies an IND" in conflicting["graph"]["selection"]["issue"]


def test_graph_audit_requests_profile_confirmation_without_positive_ind_evidence(tmp_path, monkeypatch):
    class NonIndReader(ProtocolReader):
        def generate(self, system: str, prompt: str, schema: dict) -> dict:
            if prompt.startswith("Classify"):
                return {"doc_type": "protocol"}
            return {"version": "2.0", "ind_number": "N/A"}

    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Protocol version 2.0")
        pdf.save(tmp_path / "protocol.pdf")
    monkeypatch.setattr(cli, "connect", lambda spec: NonIndReader())

    unknown = audit_json(tmp_path, "--profile", "auto")
    assert unknown["status"] == "incomplete"
    assert unknown["graph"]["selection"]["profile"] is None
    assert unknown["recommendations"] == []

    report = audit_json(tmp_path, "--profile", "us-non-ind")
    assert report["status"] == "complete"
    assert {"irb.approval_missing", "protocol.signature_missing"} <= {rec["check"] for rec in report["recommendations"]}
    assert "form1572.missing" not in report["graph"]["evaluated_checks"]
    assert "ib.missing" not in report["graph"]["evaluated_checks"]
    assert "financial_disclosure.missing" not in report["graph"]["evaluated_checks"]


def test_graph_audit_flags_irb_evidence_for_a_different_protocol(tmp_path, monkeypatch):
    class MixedProtocolReader(ProtocolReader):
        def generate(self, system: str, prompt: str, schema: dict) -> dict:
            if "File path: irb.pdf" in prompt:
                if prompt.startswith("Classify"):
                    return {"doc_type": "irb_letter"}
                return {"protocol_number": "OTHER-42", "approved_protocol_version": "2.0", "determination": "approved"}
            if prompt.startswith("Classify"):
                return {"doc_type": "protocol"}
            return {"protocol_number": "STUDY-19", "version": "2.0", "ind_number": "123456"}

    for name in ("irb.pdf", "protocol.pdf"):
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((72, 72), name)
            pdf.save(tmp_path / name)
    monkeypatch.setattr(cli, "connect", lambda spec: MixedProtocolReader())

    report = audit_json(tmp_path, "--profile", "auto")
    assert report["status"] == "incomplete"
    assert report["graph"]["selection"]["evidence"] == ["irb.pdf", "protocol.pdf"]
    assert report["recommendations"] == []


def audit_json(binder: Path, *options: str) -> dict:
    result = CliRunner().invoke(
        cli.app, ["audit", str(binder), "--as-of", "2026-12-10", "--activation-date", "2027-01-05", "--json", *options]
    )
    assert result.exit_code == 0, result.output
    return json.loads(result.output)


def test_profile_selection_ignores_a_study_title_copied_after_the_protocol_number():
    from oracle.documents import Document, Protocol
    from oracle.graph.profiles import ProfileId, select_profile

    claims = ["CVB-222-01", "CVB-222-01: A Phase 2 Study of CVB-552"]
    documents = [
        Document(path=f"{n}.pdf", facts=Protocol(protocol_number=claim, ind_number="IND 123456"))
        for n, claim in enumerate(claims)
    ]

    assert select_profile(documents, ProfileId.AUTO).profile is not None

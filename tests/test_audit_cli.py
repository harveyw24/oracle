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


def audit_json(binder: Path) -> dict:
    result = CliRunner().invoke(
        cli.app, ["audit", str(binder), "--as-of", "2026-12-10", "--activation-date", "2027-01-05", "--json"]
    )
    assert result.exit_code == 0, result.output
    return json.loads(result.output)

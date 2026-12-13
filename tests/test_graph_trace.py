import json
from pathlib import Path

from oracle.binder import person_key
from oracle.context import AuditContext
from oracle.documents import FACT_MODELS, DocType
from oracle.findings import CHECKS
from oracle.graph.ontology import ontology
from oracle.graph.profiles import ProfileId
from oracle.graph.trace import build_trace, diff_traces
from oracle.llm import ClaudeCli, Metered
from oracle.mcp_server import audit_binder
from oracle.synth.dataset import load_truth

BINDER = Path(__file__).parents[1] / "data" / "dev" / "d09"
TRUTH = load_truth(BINDER)
CONTEXT = AuditContext(as_of=TRUTH.as_of, activation_date=TRUTH.activation_date)
EXPECTED = [(item.check, item.subject) for item in TRUTH.expected]
SUBI = next(item.subject for item in TRUTH.expected if item.check == "license.expiring_soon")
LICENSE = next(
    doc.path
    for doc in TRUTH.documents
    if doc.facts.doc_type == DocType.MEDICAL_LICENSE and f"person:{person_key(doc.facts.person_name)}" == SUBI
)


class TruthLLM:
    """Answers extraction prompts with the truth facts of the file named in the prompt."""

    name = "claude:fake"

    def __init__(self, drop: str | None = None):
        self.drop = drop

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        path = prompt.split("File path: ", 1)[1].splitlines()[0]
        facts = next(doc.facts for doc in TRUTH.documents if doc.path == path)
        if "doc_type" in schema.get("properties", {}):
            return {"doc_type": DocType.OTHER if path == self.drop else facts.doc_type.value}
        assert set(schema["properties"]) <= set(FACT_MODELS[facts.doc_type].model_fields)
        return facts.model_dump(mode="json", exclude={"doc_type"})


def test_trace_records_documents_records_rules_and_findings(tmp_path, monkeypatch):
    trace_file = tmp_path / "out" / "graph.json"
    monkeypatch.setenv("ORACLE_TRACE_FILE", str(trace_file))
    monkeypatch.setenv("ORACLE_EXTRACTION_MODEL", "claude:fake")
    monkeypatch.setattr("oracle.mcp_server.connect", lambda spec: ClaudeCli("fake"))
    monkeypatch.setattr(
        ClaudeCli, "run", lambda self, system, prompt, schema: (TruthLLM().generate(system, prompt, schema), 0.01)
    )
    arguments = {"as_of": TRUTH.as_of.isoformat(), "activation_date": TRUTH.activation_date.isoformat()}

    response = audit_binder(BINDER / "binder", arguments)
    trace = json.loads(trace_file.read_text())

    assert set(response) == {"status", "issue", "extraction_errors", "findings"}
    assert trace["extraction_model"] == "claude:fake"
    assert trace["extraction_calls"] == 2 * len(TRUTH.documents)
    assert trace["extraction_cost_usd"] == round(0.01 * trace["extraction_calls"], 4)
    assert sorted(doc["path"] for doc in trace["documents"]) == sorted(doc.path for doc in TRUTH.documents)
    assert {doc["path"]: doc["doc_type"] for doc in trace["documents"]}[LICENSE] == "medical_license"
    assert trace["selection"]["profile"] == "us-ind"
    assert trace["coverage"]["deferred_checks"] == []
    assert {"study", "protocol", "license", "investigator"} <= {record["kind"] for record in trace["records"]}
    fired = {(rule["check"], f["subject"]) for rule in trace["rules"] for f in rule["firings"]}
    assert fired == {(f["check"], f["subject"]) for f in trace["findings"]} == set(EXPECTED)
    assert [(f["check"], f["subject"]) for f in response["findings"]] == [
        (f["check"], f["subject"]) for f in trace["findings"]
    ]
    expiring = next(rule for rule in trace["rules"] if rule["check"] == "license.expiring_soon")
    assert expiring["fired"] and expiring["firings"][0]["evidence"] == [LICENSE]
    assert not next(rule for rule in trace["rules"] if rule["check"] == "license.expired")["fired"]


def test_metered_sums_only_priced_calls(monkeypatch):
    monkeypatch.setattr(ClaudeCli, "run", lambda self, system, prompt, schema: ({"ok": 1}, 0.25))
    metered = Metered(ClaudeCli("fake"))
    assert metered.generate("s", "p", {}) == {"ok": 1}
    metered.generate("s", "p", {})
    assert (metered.calls, metered.cost_usd) == (2, 0.5)
    assert Metered(TruthLLM()).cost_usd == 0


def test_ontology_lists_kinds_rules_and_term_mapping():
    result = ontology([(TRUTH.documents, CONTEXT)])
    profiles = {profile["id"]: profile for profile in result["profiles"]}
    assert set(profiles) == {"us-ind", "us-non-ind"}
    ind, non_ind = profiles["us-ind"], profiles["us-non-ind"]
    assert {rule["check"] for rule in non_ind["rules"]} < {rule["check"] for rule in ind["rules"]}
    only_ind = {rule["check"] for rule in ind["rules"] if rule["requires_ind"]}
    assert {"ib.missing", "form1572.missing"} <= only_ind
    assert not only_ind & {rule["check"] for rule in non_ind["rules"]}
    missing_ib = next(rule for rule in ind["rules"] if rule["check"] == "ib.missing")
    assert missing_ib["tier"] == CHECKS["ib.missing"].tier.name and missing_ib["reads"] == ["ib", "protocol"]
    assert [clause["type"] for clause in missing_ib["clauses"]] == ["match", "absent"]
    assert missing_ib["clauses"][1]["clauses"][0]["text"] == "ib()"
    assert missing_ib["source"].startswith("21 CFR 312.55")
    expired = next(rule for rule in ind["rules"] if rule["check"] == "license.expired")
    assert "?expires < ?activation" in [clause["text"] for clause in expired["clauses"]]
    license_kind = next(kind for kind in ind["records"] if kind["kind"] == "local_license")
    fields = {field["name"]: field for field in license_kind["fields"]}
    assert fields["subject"]["types"] == ["str"] and fields["expires"]["types"] == ["date"]
    assert "license.expired" in fields["expires"]["used_by_rules"]
    terms = {row["doc_type"]: row["tmf_terms"] for row in result["document_types"]}
    assert terms["form_1572"] == ["C54623"] and terms["irb_letter"] == []
    assert set(terms) == {doc_type.value for doc_type in DocType}


def test_diff_separates_extraction_loss_from_rule_gaps():
    truth = build_trace(TRUTH.documents, CONTEXT, ProfileId.US_IND)
    extracted_documents = [doc for doc in TRUTH.documents if doc.path != LICENSE]
    extracted = build_trace(extracted_documents, CONTEXT)
    expected = [{"check": c, "subject": s} for c, s in EXPECTED] + [{"check": "equipment.id_mismatch", "subject": "x"}]

    diff = diff_traces(truth, extracted, expected)

    assert diff["documents"]["missing"] == [LICENSE]
    assert diff["records"]["license"]["missing"][0]["fields"]["paths"] == [LICENSE]
    assert diff["records"]["local_license"]["missing"][0]["fields"]["path"] == LICENSE
    assert diff["records"]["study"]["matched"] == 1 and not diff["records"]["study"]["changed"]
    causes = {(row["check"], row["subject"]): row["cause"] for row in diff["expected"]}
    assert causes[("license.expiring_soon", SUBI)] == "extraction"
    assert causes[("advertisement.not_irb_approved", "study")] == "ok"
    assert causes[("equipment.id_mismatch", "x")] == "rule_gap"
    spurious = [row for row in diff["rules"] if row["on_extracted"] and not row["on_truth"]]
    assert [(row["check"], row["subject"]) for row in spurious] == [("license.missing", SUBI)]


def test_diff_pairs_a_wrong_field_with_its_record():
    truth = build_trace(TRUTH.documents, CONTEXT, ProfileId.US_IND)
    changed = json.loads(json.dumps(truth))
    protocol = next(record for record in changed["records"] if record["kind"] == "protocol")
    wanted = protocol["fields"]["version"]
    protocol["fields"]["version"] = "9"

    row = diff_traces(truth, changed)["records"]["protocol"]

    assert (row["matched"], row["missing"], row["extra"]) == (row["truth"] - 1, [], [])
    assert row["changed"][0]["fields"] == [{"field": "version", "truth": wanted, "extracted": "9"}]

import hashlib
import json
import subprocess
from datetime import date
from types import SimpleNamespace

from oracle import harness
from oracle.agents import AGENTS, PRODUCTION
from oracle.context import AuditContext
from oracle.core_fields import core_fields, core_gaps
from oracle.documents import (
    CurriculumVitae,
    DelegationEntry,
    DelegationLog,
    DocType,
    Document,
    Other,
    Role,
    Signature,
)
from oracle.extract import VARIANTS, Cached, cache_key, fact_schema, read_one
from oracle.generic_record import GenericRecord, LabelledDate, NamedParty
from oracle.graph.profiles import ProfileId
from oracle.graph.projection import project
from oracle.llm import ClaudeCli
from oracle.ontology import lookup
from oracle.ontology.render import kind_checks


class Scripted:
    """Answers each call with the next scripted answer and records what it was asked."""

    name = "scripted"

    def __init__(self, *answers: dict) -> None:
        self.answers = list(answers)
        self.calls: list[dict] = []

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict:
        self.calls.append({"system": system, "prompt": prompt, "schema": schema, "effort": effort})
        return self.answers.pop(0)


def test_core_fields_are_the_fields_the_projection_reads():
    core = core_fields()
    assert core[DocType.MEDICAL_LICENSE] == {"expiration_date", "person_name", "state"}
    assert core[DocType.CV] == {"person_name", "signature", "signature.signed", "signature.signed_date"}
    assert core[DocType.AGREEMENT] == {
        "counterparty_signature",
        "counterparty_signature.signed",
        "institution_signature",
        "institution_signature.signed",
        "kind",
    }
    assert core[DocType.OTHER] == frozenset()


def test_every_projected_record_feeds_a_rule_so_a_field_it_reads_feeds_a_check():
    documents = [Document(path="cv.pdf", facts=CurriculumVitae(person_name="Dana Lee"))]
    ctx = AuditContext(as_of=date(2026, 1, 1), activation_date=date(2026, 2, 1))
    assert {r.kind for r in project(documents, ctx)} <= set(kind_checks())


def test_v5_schema_marks_core_fields_and_v4_schema_is_unchanged():
    schema = fact_schema(DocType.CV, VARIANTS["v5"])
    assert schema["properties"]["person_name"]["description"] == "Needed by the checks."
    assert "description" not in schema["properties"]["current_position"]
    assert schema["$defs"]["Signature"]["properties"]["signed_date"]["description"] == (
        "Date beside the signature, as printed; null if blank. Needed by the checks."
    )
    assert "Needed by the checks" not in json.dumps(fact_schema(DocType.CV, VARIANTS["v4"]))


def test_core_gaps_name_null_core_fields_as_correct_fact_paths():
    cv = Document(path="cv.pdf", facts=CurriculumVitae(person_name="Dana Lee", signature=Signature(signed=True)))
    assert core_gaps(cv) == ["signature.signed_date"]
    unsigned = Document(path="cv.pdf", facts=CurriculumVitae())
    assert core_gaps(unsigned) == ["person_name", "signature"]
    log = DelegationLog(
        principal_investigator="Dana Lee",
        entries=[
            DelegationEntry(
                name="Dana Lee",
                role=Role.PRINCIPAL_INVESTIGATOR,
                tasks=["A"],
                start_date=date(2026, 1, 5),
                end_date=None,
                pi_authorized=True,
                pi_authorized_on=date(2026, 1, 5),
            ),
            DelegationEntry(name="Sam Roe", tasks=[]),
        ],
    )
    assert core_gaps(Document(path="log.pdf", facts=log)) == [
        "entries.0.end_date",
        "entries.1.end_date",
        "entries.1.pi_authorized",
        "entries.1.pi_authorized_on",
        "entries.1.role",
        "entries.1.start_date",
    ]


def test_effort_enters_the_cache_key_only_when_set(tmp_path):
    request = ["claude:m", "system", "prompt", {"type": "object"}]
    assert cache_key(*request) == hashlib.sha256(json.dumps(request).encode()).hexdigest()
    assert len({cache_key(*request), cache_key(*request, "low"), cache_key(*request, "medium")}) == 3

    llm = Scripted({"a": 1}, {"a": 2})
    cached = Cached(llm, tmp_path)
    assert cached.generate("s", "p", {}, effort="low") == {"a": 1}
    assert cached.generate("s", "p", {}, effort="low") == {"a": 1}
    assert cached.generate("s", "p", {}, effort="medium") == {"a": 2}
    assert [call["effort"] for call in llm.calls] == ["low", "medium"]


def test_claude_cli_passes_effort(monkeypatch):
    seen = {}

    def run(command, **kwargs):
        seen["command"] = command
        return SimpleNamespace(stdout=json.dumps({"structured_output": {"ok": True}}), stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    assert ClaudeCli("haiku").generate("s", "p", {}, effort="low") == {"ok": True}
    assert seen["command"][seen["command"].index("--effort") + 1] == "low"
    ClaudeCli("haiku").generate("s", "p", {})
    assert "--effort" not in seen["command"]


def test_variants_v5_set_effort_and_earlier_variants_leave_it_to_the_model():
    assert [VARIANTS[name].effort for name in ("v1", "v4", "v5", "v5-medium")] == [None, None, "low", "medium"]


def test_v4_keeps_its_prompt_and_v5_names_the_type():
    old = Scripted({"doc_type": "medical_license"}, {"person_name": "Dana Lee"})
    read_one(old, "lic.pdf", "TEXT", VARIANTS["v4"])
    assert old.calls[1]["prompt"] == (
        "Extract the fields of this Medical license or license verification for one person.\n\n"
        "File path: lic.pdf\n\nTEXT"
    )
    assert old.calls[1]["effort"] is None

    new = Scripted({"doc_type": "medical_license"}, {"person_name": "Dana Lee"})
    read = read_one(new, "lic.pdf", "TEXT", VARIANTS["v5"])
    assert new.calls[1]["prompt"] == (
        "Document type: medical_license\nWhat it is: Medical license or license verification for one person\n\n"
        "File path: lic.pdf\n\nTEXT"
    )
    assert [call["effort"] for call in new.calls] == ["low", "low"]
    assert new.calls[0]["system"].startswith("You read one document from a clinical-trial site's regulatory binder")
    assert read.gaps == ["expiration_date", "state"]


def test_other_documents_are_read_into_a_generic_record_kept_beside_other_facts():
    answer = {
        "title": "Certificate of Completion: Dangerous Goods Shipping",
        "issuer": "Acme Training",
        "document_date": "2025-03-02",
        "people": [{"name": "Dana Lee", "role": "trainee"}],
        "organizations": [],
        "dates": [{"label": "completed", "date": "2025-03-02"}, {"label": "expires", "date": "2027-03-02"}],
        "signatures": [{"signed": False, "signer": "Pat Kim", "signed_date": "2025-03-02"}],
        "requirements": ["Renew every 24 months"],
    }
    llm = Scripted({"doc_type": "other"}, {"doc_type": "other"}, answer)
    read = read_one(llm, "cert.pdf", "TEXT", VARIANTS["v5"])
    assert read.document == Document(path="cert.pdf", facts=Other(description=answer["title"]))
    assert read.record.dates[1] == LabelledDate(label="expires", date=date(2027, 3, 2))
    assert read.record.signatures == [Signature(signed=True, signer="Pat Kim", signed_date=date(2025, 3, 2))]
    assert llm.calls[2]["schema"] == GenericRecord.model_json_schema()
    assert llm.calls[2]["prompt"].startswith("Document type: other\nWhat it is: A document with no dedicated type")


def test_inspect_entity_links_generic_records_and_flags_core_gaps():
    log = DelegationLog(
        principal_investigator="Dana Lee",
        entries=[DelegationEntry(name="Dana Lee", role=Role.PRINCIPAL_INVESTIGATOR, tasks=["A"])],
    )
    documents = [
        Document(path="log.pdf", facts=log),
        Document(path="cert.pdf", facts=Other(description="Shipping certificate")),
    ]
    record = GenericRecord(
        title="Shipping certificate",
        issuer="Acme Training",
        people=[NamedParty(name="Lee, Dana", role="trainee")],
        dates=[LabelledDate(label="expires", date=date(2027, 3, 2))],
    )
    ctx = AuditContext(as_of=date(2026, 1, 1), activation_date=date(2026, 2, 1))
    binder = harness.Binder(
        root=None, context=ctx, profile=ProfileId.US_IND, extraction_model="x", cache=None, extraction="v5"
    )
    found = lookup.inspect(documents, ctx, ProfileId.US_IND, "Dana Lee", generic={"cert.pdf": record}, gaps=binder.gaps)
    assert found["named_in_other_documents"] == [
        {
            "path": "cert.pdf",
            "title": "Shipping certificate",
            "issuer": "Acme Training",
            "document_date": None,
            "named_as": ["trainee"],
            "dates": [{"label": "expires", "date": "2027-03-02"}],
            "signatures": [],
        }
    ]
    row = next(d for d in found["documents"] if d["path"] == "log.pdf")
    assert row["core_fields_null"]["fields"] == [
        "entries.0.end_date",
        "entries.0.pi_authorized",
        "entries.0.pi_authorized_on",
        "entries.0.start_date",
    ]
    plain = lookup.inspect(documents, ctx, ProfileId.US_IND, "Dana Lee")
    assert "named_in_other_documents" not in plain
    assert all("core_fields_null" not in d for d in plain["documents"])


def test_v5_2_reads_with_extraction_v5_and_production_is_unchanged():
    version = AGENTS["v5.2"]
    assert (version.parent, version.extraction, version.toolset, version.prompt) == ("v5", "v5", 2, "auditor-v5.md")
    assert version.manifest()["extraction"] == "v5"
    assert PRODUCTION == "v4.2"

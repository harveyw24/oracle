import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import pymupdf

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
from oracle.extract import (
    VARIANTS,
    Cached,
    batch_types,
    cache_key,
    classify,
    classify_batch,
    extract_binder,
    fact_schema,
    read_one,
)
from oracle.generic_record import GenericRecord, LabelledDate, NamedParty
from oracle.graph.profiles import ProfileId
from oracle.graph.projection import project
from oracle.llm import ClaudeCli, strict_schema
from oracle.notes import Note, with_notes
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
    assert llm.calls[2]["schema"] == with_notes(GenericRecord.model_json_schema())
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


def test_notes_are_in_the_v5_schema_and_leave_v4_alone():
    schema = fact_schema(DocType.CV, VARIANTS["v5"])
    assert schema["properties"]["notes"]["items"] == {"$ref": "#/$defs/Note"}
    assert schema["$defs"]["Note"]["properties"]["kind"]["enum"] == [
        "missing",
        "illegible",
        "ambiguous",
        "unexpected_format",
    ]
    assert "notes" not in fact_schema(DocType.CV, VARIANTS["v4"])["properties"]
    assert "Note" not in json.dumps(fact_schema(DocType.CV, VARIANTS["v4"]))
    assert "notes" in strict_schema(schema)["required"]


def test_notes_come_back_beside_the_facts_and_never_enter_the_document():
    answer = {
        "person_name": "Dana Lee",
        "notes": [
            {"field": "signature.signed_date", "kind": "illegible", "quote": "12/ /2025"},
            {"field": "bogus", "kind": "unknown"},
        ],
    }
    read = read_one(Scripted({"doc_type": "cv"}, answer), "cv.pdf", "TEXT", VARIANTS["v5"])
    assert read.notes == [Note(field="signature.signed_date", kind="illegible", quote="12/ /2025")]
    assert read.document.facts.person_name == "Dana Lee"
    assert "notes" not in read.document.facts.model_dump()
    assert (
        read.document
        == read_one(Scripted({"doc_type": "cv"}, {"person_name": "Dana Lee"}), "cv.pdf", "T", VARIANTS["v5"]).document
    )

    generic = Scripted(
        {"doc_type": "other"},
        {"doc_type": "other"},
        {"title": "Memo", "notes": [{"field": "issuer", "kind": "missing"}]},
    )
    read = read_one(generic, "memo.pdf", "TEXT", VARIANTS["v5"])
    assert read.notes == [Note(field="issuer", kind="missing", quote="")]
    assert "Note" in generic.calls[2]["schema"]["$defs"]


def test_notes_are_shown_in_get_facts_and_inspect_entity_rows_and_not_in_rule_inputs():
    cv = Document(path="cv.pdf", facts=CurriculumVitae(person_name="Dana Lee", signature=Signature(signed=True)))
    ctx = AuditContext(as_of=date(2026, 1, 1), activation_date=date(2026, 2, 1))
    binder = harness.Binder(
        root=None, context=ctx, profile=ProfileId.US_IND, extraction_model="x", cache=None, extraction="v5"
    )
    binder.documents = [cv]
    binder.notes = {"cv.pdf": [Note(field="signature.signed_date", kind="missing")]}
    shown = binder.gaps(cv)
    assert shown["core_fields_null"]["fields"] == ["signature.signed_date"]
    assert shown["extractor_notes"]["notes"] == [{"field": "signature.signed_date", "kind": "missing", "quote": ""}]
    row = lookup.documents_of([cv], {"cv.pdf"}, binder.gaps)[0]
    assert row["extractor_notes"] == shown["extractor_notes"]
    without = harness.Binder(
        root=None, context=ctx, profile=ProfileId.US_IND, extraction_model="x", cache=None, extraction="v5"
    )
    assert "extractor_notes" not in without.gaps(cv)
    with_notes_facts = project([cv], ctx)
    binder.notes = {}
    assert with_notes_facts == project(binder.documents, ctx)
    assert "notes" not in json.dumps(
        [r.model_dump() if hasattr(r, "model_dump") else repr(r) for r in with_notes_facts]
    )


def test_notes_prompt_text_is_in_v5_only():
    assert "Leave `notes` empty when you read everything cleanly" in VARIANTS["v5"].system
    assert "notes" not in VARIANTS["v4"].system


RULE = "Classify by what the document is, not what it is about."


def test_classification_rule_is_in_the_v5_prompt_and_not_in_v4():
    new, old = (
        Scripted({"doc_type": "other"}, {"doc_type": "other"}),
        Scripted({"doc_type": "other"}, {"doc_type": "other"}),
    )
    classify(new, "syn.pdf", "SYNOPSIS", VARIANTS["v5"])
    classify(old, "syn.pdf", "SYNOPSIS", VARIANTS["v4"])
    assert new.calls[0]["prompt"].startswith("Classify this document.\n\n" + RULE)
    assert "is other, unless it is itself one of the listed types" in new.calls[0]["prompt"]
    assert "- other: Any document that is not itself one of the other types" in new.calls[0]["prompt"]
    assert RULE not in old.calls[0]["prompt"]
    assert (
        "- other: Anything else: correspondence, agendas, rosters, schedules, and monitoring logs"
        in old.calls[0]["prompt"]
    )
    assert old.calls[0]["prompt"].startswith("Classify this document.\n\nTypes:\n- protocol:")
    assert len(new.calls) == 2 and "narrower types" in new.calls[1]["prompt"]


def test_first_page_variant_classifies_from_the_first_page_only():
    text = "--- page 1 ---\nPAGE ONE\n--- page 2 ---\nPAGE TWO"
    llm = Scripted({"doc_type": "protocol"})
    assert classify(llm, "p.pdf", text, VARIANTS["v5-firstpage"]) == DocType.PROTOCOL
    assert "PAGE ONE" in llm.calls[0]["prompt"] and "PAGE TWO" not in llm.calls[0]["prompt"]
    llm = Scripted({"doc_type": "protocol"})
    classify(llm, "p.pdf", text, VARIANTS["v5"])
    assert "PAGE TWO" in llm.calls[0]["prompt"]


def batch_answer(*pairs: tuple[str, str]) -> dict:
    return {"classifications": [{"path": path, "doc_type": kind} for path, kind in pairs]}


def test_batch_classification_asks_once_and_falls_back_for_an_omitted_path():
    texts = {"a.pdf": "A" * 2000, "b.pdf": "B text", "c.pdf": "C text"}
    llm = Scripted(
        batch_answer(
            ("a.pdf", "protocol"), ("c.pdf", "other"), ("ghost.pdf", "cv"), ("c.pdf", "cv"), ("a.pdf", "nonsense")
        ),
        {"doc_type": "cv"},
    )
    found = classify_batch(llm, texts, VARIANTS["v5-batch"])
    assert found == {"a.pdf": DocType.PROTOCOL, "c.pdf": DocType.OTHER}
    assert len(llm.calls) == 1
    prompt = llm.calls[0]["prompt"]
    assert prompt.count("Types:") == 1 and prompt.count("- protocol:") == 1
    assert "=== a.pdf ===\n" + "A" * 1500 + "\n\n=== b.pdf ===" in prompt
    assert "A" * 1501 not in prompt
    assert llm.calls[0]["schema"]["$defs"]["DocType"]["enum"][0] == "protocol"

    llm = Scripted(
        batch_answer(("a.pdf", "protocol"), ("c.pdf", "other")),
        {"doc_type": "cv"},
        {"person_name": "B"},
        {"title": "x"},
    )
    with ThreadPoolExecutor(1) as pool:
        batched = batch_types(llm, texts, VARIANTS["v5-batch"], pool)
    assert batched == {"a.pdf": DocType.PROTOCOL, "c.pdf": DocType.OTHER}
    read = read_one(llm, "b.pdf", "B text", VARIANTS["v5-batch"], batched.get("b.pdf"))
    assert read.document.facts.doc_type == DocType.CV
    assert len(llm.calls) == 3


def test_batch_extract_binder_classifies_per_binder_and_chunks(tmp_path):
    binder = tmp_path / "binder"
    binder.mkdir()
    for name in ("a", "b", "c"):
        pdf = pymupdf.open()
        pdf.new_page().insert_text((72, 72), f"document {name}")
        pdf.save(binder / f"{name}.pdf")
    llm = Scripted(
        batch_answer(("a.pdf", "cv"), ("b.pdf", "cv")),
        batch_answer(("c.pdf", "cv")),
        {"person_name": "A"},
        {"person_name": "B"},
        {"person_name": "C"},
    )
    variant = replace(VARIANTS["v5-batch"], batch=2)
    with patch.dict(VARIANTS, {"t": variant}):
        extraction = extract_binder(llm, binder, workers=1, variant="t")
    assert [d.facts.person_name for d in extraction.documents] == ["A", "B", "C"]
    assert [c["schema"].get("title") for c in llm.calls[:2]] == ["BatchAnswer"] * 2
    assert len(llm.calls) == 5


def test_batch_and_per_document_classification_never_share_a_cache_key():
    single, batch = Scripted({"doc_type": "cv"}), Scripted(batch_answer(("a.pdf", "cv")))
    classify(single, "a.pdf", "TEXT", VARIANTS["v5"])
    classify_batch(batch, {"a.pdf": "TEXT"}, VARIANTS["v5-batch"])
    keys = {cache_key("m", c["system"], c["prompt"], c["schema"], c["effort"]) for c in single.calls + batch.calls}
    assert len(keys) == 2
    v4 = Scripted({"doc_type": "cv"})
    classify(v4, "a.pdf", "TEXT", VARIANTS["v4"])
    assert cache_key("m", **{k: v4.calls[0][k] for k in ("system", "prompt", "schema")}) not in keys
    assert [VARIANTS[n].batch for n in ("v5", "v5-batch", "v5-firstpage")] == [0, 40, 0]
    assert VARIANTS["v5-firstpage"].first_page and not VARIANTS["v5-batch"].first_page

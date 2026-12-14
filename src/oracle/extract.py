"""PDF text to typed document facts with an LLM: classify the document, then fill its fact model."""

import hashlib
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

import pymupdf
from pydantic import BaseModel, ValidationError

from oracle import generic_record
from oracle.binder import normalize_document
from oracle.core_fields import core_fields, core_gaps
from oracle.documents import FACT_MODELS, DocType, Document
from oracle.generic_record import GenericRecord
from oracle.llm import LLM, GenerationLimitExceeded
from oracle.notes import Note, take_notes, with_notes

DESCRIPTIONS = {
    DocType.PROTOCOL: "Clinical study protocol body (title page, synopsis, procedures). Not a signature page.",
    DocType.PROTOCOL_SIGNATURE_PAGE: "Investigator's agreement / protocol signature page",
    DocType.INVESTIGATOR_BROCHURE: "Investigator's Brochure for the investigational product",
    DocType.IRB_LETTER: "Letter from an IRB / ethics board: approval, acknowledgement, or other determination",
    DocType.CONSENT_FORM: "Informed consent form for participants",
    DocType.FORM_1572: "Form FDA 1572 Statement of Investigator",
    DocType.CV: "Curriculum vitae of one person",
    DocType.MEDICAL_LICENSE: "Medical license or license verification for one person",
    DocType.GCP_CERTIFICATE: "Good Clinical Practice (GCP) training certificate for one person",
    DocType.FINANCIAL_DISCLOSURE: "Clinical investigator financial disclosure form",
    DocType.DELEGATION_LOG: "Site signature and delegation of authority log",
    DocType.TRAINING_LOG: "Protocol training log listing trainees",
    DocType.LAB_CERTIFICATE: "Laboratory CLIA certificate or CAP accreditation certificate",
    DocType.LAB_NORMAL_RANGES: "Laboratory reference (normal) ranges",
    DocType.EQUIPMENT_INVENTORY: "List or inventory of study equipment",
    DocType.EQUIPMENT_CALIBRATION: "Calibration or maintenance certificate for one piece of equipment",
    DocType.SPONSOR_REQUIREMENTS: "Sponsor site activation requirements or checklist with documentation parameters",
    DocType.IRB_ROSTER: "IRB membership roster listing members, capacities and affiliations",
    DocType.DATA_TOOL_SAMPLE: "Sample case report form, participant diary or questionnaire",
    DocType.PARTICIPANT_MATERIAL: "Participant information other than consent, e.g. instructions for use of study drug",
    DocType.ADVERTISEMENT: "Participant recruitment advertisement",
    DocType.FINANCIAL_ARRANGEMENT: "Clinical trial budget and payment terms between sponsor and institution",
    DocType.INSURANCE_STATEMENT: "Clinical trial insurance certificate or statement",
    DocType.AGREEMENT: "Clinical trial agreement or service provider agreement with signature blocks",
    DocType.IP_HANDLING_INSTRUCTIONS: "Pharmacy manual or investigational product handling instructions",
    DocType.SHIPMENT_RECORD: "Shipping and receipt record for investigational product or trial materials",
    DocType.UNBLINDING_PROCEDURE: "Emergency unblinding (decoding) procedure for a blinded study",
    DocType.SYSTEM_MANUAL: "User manual for the IRT/IWRS or eCRF/EDC system",
    DocType.SYSTEM_TRAINING_LOG: "Training log for the IRT/IWRS or eCRF/EDC systems with access dates",
    DocType.MONITORING_REPORT: "Site selection visit or site initiation visit monitoring report",
    DocType.IP_LABEL: "Sample label of the investigational product container",
    DocType.IND_ACKNOWLEDGMENT: "FDA acknowledgment letter for an IND, copy held by the site",
    DocType.CERTIFICATE_OF_ANALYSIS: "Certificate of analysis of an investigational product lot",
    DocType.OTHER: "Anything else: correspondence, agendas, rosters, schedules",
}

V2_DESCRIPTIONS = {
    DocType.IP_HANDLING_INSTRUCTIONS: "Pharmacy manual or investigational product handling instructions: storage, "
    "dispensing, accountability, returns. Not a procedure for breaking the blind and not a shipment record",
    DocType.UNBLINDING_PROCEDURE: "Emergency unblinding (decoding) procedure for a blinded study: how and by whom the "
    "treatment assignment is revealed in an emergency. Judge by content, whatever folder it is filed in",
    DocType.DELEGATION_LOG: "Site signature and delegation of authority log: a table of staff with delegated task "
    "codes, signatures and PI authorization. Not a contact list, roster, deviation, temperature, screening, "
    "enrollment or training log",
    DocType.TRAINING_LOG: "Protocol training log listing trainees with training dates. "
    "Not a screening, enrollment, deviation or delegation log",
    DocType.EQUIPMENT_CALIBRATION: "Calibration or maintenance certificate for one piece of equipment, with its "
    "calibration date, next due date and result. A log of periodic temperature readings or usage is other",
    DocType.LAB_CERTIFICATE: "Laboratory CLIA certificate or CAP accreditation certificate. "
    "Not a calibration certificate for equipment",
    DocType.FINANCIAL_ARRANGEMENT: "Clinical trial budget and payment terms between sponsor and institution, "
    "including a budget exhibit without signature blocks",
    DocType.AGREEMENT: "Clinical trial agreement or service provider agreement with signature blocks. "
    "A confidentiality or disclosure agreement is other",
}

V2_SCHEMA_NOTES = {
    ("Signature", "signed"): "True if a signature is present: a handwritten mark, /s/ name, an electronic-signature "
    "statement, or a printed or italic name with a date in the signature field. A blank signature line, with no "
    "name, is False.",
    ("Signature", "signer"): "Name shown in the signature field, if any",
    ("Signature", "signed_date"): "Date beside the signature, as printed; null if blank",
    ("LabCertificate", "expiration_date"): "Expiration date. For a CAP accreditation, the date by which reinspection "
    "should occur or the end of the accreditation period",
}


V3_DESCRIPTIONS = {
    **V2_DESCRIPTIONS,
    DocType.EQUIPMENT_CALIBRATION: "Calibration or maintenance certificate for one piece of equipment, with its "
    "calibration date, next due date and result. A table of periodic temperature or humidity readings, a "
    "min/max log or a usage log has no calibration date and is other",
    DocType.OTHER: DESCRIPTIONS[DocType.OTHER] + ", and monitoring logs of temperature, humidity or usage",
}


# Types a second question separates from the base type v3 gave, so every v3 classification stands unchanged.
V4_REFINEMENTS = {
    DocType.DELEGATION_TASK_MATRIX: "Sponsor or network table of delegation task codes and the roles each task may "
    "be delegated to. Not the site's delegation log, which names staff",
    DocType.IP_ACCOUNTABILITY_LOG: "Investigational product accountability record (DARF) or drug inventory log: dated "
    "rows of quantities received, dispensed, returned or destroyed, with the balance on hand",
}
V4_REFINABLE = frozenset(
    {DocType.OTHER, DocType.SPONSOR_REQUIREMENTS, DocType.IP_HANDLING_INSTRUCTIONS, DocType.SHIPMENT_RECORD}
)

V4_SCHEMA_NOTES = {
    **V2_SCHEMA_NOTES,
    ("DelegationEntry", "start_date"): "Date in the row's Start column: the first date printed after the task codes. "
    "Distinct from the date beside the PI's initials, even when they differ",
    ("DelegationEntry", "end_date"): "Date in the row's End column; null when that column is blank",
    ("AccountabilityEntry", "quantity_out"): "Units removed from stock on this row (dispensed, returned, damaged, "
    "destroyed, transferred); null if blank",
}

# A date in a narrow table column wraps its last year digit onto the next line ("30-Nov-202" then "6"). Extraction
# reads such a cell as no date, which hides every check on delegation start.
WRAPPED_DATE = re.compile(r"\b(\d{1,2}[- ][A-Za-z]{3}[- ])(\d{1,3})\n(\d{1,3})\b")


def rejoin_wrapped_dates(text: str) -> str:
    def join(match: re.Match) -> str:
        year = match[2] + match[3]
        return f"{match[1]}{year}" if len(year) == 4 else match[0]

    return WRAPPED_DATE.sub(join, text)


SYSTEM = (
    "You read documents from a clinical-trial site regulatory binder and return JSON that matches the schema. "
    "Copy values exactly as written. Use null when a value is absent; never guess. Dates are YYYY-MM-DD. "
    "Split addresses into street line, city, two-letter state and ZIP. "
    "Form edition dates and OMB expiration dates printed on blank forms are not signature or expiry dates."
)

SYSTEM_V5_1 = """\
You read one document from a clinical-trial site's regulatory binder and fill the JSON schema with what the document \
states.

Why it matters: a rule engine compares these fields across the binder's documents. It checks a license's expiry \
against the study's activation date, the name on a certificate against the delegation log, the version on a consent \
form against the IRB approval. A wrong value raises a false finding or hides a real one, so a wrong value is worse \
than null. Fields described as needed by the checks are the ones the rules read.

Formats vary. The same kind of document looks different at each institution: CVs in different layouts, a license \
verification printout or a wallet card, training certificates from different providers. Find each field by its \
meaning, not by its position on the page or the exact label beside it.

Dates. When a page shows several dates, choose each by its meaning: the date signed, issued, effective or completed, \
the date it expires, the version date. A form's edition date, a print or download date and an OMB expiration date \
are none of these. Write dates as YYYY-MM-DD.

Tables. Return one entry per row. A cell whose text wraps onto the next line belongs to the same row; rejoin it. A \
blank cell is null.

Never infer. A value that is absent or illegible is null: do not compute it from other values or fill in what is \
typical. Copy names, numbers and versions as printed. Split addresses into street line, city, two-letter state and \
ZIP."""

NOTES_PARAGRAPH = """\
Notes. Leave `notes` empty when you read everything cleanly. Add a note only when a value is absent, unreadable, open \
to two readings, or printed in a form the schema does not fit. A note gives the field path (for example \
signature.signed_date or entries.2.start_date), the kind (missing, illegible, ambiguous or unexpected_format) and a \
short verbatim quote from the page, empty when the value is missing. Notes never replace a value: still fill the \
field with your best reading or null."""

SYSTEM_V5 = f"{SYSTEM_V5_1}\n\n{NOTES_PARAGRAPH}"

CLASSIFY_RULE_V5 = """\
Classify by what the document is, not what it is about. A synopsis, log, plan, summary or correspondence about a \
protocol, an approval, training or a requirement is not that record: it is other, unless it is itself one of the \
listed types. Choose a listed type only when the document is that kind of record."""
V5_OTHER = (
    "Any document that is not itself one of the other types, however closely it relates to one: a summary, synopsis, "
    "plan, log or correspondence about a protocol, an approval, training or a requirement; correspondence, agendas, "
    "rosters, schedules, and monitoring logs of temperature, humidity or usage"
)

PROMPT = "Extract the fields of this {described}.\n\nFile path: {path}\n\n{text}"
PROMPT_V5 = "Document type: {doc_type}\nWhat it is: {described}\n\nFile path: {path}\n\n{text}"
CORE_NOTE = "Needed by the checks."


@dataclass(frozen=True)
class Variant:
    descriptions: dict[DocType, str]
    schema_notes: dict[tuple[str, str], str]
    normalize: bool
    ocr: bool = False
    rejoin_dates: bool = False
    refinements: dict[DocType, str] = field(default_factory=dict)
    refinable: frozenset[DocType] = frozenset()
    system: str = SYSTEM
    prompt: str = PROMPT
    core: bool = False
    generic: bool = False
    effort: str | None = None
    notes: bool = False
    classify_rule: str = ""
    batch: int = 0
    first_page: bool = False
    deviation_window: bool = False
    credential_rules: bool = False
    consent_parts: bool = False

    def described(self, doc_type: DocType) -> str:
        return {**DESCRIPTIONS, **self.descriptions, **self.refinements}[doc_type]

    @property
    def cache_namespace(self) -> str:
        return "ocr" if self.ocr else ""


V4 = Variant(
    V3_DESCRIPTIONS,
    V4_SCHEMA_NOTES,
    True,
    ocr=True,
    rejoin_dates=True,
    refinements=V4_REFINEMENTS,
    refinable=V4_REFINABLE,
)
V5 = replace(
    V4,
    descriptions={**V3_DESCRIPTIONS, DocType.OTHER: V5_OTHER},
    system=SYSTEM_V5,
    prompt=PROMPT_V5,
    core=True,
    generic=True,
    effort="low",
    notes=True,
    classify_rule=CLASSIFY_RULE_V5,
)
V5_2_REFINEMENTS = {
    **V4_REFINEMENTS,
    DocType.DEVIATION_LOG: "Site log of protocol deviations, one row each: reference, date occurred, date the site "
    "became aware, description, category (major or minor) and the IRB submission that reported it",
    DocType.IRB_CORRESPONDENCE_LOG: "Site log of submissions to and from the IRB, one row each: reference, date "
    "submitted, type of submission and a summary that may name the deviation reported",
    DocType.SPONSOR_REQUIREMENTS: "Sponsor requirements, site activation checklist or site management plan that states "
    "a documentation parameter: CV age, GCP certificate validity, or the number of days within which the site must "
    "report protocol deviations to the IRB",
}
DEVIATION_WINDOW_FIELDS = frozenset(
    ("SponsorRequirements", name)
    for name in (
        "deviation_report_days",
        "deviation_report_day_basis",
        "deviation_report_category",
        "deviation_report_from",
    )
)
V5_3_REFINEMENTS = {
    **V5_2_REFINEMENTS,
    DocType.TASK_CREDENTIAL: "Certificate, certification or training credential issued to one named person for a study "
    "task or procedure (for example central laboratory processing, specimen shipping, device or system use), with its "
    "issue date and, if printed, expiry. Not GCP certificates, CVs or licenses",
    DocType.ACTIVITY_LOG: "Site log of dated activities done on a study task, one row each: date, what was done and "
    "the initials or name of who did it (for example investigational product handling or specimen processing). Not "
    "temperature logs, the delegation log, the training log or accountability ledgers",
    DocType.SPONSOR_REQUIREMENTS: "Sponsor requirements, site activation checklist or site management plan that states "
    "a documentation parameter: CV age, GCP certificate validity, the number of days within which the site must "
    "report protocol deviations to the IRB, or a credential staff must hold for a task and the months after which "
    "it is reissued",
}
V5_4_REFINEMENTS = {
    **V5_3_REFINEMENTS,
    DocType.CONSENT_FORM: "Informed consent form, or a part of one: the main consent, an assent form, a parental "
    "permission form or its signature page, a translation, or a short form, with its version and version date as "
    "printed on that document",
}
BATCH_SIZE = 40
BATCH_CHARS = 1500
CLASSIFY_CHARS = 3000

VARIANTS = {
    "v1": Variant({}, {}, False),
    "v2": Variant(V2_DESCRIPTIONS, V2_SCHEMA_NOTES, True),
    "v3": Variant(V3_DESCRIPTIONS, V2_SCHEMA_NOTES, True, ocr=True),
    "v4": V4,
    "v5": V5,
    "v5-medium": replace(V5, effort="medium"),
    "v5-batch": replace(V5, batch=BATCH_SIZE),
    "v5-firstpage": replace(V5, first_page=True),
    "v5.1": replace(V5, batch=BATCH_SIZE, notes=False, system=SYSTEM_V5_1),
}
VARIANTS["v5.2"] = replace(VARIANTS["v5.1"], refinements=V5_2_REFINEMENTS, deviation_window=True)
VARIANTS["v5.3"] = replace(VARIANTS["v5.2"], refinements=V5_3_REFINEMENTS, credential_rules=True)
VARIANTS["v5.4"] = replace(VARIANTS["v5.3"], refinements=V5_4_REFINEMENTS, consent_parts=True)


class Classification(BaseModel):
    doc_type: DocType


class BatchItem(BaseModel):
    path: str
    doc_type: DocType


class BatchAnswer(BaseModel):
    classifications: list[BatchItem]


def cache_key(name: str, system: str, prompt: str, schema: dict, effort: str | None = None) -> str:
    """A request at a set effort is a different request; one at the default keeps the key it always had."""
    request = [name, system, prompt, schema, *([effort] if effort else [])]
    return hashlib.sha256(json.dumps(request).encode()).hexdigest()


def ask(llm: LLM, system: str, prompt: str, schema: dict, effort: str | None) -> dict:
    return llm.generate(system, prompt, schema, effort=effort) if effort else llm.generate(system, prompt, schema)


@dataclass
class Cached:
    """Wraps an LLM so identical requests are answered from disk."""

    llm: LLM
    root: Path
    full_usd: float = 0.0
    unpriced_hits: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def name(self) -> str:
        return self.llm.name

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict:
        """A hit costs nothing now; the price the call first paid, kept beside the answer, still counts in full_usd."""
        key = cache_key(self.llm.name, system, prompt, schema, effort)
        path, price = self.root / f"{key}.json", self.root / f"{key}.usd"
        if path.exists():
            with self._lock:
                if price.exists():
                    self.full_usd += float(price.read_text())
                else:
                    self.unpriced_hits += 1
            return json.loads(path.read_text())
        answer = ask(self.llm, system, prompt, schema, effort)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(answer))
        if (cost := getattr(self.llm, "last_cost", None)) is not None:
            price.write_text(str(cost))
            with self._lock:
                self.full_usd += cost
        return answer


@dataclass
class Extraction:
    documents: list[Document]
    errors: dict[str, str] = field(default_factory=dict)
    records: dict[str, GenericRecord] = field(default_factory=dict)
    gaps: dict[str, list[str]] = field(default_factory=dict)
    notes: dict[str, list[Note]] = field(default_factory=dict)


@dataclass
class Read:
    document: Document | None
    error: str | None = None
    record: GenericRecord | None = None
    gaps: list[str] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)


def read_pdf(path: Path) -> str:
    with pymupdf.open(path) as pdf:
        if pdf.needs_pass:
            raise ValueError("password-protected PDF")
        pages = [page.get_text() for page in pdf]
    if not any(page.strip() for page in pages):
        return ""
    return "\n".join(f"--- page {i} ---\n{text}" for i, text in enumerate(pages, 1))


# Protocols run past 20,000 characters and name their equipment and central lab late; a 12,000 cut lost both.
MAX_EXTRACT_CHARS = 80_000


def fact_schema(doc_type: DocType, variant: Variant = VARIANTS["v1"]) -> dict:
    schema = FACT_MODELS[doc_type].model_json_schema()
    schema["properties"].pop("doc_type")
    if not variant.deviation_window:
        for owner in (schema, *schema.get("$defs", {}).values()):
            for name, field_name in DEVIATION_WINDOW_FIELDS:
                if owner.get("title") == name:
                    owner["properties"].pop(field_name, None)
    if not variant.credential_rules and doc_type == DocType.SPONSOR_REQUIREMENTS:
        schema["properties"].pop("credential_rules", None)
        schema.get("$defs", {}).pop("CredentialRule", None)
        if not schema.get("$defs", True):
            del schema["$defs"]
    if not variant.consent_parts and doc_type == DocType.CONSENT_FORM:
        schema["properties"].pop("component", None)
        schema["properties"].pop("language", None)
    for (name, field_name), note in variant.schema_notes.items():
        for owner in (schema, *schema.get("$defs", {}).values()):
            if owner.get("title") == name and field_name in owner.get("properties", {}):
                owner["properties"][field_name]["description"] = note
    if variant.core:
        mark_core(schema, core_fields()[doc_type])
    return with_notes(schema) if variant.notes else schema


def nested(schema: dict, prop: dict) -> dict | None:
    """The object schema a property holds, directly, as a list item or as one branch of an optional."""
    for node in (prop, prop.get("items", {}), *prop.get("anyOf", ())):
        ref = node.get("$ref") or node.get("items", {}).get("$ref")
        if ref:
            return schema["$defs"][ref.rsplit("/", 1)[-1]]
    return None


def mark_core(schema: dict, paths: frozenset[str]) -> None:
    for path in sorted(paths):
        *parents, name = path.split(".")
        owner = schema
        for parent in parents:
            if parent not in owner["properties"]:
                owner = None
                break
            owner = nested(schema, owner["properties"][parent])
        if owner is None:
            continue
        if name not in owner["properties"]:
            continue
        prop = owner["properties"][name]
        description = prop.get("description", "")
        if CORE_NOTE not in description:
            prop["description"] = f"{description.rstrip('.')}. {CORE_NOTE}" if description else CORE_NOTE


def classify_text(text: str, variant: Variant, limit: int = CLASSIFY_CHARS) -> str:
    if variant.first_page:
        text = text.split("\n--- page 2 ---", 1)[0]
    return text[:limit]


def classify_head(variant: Variant) -> tuple[dict[DocType, str], str]:
    descriptions = {**DESCRIPTIONS, **variant.descriptions}
    kinds = "\n".join(f"- {t.value}: {d}" for t, d in descriptions.items())
    rule = f"{variant.classify_rule}\n\n" if variant.classify_rule else ""
    return descriptions, f"{rule}Types:\n{kinds}"


def classify(
    llm: LLM, rel_path: str, text: str, variant: Variant = VARIANTS["v1"], base: DocType | None = None
) -> DocType:
    """base is the type a batched call already gave; the refine step still runs on it."""
    if base is None:
        descriptions, head = classify_head(variant)
        prompt = f"Classify this document.\n\n{head}\n\nFile path: {rel_path}\n\n{classify_text(text, variant)}"
        schema = Classification.model_json_schema()
        schema["$defs"]["DocType"]["enum"] = [t.value for t in DocType if t in descriptions]
        base = Classification.model_validate(ask(llm, variant.system, prompt, schema, variant.effort)).doc_type
    if base not in variant.refinable:
        return base
    return refine(llm, rel_path, text, base, variant)


def classify_batch(llm: LLM, texts: dict[str, str], variant: Variant) -> dict[str, DocType]:
    """One call per chunk of documents. A path the answer omits, repeats or types outside the list is left out, and
    the caller classifies it alone."""
    descriptions, head = classify_head(variant)
    allowed = [t.value for t in DocType if t in descriptions]
    schema = BatchAnswer.model_json_schema()
    schema["$defs"]["DocType"]["enum"] = allowed
    found: dict[str, DocType] = {}
    paths = list(texts)
    for start in range(0, len(paths), variant.batch):
        chunk = paths[start : start + variant.batch]
        pages = "\n\n".join(f"=== {path} ===\n{classify_text(texts[path], variant, BATCH_CHARS)}" for path in chunk)
        prompt = (
            "Classify each document below. Return one entry per document, with its file path exactly as given."
            f"\n\n{head}\n\nDocuments:\n\n{pages}"
        )
        try:
            answer = ask(llm, variant.system, prompt, schema, variant.effort)
        except ValidationError, json.JSONDecodeError:
            continue
        items = answer.get("classifications") if isinstance(answer, dict) else None
        for item in items if isinstance(items, list) else []:
            try:
                entry = BatchItem.model_validate(item)
            except ValidationError:
                continue
            if entry.path in chunk and entry.path not in found and entry.doc_type.value in allowed:
                found[entry.path] = entry.doc_type
    return found


def refine(llm: LLM, rel_path: str, text: str, base: DocType, variant: Variant) -> DocType:
    """Ask whether a document of a broad type is one of the narrower types the variant adds."""
    options = {**variant.refinements, base: variant.described(base)}
    kinds = "\n".join(f"- {t.value}: {d}" for t, d in options.items())
    prompt = (
        f"This document was classified as {base.value}. Is it instead one of the narrower types below? "
        f"Answer {base.value} unless it clearly is.\n\nTypes:\n{kinds}\n\nFile path: {rel_path}\n\n"
        f"{classify_text(text, variant)}"
    )
    schema = Classification.model_json_schema()
    schema["$defs"]["DocType"]["enum"] = [t.value for t in options]
    return Classification.model_validate(ask(llm, variant.system, prompt, schema, variant.effort)).doc_type


def extract_document(
    llm: LLM, rel_path: str, text: str, variant: Variant = VARIANTS["v1"]
) -> tuple[Document | None, str | None]:
    read = read_one(llm, rel_path, text, variant)
    return read.document, read.error


def read_one(
    llm: LLM, rel_path: str, text: str, variant: Variant = VARIANTS["v1"], base: DocType | None = None
) -> Read:
    try:
        doc_type = classify(llm, rel_path, text, variant, base)
    except (ValidationError, json.JSONDecodeError, GenerationLimitExceeded) as error:
        return Read(None, f"Classification failed: {error}".splitlines()[0])
    generic = variant.generic and doc_type == DocType.OTHER
    described = generic_record.DESCRIPTION if generic else variant.described(doc_type)
    prompt = variant.prompt.format(
        doc_type=doc_type.value, described=described, path=rel_path, text=text[:MAX_EXTRACT_CHARS]
    )
    schema = GenericRecord.model_json_schema() if generic else fact_schema(doc_type, variant)
    if generic and variant.notes:
        schema = with_notes(schema)
    try:
        answer = ask(llm, variant.system, prompt, schema, variant.effort)
        notes = take_notes(answer) if variant.notes else []
        if generic:
            record = GenericRecord.model_validate(answer).normalized()
            return Read(Document(path=rel_path, facts=record.facts()), record=record, notes=notes)
        document = Document(path=rel_path, facts=FACT_MODELS[doc_type].model_validate({**answer, "doc_type": doc_type}))
    except (ValidationError, json.JSONDecodeError, GenerationLimitExceeded) as error:
        return Read(None, f"{doc_type} extraction failed: {error}".splitlines()[0])
    document = normalize_document(document) if variant.normalize else document
    return Read(document, gaps=core_gaps(document) if variant.core else [], notes=notes)


def batch_types(llm: LLM, texts: dict[str, str], variant: Variant, pool: ThreadPoolExecutor) -> dict[str, DocType]:
    if not variant.batch:
        return {}
    paths = list(texts)
    chunks = [{p: texts[p] for p in paths[i : i + variant.batch]} for i in range(0, len(paths), variant.batch)]
    found: dict[str, DocType] = {}
    for part in pool.map(lambda chunk: classify_batch(llm, chunk, variant), chunks):
        found.update(part)
    return found


def extract_binder(llm: LLM, binder: Path, workers: int = 4, variant: str = "v1") -> Extraction:
    chosen = VARIANTS[variant]
    pdfs = sorted(path for path in binder.rglob("*") if path.suffix.lower() == ".pdf" and path.is_file())
    result = Extraction(documents=[])
    with ThreadPoolExecutor(workers) as pool:
        texts: dict[str, str] = {}
        for pdf in pdfs:
            rel_path = pdf.relative_to(binder).as_posix()
            try:
                text = read_pdf(pdf)
            except (OSError, RuntimeError, ValueError) as error:
                result.errors[rel_path] = f"PDF could not be read: {error}".splitlines()[0]
                continue
            if not text:
                result.errors[rel_path] = "PDF has no extractable text. Supply a searchable copy or run OCR."
                continue
            if chosen.rejoin_dates:
                text = rejoin_wrapped_dates(text)
            texts[rel_path] = text
        batched = batch_types(llm, texts, chosen, pool)
        pending = {
            rel_path: pool.submit(read_one, llm, rel_path, text, chosen, batched.get(rel_path))
            for rel_path, text in texts.items()
        }
        for rel_path, future in pending.items():
            read = future.result()
            if read.document is not None:
                result.documents.append(read.document)
            if read.error:
                result.errors[rel_path] = read.error
            if read.record:
                result.records[rel_path] = read.record
            if read.gaps:
                result.gaps[rel_path] = read.gaps
            if read.notes:
                result.notes[rel_path] = read.notes
    return result

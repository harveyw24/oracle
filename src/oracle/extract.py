"""PDF text to typed document facts with an LLM: classify the document, then fill its fact model."""

import hashlib
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from pydantic import BaseModel, ValidationError

from oracle.binder import normalize_document
from oracle.documents import FACT_MODELS, DocType, Document
from oracle.llm import LLM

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


@dataclass(frozen=True)
class Variant:
    descriptions: dict[DocType, str]
    schema_notes: dict[tuple[str, str], str]
    normalize: bool
    ocr: bool = False
    rejoin_dates: bool = False
    refinements: dict[DocType, str] = field(default_factory=dict)
    refinable: frozenset[DocType] = frozenset()

    def described(self, doc_type: DocType) -> str:
        return {**DESCRIPTIONS, **self.descriptions, **self.refinements}[doc_type]

    @property
    def cache_namespace(self) -> str:
        return "ocr" if self.ocr else ""


VARIANTS = {
    "v1": Variant({}, {}, False),
    "v2": Variant(V2_DESCRIPTIONS, V2_SCHEMA_NOTES, True),
    "v3": Variant(V3_DESCRIPTIONS, V2_SCHEMA_NOTES, True, ocr=True),
    "v4": Variant(
        V3_DESCRIPTIONS,
        V4_SCHEMA_NOTES,
        True,
        ocr=True,
        rejoin_dates=True,
        refinements=V4_REFINEMENTS,
        refinable=V4_REFINABLE,
    ),
}

SYSTEM = (
    "You read documents from a clinical-trial site regulatory binder and return JSON that matches the schema. "
    "Copy values exactly as written. Use null when a value is absent; never guess. Dates are YYYY-MM-DD. "
    "Split addresses into street line, city, two-letter state and ZIP. "
    "Form edition dates and OMB expiration dates printed on blank forms are not signature or expiry dates."
)


class Classification(BaseModel):
    doc_type: DocType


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

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        """A hit costs nothing now; the price the call first paid, kept beside the answer, still counts in full_usd."""
        key = hashlib.sha256(json.dumps([self.llm.name, system, prompt, schema]).encode()).hexdigest()
        path, price = self.root / f"{key}.json", self.root / f"{key}.usd"
        if path.exists():
            with self._lock:
                if price.exists():
                    self.full_usd += float(price.read_text())
                else:
                    self.unpriced_hits += 1
            return json.loads(path.read_text())
        answer = self.llm.generate(system, prompt, schema)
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
    for (name, field_name), note in variant.schema_notes.items():
        for owner in (schema, *schema.get("$defs", {}).values()):
            if owner.get("title") == name and field_name in owner.get("properties", {}):
                owner["properties"][field_name]["description"] = note
    return schema


def classify(llm: LLM, rel_path: str, text: str, variant: Variant = VARIANTS["v1"]) -> DocType:
    descriptions = {**DESCRIPTIONS, **variant.descriptions}
    kinds = "\n".join(f"- {t.value}: {d}" for t, d in descriptions.items())
    prompt = f"Classify this document.\n\nTypes:\n{kinds}\n\nFile path: {rel_path}\n\n{text[:3000]}"
    schema = Classification.model_json_schema()
    schema["$defs"]["DocType"]["enum"] = [t.value for t in DocType if t in descriptions]
    doc_type = Classification.model_validate(llm.generate(SYSTEM, prompt, schema)).doc_type
    if doc_type not in variant.refinable:
        return doc_type
    return refine(llm, rel_path, text, doc_type, variant)


def refine(llm: LLM, rel_path: str, text: str, base: DocType, variant: Variant) -> DocType:
    """Ask whether a document of a broad type is one of the narrower types the variant adds."""
    options = {**variant.refinements, base: variant.described(base)}
    kinds = "\n".join(f"- {t.value}: {d}" for t, d in options.items())
    prompt = (
        f"This document was classified as {base.value}. Is it instead one of the narrower types below? "
        f"Answer {base.value} unless it clearly is.\n\nTypes:\n{kinds}\n\nFile path: {rel_path}\n\n{text[:3000]}"
    )
    schema = Classification.model_json_schema()
    schema["$defs"]["DocType"]["enum"] = [t.value for t in options]
    return Classification.model_validate(llm.generate(SYSTEM, prompt, schema)).doc_type


def extract_document(
    llm: LLM, rel_path: str, text: str, variant: Variant = VARIANTS["v1"]
) -> tuple[Document | None, str | None]:
    try:
        doc_type = classify(llm, rel_path, text, variant)
    except (ValidationError, json.JSONDecodeError) as error:
        return None, f"Classification failed: {error}".splitlines()[0]

    model = FACT_MODELS[doc_type]
    described = variant.described(doc_type)
    prompt = f"Extract the fields of this {described}.\n\nFile path: {rel_path}\n\n{text[:MAX_EXTRACT_CHARS]}"
    try:
        answer = llm.generate(SYSTEM, prompt, fact_schema(doc_type, variant))
        document = Document(path=rel_path, facts=model.model_validate({**answer, "doc_type": doc_type}))
        return (normalize_document(document) if variant.normalize else document), None
    except (ValidationError, json.JSONDecodeError) as error:
        return None, f"{doc_type} extraction failed: {error}".splitlines()[0]


def extract_binder(llm: LLM, binder: Path, workers: int = 4, variant: str = "v1") -> Extraction:
    chosen = VARIANTS[variant]
    pdfs = sorted(path for path in binder.rglob("*") if path.suffix.lower() == ".pdf" and path.is_file())
    result = Extraction(documents=[])
    with ThreadPoolExecutor(workers) as pool:
        pending = {}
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
            pending[rel_path] = pool.submit(extract_document, llm, rel_path, text, chosen)
        for rel_path, future in pending.items():
            document, error = future.result()
            if document is not None:
                result.documents.append(document)
            if error:
                result.errors[rel_path] = error
    return result

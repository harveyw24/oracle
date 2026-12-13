"""PDF text to typed document facts with an LLM: classify the document, then fill its fact model."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from pydantic import BaseModel, ValidationError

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

    @property
    def name(self) -> str:
        return self.llm.name

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        key = hashlib.sha256(json.dumps([self.llm.name, system, prompt, schema]).encode()).hexdigest()
        path = self.root / f"{key}.json"
        if path.exists():
            return json.loads(path.read_text())
        answer = self.llm.generate(system, prompt, schema)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(answer))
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


def fact_schema(doc_type: DocType) -> dict:
    schema = FACT_MODELS[doc_type].model_json_schema()
    schema["properties"].pop("doc_type")
    return schema


def classify(llm: LLM, rel_path: str, text: str) -> DocType:
    kinds = "\n".join(f"- {t.value}: {d}" for t, d in DESCRIPTIONS.items())
    prompt = f"Classify this document.\n\nTypes:\n{kinds}\n\nFile path: {rel_path}\n\n{text[:3000]}"
    return Classification.model_validate(llm.generate(SYSTEM, prompt, Classification.model_json_schema())).doc_type


def extract_document(llm: LLM, rel_path: str, text: str) -> tuple[Document | None, str | None]:
    try:
        doc_type = classify(llm, rel_path, text)
    except (ValidationError, json.JSONDecodeError) as error:
        return None, f"Classification failed: {error}".splitlines()[0]

    model = FACT_MODELS[doc_type]
    prompt = (
        f"Extract the fields of this {DESCRIPTIONS[doc_type]}.\n\nFile path: {rel_path}\n\n{text[:MAX_EXTRACT_CHARS]}"
    )
    try:
        facts = model.model_validate({**llm.generate(SYSTEM, prompt, fact_schema(doc_type)), "doc_type": doc_type})
        return Document(path=rel_path, facts=facts), None
    except (ValidationError, json.JSONDecodeError) as error:
        return None, f"{doc_type} extraction failed: {error}".splitlines()[0]


def extract_binder(llm: LLM, binder: Path, workers: int = 4) -> Extraction:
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
            pending[rel_path] = pool.submit(extract_document, llm, rel_path, text)
        for rel_path, future in pending.items():
            document, error = future.result()
            if document is not None:
                result.documents.append(document)
            if error:
                result.errors[rel_path] = error
    return result

"""What the viewer shows about a binder, built from the files on disk and a document's facts.

The as-filed tree comes from the PDFs themselves. The organized tree and the document table come from
each document's facts, which today are the ground-truth facts and later will be the extractor's output.
Everything else derived from truth.json beyond the header lives in `GroundTruth`.
"""

from collections import defaultdict
from datetime import date, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from oracle.binder import lab_key, person_key, version_key
from oracle.context import AuditContext
from oracle.documents import DocType, Document, Facts
from oracle.findings import CHECKS
from oracle.graph.catalog_requirements import catalog
from oracle.graph.concepts import schema
from oracle.graph.ontology import ontology
from oracle.graph.profiles import ProfileId
from oracle.synth.dataset import BLURBS, Truth, binder_dirs, load_truth
from oracle.synth.defects import DEFECTS, TRAPS, WORLD_DEFECTS, WORLD_TRAPS
from oracle.synth.truth import defects as held_out
from oracle.synth.truth.verify import check_tier, check_title
from oracle.web.ontology_graph import profile_graph
from oracle.web.site_view import site_schema

D = DocType


class Section(StrEnum):
    """The canonical eBinder sections, in binder order (docs/research/verified/ebinder-structure.md section 2.2)."""

    PROTOCOL = "Protocol and amendments"
    BROCHURE = "Investigator's Brochure"
    IRB = "IRB and ethics"
    CONSENT = "Informed consent"
    PARTICIPANT_MATERIALS = "Participant materials and recruitment"
    FDA_FORMS = "FDA forms and investigator statement"
    FINANCIAL_DISCLOSURE = "Financial disclosure"
    AGREEMENTS = "Agreements and insurance"
    PERSONNEL = "Study personnel"
    DELEGATION = "Delegation and training"
    LABORATORY = "Laboratory"
    EQUIPMENT = "Equipment"
    INVESTIGATIONAL_PRODUCT = "Investigational product"
    SYSTEMS = "Study systems"
    MONITORING = "Sponsor and monitoring"
    CORRESPONDENCE = "Correspondence"


SECTIONS: dict[DocType, Section] = {
    D.PROTOCOL: Section.PROTOCOL,
    D.PROTOCOL_SIGNATURE_PAGE: Section.PROTOCOL,
    D.INVESTIGATOR_BROCHURE: Section.BROCHURE,
    D.IRB_LETTER: Section.IRB,
    D.IRB_ROSTER: Section.IRB,
    D.CONSENT_FORM: Section.CONSENT,
    D.PARTICIPANT_MATERIAL: Section.PARTICIPANT_MATERIALS,
    D.ADVERTISEMENT: Section.PARTICIPANT_MATERIALS,
    D.FORM_1572: Section.FDA_FORMS,
    D.IND_ACKNOWLEDGMENT: Section.FDA_FORMS,
    D.FINANCIAL_ARRANGEMENT: Section.AGREEMENTS,
    D.INSURANCE_STATEMENT: Section.AGREEMENTS,
    D.AGREEMENT: Section.AGREEMENTS,
    D.FINANCIAL_DISCLOSURE: Section.FINANCIAL_DISCLOSURE,
    D.CV: Section.PERSONNEL,
    D.MEDICAL_LICENSE: Section.PERSONNEL,
    D.GCP_CERTIFICATE: Section.PERSONNEL,
    D.DELEGATION_LOG: Section.DELEGATION,
    D.TRAINING_LOG: Section.DELEGATION,
    D.DELEGATION_TASK_MATRIX: Section.DELEGATION,
    D.LAB_CERTIFICATE: Section.LABORATORY,
    D.LAB_NORMAL_RANGES: Section.LABORATORY,
    D.EQUIPMENT_INVENTORY: Section.EQUIPMENT,
    D.EQUIPMENT_CALIBRATION: Section.EQUIPMENT,
    D.IP_HANDLING_INSTRUCTIONS: Section.INVESTIGATIONAL_PRODUCT,
    D.SHIPMENT_RECORD: Section.INVESTIGATIONAL_PRODUCT,
    D.IP_ACCOUNTABILITY_LOG: Section.INVESTIGATIONAL_PRODUCT,
    D.IP_LABEL: Section.INVESTIGATIONAL_PRODUCT,
    D.UNBLINDING_PROCEDURE: Section.INVESTIGATIONAL_PRODUCT,
    D.CERTIFICATE_OF_ANALYSIS: Section.INVESTIGATIONAL_PRODUCT,
    D.SYSTEM_MANUAL: Section.SYSTEMS,
    D.SYSTEM_TRAINING_LOG: Section.SYSTEMS,
    D.DATA_TOOL_SAMPLE: Section.SYSTEMS,
    D.SPONSOR_REQUIREMENTS: Section.MONITORING,
    D.DEVIATION_LOG: Section.CORRESPONDENCE,
    D.IRB_CORRESPONDENCE_LOG: Section.CORRESPONDENCE,
    D.TASK_CREDENTIAL: Section.DELEGATION,
    D.ACTIVITY_LOG: Section.INVESTIGATIONAL_PRODUCT,
    D.MONITORING_REPORT: Section.MONITORING,
    D.OTHER: Section.CORRESPONDENCE,
}
UNCLASSIFIED = "Unclassified"

VERSION_FIELDS = ("version", "edition", "protocol_version")
EFFECTIVE_FIELDS = (
    "effective_date",
    "approval_date",
    "issue_date",
    "completion_date",
    "calibration_date",
    "irb_approval_stamp_date",
    "edition_date",
    "version_date",
    "letter_date",
)
EXPIRY_FIELDS = ("expiration_date", "next_due_date")

EVIDENCE_TYPES: dict[str, set[DocType]] = {
    "irb": {D.IRB_LETTER},
    "irb.protocol_version_not_approved": {D.IRB_LETTER, D.PROTOCOL},
    "irb.consent_version_not_approved": {D.IRB_LETTER, D.CONSENT_FORM},
    "form1572": {D.FORM_1572},
    "form1572.subinvestigator_not_listed": {D.FORM_1572, D.DELEGATION_LOG},
    "form1572.irb_mismatch": {D.FORM_1572, D.IRB_LETTER},
    "protocol": {D.PROTOCOL, D.PROTOCOL_SIGNATURE_PAGE},
    "pi": {D.FORM_1572, D.DELEGATION_LOG, D.PROTOCOL_SIGNATURE_PAGE, D.IRB_LETTER},
    "cv": {D.CV},
    "license": {D.MEDICAL_LICENSE},
    "financial_disclosure": {D.FINANCIAL_DISCLOSURE},
    "delegation": {D.DELEGATION_LOG},
    "training": {D.TRAINING_LOG, D.DELEGATION_LOG},
    "training.gcp_missing": {D.DELEGATION_LOG},
    "training.gcp_expired": {D.GCP_CERTIFICATE},
    "training.gcp_expiring_soon": {D.GCP_CERTIFICATE},
    "lab": {D.LAB_CERTIFICATE},
    "lab.normal_ranges_missing": {D.LAB_NORMAL_RANGES},
    "lab.identity_mismatch": {D.LAB_CERTIFICATE, D.FORM_1572},
    "equipment": {D.EQUIPMENT_CALIBRATION, D.EQUIPMENT_INVENTORY},
    "equipment.calibration_missing": {D.EQUIPMENT_INVENTORY, D.PROTOCOL},
    "ib": {D.INVESTIGATOR_BROCHURE},
    "irb.composition_invalid": {D.IRB_ROSTER},
    "training.system_missing": {D.SYSTEM_TRAINING_LOG, D.DELEGATION_LOG},
    "training.system_after_access": {D.SYSTEM_TRAINING_LOG, D.DELEGATION_LOG},
    "identity": {D.CV, D.MEDICAL_LICENSE, D.TRAINING_LOG, D.DELEGATION_LOG},
    "advertisement": {D.ADVERTISEMENT, D.IRB_LETTER},
    "agreement": {D.AGREEMENT},
    "ip_label": {D.IP_LABEL},
    "blinding": {D.UNBLINDING_PROCEDURE},
}


class Brief(BaseModel):
    check: str
    tier: str
    title: str
    subject: str
    subject_id: str


class Injection(BaseModel):
    name: str
    target: str
    note: str = ""
    label: str = ""


class BinderSummary(BaseModel):
    id: str
    split: str
    difficulty: str
    layout: str
    under_ind: bool
    title: str
    blurb: str
    note: str
    as_of: date
    activation_date: date
    findings_by_tier: dict[str, int]
    defects: list[str]
    expected: list[Brief]


class Signing(StrEnum):
    SIGNED = "signed"
    UNSIGNED = "unsigned"
    NOT_APPLICABLE = "not_applicable"


class Status(StrEnum):
    CURRENT = "current"
    EXPIRING = "expiring"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


class DocumentRow(BaseModel):
    """One row of the document table. Every field but the path is None when the document has no facts."""

    path: str
    doc_type: DocType | None = None
    version: str | None = None
    signature: Signing | None = None
    effective: date | None = None
    expires: date | None = None
    status: Status | None = None


class Folder(BaseModel):
    name: str
    documents: list[str] = []
    folders: list[Folder] = []


class BinderDetail(BaseModel):
    summary: BinderSummary
    facts_source: str
    documents: dict[str, DocumentRow]
    filed: Folder
    organized: Folder


class ExpectedFinding(BaseModel):
    check: str
    subject: str
    subject_label: str
    tier: str
    title: str
    action: str
    documents: list[str]


class GroundTruth(BaseModel):
    defects: list[Injection]
    traps: list[Injection]
    expected: list[ExpectedFinding]
    facts: dict[str, dict[str, Any]]


def find_binder(data_root: Path, binder_id: str) -> Path | None:
    return next((d for d in binder_dirs(data_root, "all") if d.name == binder_id), None)


def subject_names(documents: list[Document]) -> dict[str, str]:
    names = {}
    for doc in documents:
        for field in ("person_name", "investigator_name"):
            if isinstance(name := getattr(doc.facts, field, None), str) and name:
                names.setdefault(f"person:{person_key(name)}", name)
        lab = getattr(doc.facts, "laboratory", None)
        if name := getattr(doc.facts, "laboratory_name", None) or getattr(lab, "name", None):
            names.setdefault(f"lab:{lab_key(name)}", name)
    return names


def subject_label(subject: str, names: dict[str, str]) -> str:
    if subject in names:
        return names[subject]
    if subject == "study":
        return "Study"
    kind, _, rest = subject.partition(":")
    words = [w.upper() if w in ACRONYMS else w for w in (rest or kind).replace("-", " ").replace("_", " ").split()]
    label = " ".join(words)
    return label[:1].upper() + label[1:]


ACRONYMS = {"bp", "ecg", "ekg", "irb", "cta", "ip", "pi", "cv", "gcp", "ib", "edc", "irt"}


def ranked(truth: Truth) -> list:
    return sorted(truth.expected, key=lambda e: (check_tier(e.check), e.check, e.subject))


TRAP_LABELS = {
    "certification_near_limit": "Central-lab certification near its limit",
    "certification_not_delegated": "Old certification for staff not delegated the task",
    "configured": "Trial configuration and the records it requires",
    "deviation_at_limit": "Deviation reported on the last allowed day",
    "deviation_found_late": "Deviation reported on time from when it was found",
    "deviation_minor_unreported": "Minor deviation not reported to the IRB",
    "handling_by_nurse_verified": "Nurse signs as verifier, not as handler",
    "logger_at_limit": "Temperature logger peaks at the limit",
    "logger_excursion_resolved": "Temperature excursion with a sponsor disposition",
    "conditional_before_final": "Conditional IRB letter, later final",
    "cta_draft_copy": "Draft agreement beside the executed one",
    "departed_staff": "Departed staff member",
    "gcp_r2_course": "GCP course under ICH E6(R2)",
    "gcp_without_expiry": "GCP certificate with no expiry",
    "irb_other_site_letter": "IRB letter for an affiliate site",
    "lab_alias": "Lab named by an alias",
    "misleading_1572_filename": "1572 file named DRAFT",
    "name_variants": "Investigator name variants",
    "omb_expired_1572": "1572 form past its OMB date",
    "poc_lab": "Waived point-of-care lab",
    "roster_superseded": "Last year's IRB roster",
    "gcp_renewed": "Expired GCP beside its renewal",
    "cv_superseded": "Older CV beside the current one",
    "calibration_prior": "Last year's calibration",
    "sponsor_lenient_cv": "Sponsor accepts older CVs",
    "staff_name_variants": "Staff name variants",
    "superseded_normal_ranges": "Superseded ranges sheet",
    "trained_on_approval_day": "Trained on the approval day",
    "unlisted_staff_documents": "Extra staff paperwork",
    "unsigned_1572_copy": "Unsigned 1572 copy beside the signed one",
    "hazmat_near_limit": "Hazmat training near the three-year limit",
    "hazmat_not_shipper": "Old hazmat certificate for a non-shipper",
}
HELD_OUT_ACTION = "Held-out issue type: no oracle check; see the answer key"


TRAP_NOTES = {
    "configured": "The trial's product, ages and languages call for extra records: a DEA registration, an assent form, "
    "a translated consent. Those it needs are on file, and look-alikes (a Schedule IV product, adults only, English "
    "only) need nothing more.",
}


def trap(name: str, target: str) -> Injection:
    note = TRAP_NOTES.get(name) or injection_note(name)
    return Injection(name=name, target=slot_label(target), note=note, label=TRAP_LABELS.get(name, name))


SLOT_NAMES = {
    "subi": "Sub-investigator",
    "pi": "Principal investigator",
    "local_lab": "Local lab",
    "central_lab": "Central lab",
    "asset": "Equipment",
}


def slot_label(target: str) -> str:
    if not target or "." in target or target.isdigit():
        return ""
    head, number = target.rstrip("0123456789"), target[len(target.rstrip("0123456789")) :]
    name = SLOT_NAMES.get(head) or head.replace("_", " ").capitalize()
    return f"{name} {number}" if number and head != "asset" else name


def injection_note(name: str) -> str:
    fn = {
        **DEFECTS,
        **WORLD_DEFECTS,
        **TRAPS,
        **WORLD_TRAPS,
        **held_out.DEFECTS,
        **held_out.WORLD_DEFECTS,
        **held_out.TRAPS,
        **held_out.V4_TRAPS,
    }.get(name)
    return " ".join((fn.__doc__ or "").split("\n\n")[0].split()) if fn else ""


def summarize(truth: Truth) -> BinderSummary:
    names = subject_names(truth.documents)
    tiers = {f"P{tier}": 0 for tier in range(4)}
    for e in truth.expected:
        tiers[check_tier(e.check).name] += 1
    spec = truth.spec
    return BinderSummary(
        id=spec.id,
        split=spec.split,
        difficulty=spec.difficulty,
        layout=spec.layout,
        under_ind=spec.under_ind,
        title=spec.title,
        blurb=BLURBS.get(spec.id, ""),
        note=spec.note,
        as_of=truth.as_of,
        activation_date=truth.activation_date,
        findings_by_tier=tiers,
        defects=[name for name, _ in spec.defects],
        expected=[
            Brief(
                check=e.check,
                tier=check_tier(e.check).name,
                title=check_title(e.check),
                subject=subject_label(e.subject, names),
                subject_id=e.subject,
            )
            for e in ranked(truth)
        ],
    )


def list_binders(data_root: Path) -> list[BinderSummary]:
    return [summarize(load_truth(d)) for d in binder_dirs(data_root, "all")]


def pdf_paths(binder_root: Path) -> list[str]:
    return [pdf.relative_to(binder_root).as_posix() for pdf in sorted(binder_root.rglob("*.pdf"))]


def filed(paths: list[str]) -> Folder:
    """The folder tree as the site filed it. A flat binder is a root with documents and no folders."""
    root = Folder(name="")
    for path in paths:
        folder = root
        for part in path.split("/")[:-1]:
            folder = next((f for f in folder.folders if f.name == part), None) or _append(folder, part)
        folder.documents.append(path)
    return root


def _append(parent: Folder, name: str) -> Folder:
    parent.folders.append(child := Folder(name=name))
    return child


def subfolder(facts: Facts) -> tuple[str, str] | None:
    """(grouping key, folder name) for documents filed per person or per lab, as in the canonical layout."""
    if SECTIONS[facts.doc_type] is Section.PERSONNEL and (name := getattr(facts, "person_name", None)):
        key = person_key(name)
        return key, ", ".join(part.capitalize() for part in reversed(key.split("-")))
    if SECTIONS[facts.doc_type] is Section.LABORATORY:
        lab = getattr(facts, "laboratory", None)
        if name := getattr(facts, "laboratory_name", None) or (lab and lab.name):
            return lab_key(name), name
    return None


def organized(paths: list[str], facts: dict[str, Facts]) -> Folder:
    """Every document placed into its canonical section by type. Documents without facts go to Unclassified."""
    sections = {section: Folder(name=f"{number:02d} {section}") for number, section in enumerate(Section, 1)}
    unclassified = Folder(name=UNCLASSIFIED)
    groups: dict[tuple[Section, str], Folder] = {}
    type_order = list(DocType)
    for path in sorted(paths, key=lambda p: (type_order.index(facts[p].doc_type) if p in facts else 0, p)):
        if path not in facts:
            unclassified.documents.append(path)
            continue
        section = SECTIONS[facts[path].doc_type]
        folder = sections[section]
        if group := subfolder(facts[path]):
            key, name = group
            if (section, key) not in groups:
                groups[(section, key)] = _append(folder, name)
            folder = groups[(section, key)]
        folder.documents.append(path)
    for folder in sections.values():
        folder.folders.sort(key=lambda f: f.name.lower())
    return Folder(name="", folders=[*sections.values(), *([unclassified] if unclassified.documents else [])])


def _first(facts: Facts, fields: tuple[str, ...]) -> Any:
    return next((value for field in fields if (value := getattr(facts, field, None))), None)


def effective(facts: Facts) -> date | None:
    signature = getattr(facts, "signature", None)
    return _first(facts, EFFECTIVE_FIELDS) or (signature and signature.signed_date)


def signing(facts: Facts) -> Signing:
    if "signature" not in type(facts).model_fields:
        return Signing.NOT_APPLICABLE
    return Signing.SIGNED if facts.signature and facts.signature.signed else Signing.UNSIGNED


def superseded(facts: dict[str, Facts]) -> set[str]:
    """Paths replaced by a later version or a more recent document of the same kind for the same subject."""
    lineages: dict[tuple, list[tuple[tuple, str]]] = defaultdict(list)
    for path, f in facts.items():
        lineage = (f.doc_type, subject(f), getattr(f, "certifier", None), getattr(f, "determination", None))
        recency = (version_key(_first(f, VERSION_FIELDS)), effective(f) or date.min)
        lineages[lineage].append((recency, path))
    return {path for group in lineages.values() for recency, path in group if recency < max(group)[0]}


def status(expires: date | None, ctx: AuditContext, *, is_superseded: bool = False) -> Status:
    """Uses the thresholds of `AuditContext.lapse`: a record that lapses before planned activation is expired."""
    if is_superseded:
        return Status.SUPERSEDED
    if expires is None:
        return Status.CURRENT
    if expires < ctx.activation_date:
        return Status.EXPIRED
    if expires < ctx.activation_date + timedelta(days=ctx.warning_days):
        return Status.EXPIRING
    return Status.CURRENT


def document_rows(paths: list[str], facts: dict[str, Facts], ctx: AuditContext) -> dict[str, DocumentRow]:
    old = superseded({p: facts[p] for p in paths if p in facts})
    rows = {}
    for path in paths:
        if (f := facts.get(path)) is None:
            rows[path] = DocumentRow(path=path)
            continue
        expires = _first(f, EXPIRY_FIELDS)
        rows[path] = DocumentRow(
            path=path,
            doc_type=f.doc_type,
            version=_first(f, VERSION_FIELDS),
            signature=signing(f),
            effective=effective(f),
            expires=expires,
            status=status(expires, ctx, is_superseded=path in old),
        )
    return rows


def detail(binder_dir: Path) -> BinderDetail:
    truth = load_truth(binder_dir)
    paths = pdf_paths(binder_dir / "binder")
    # Ground-truth facts are a dev aid. Swap this line for the extractor's documents and nothing else changes.
    facts, facts_source = {doc.path: doc.facts for doc in truth.documents}, "ground truth"
    ctx = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    return BinderDetail(
        summary=summarize(truth),
        facts_source=facts_source,
        documents=document_rows(paths, facts, ctx),
        filed=filed(paths),
        organized=organized(paths, facts),
    )


def subject(facts: Facts) -> str | None:
    if name := getattr(facts, "person_name", None):
        return f"person:{person_key(name)}"
    lab = getattr(facts, "laboratory", None)
    if lab_name := getattr(facts, "laboratory_name", None) or (lab and lab.name):
        return f"lab:{lab_key(lab_name)}"
    if asset := getattr(facts, "asset_id", None):
        return f"equipment:{asset}"
    return None


def evidence(check: str, finding_subject: str, documents: list[Document]) -> list[str]:
    types = EVIDENCE_TYPES.get(check) or EVIDENCE_TYPES.get(check.split(".")[0], set())
    return [
        doc.path for doc in documents if doc.facts.doc_type in types and subject(doc.facts) in (None, finding_subject)
    ]


def ground_truth(truth: Truth) -> GroundTruth:
    names = subject_names(truth.documents)
    expected = [
        ExpectedFinding(
            check=e.check,
            subject=e.subject,
            subject_label=subject_label(e.subject, names),
            tier=check_tier(e.check).name,
            title=check_title(e.check),
            action=CHECKS[e.check].action if e.check in CHECKS else HELD_OUT_ACTION,
            documents=evidence(e.check, e.subject, truth.documents),
        )
        for e in ranked(truth)
    ]
    return GroundTruth(
        defects=[Injection(name=n, target=t, note=injection_note(n)) for n, t in truth.spec.defects],
        traps=[trap(n, t) for n, t in truth.spec.traps],
        expected=expected,
        facts={doc.path: doc.facts.model_dump(mode="json") for doc in truth.documents},
    )


def resolve_document(binder_dir: Path, relative: str) -> Path | None:
    root = (binder_dir / "binder").resolve()
    target = (root / relative).resolve()
    if target.is_relative_to(root) and target.is_file() and target.suffix == ".pdf":
        return target
    return None


def ontology_view(data_root: Path) -> dict:
    """Record kinds and fields are observed by projecting the dev binders' truth documents."""
    sample = []
    for binder in binder_dirs(data_root, "dev"):
        truth = load_truth(binder)
        sample.append((truth.documents, AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)))
    view = ontology(sample)
    for profile in view["profiles"]:
        profile["graph"] = profile_graph(profile["id"])
        profile["schema"] = schema(ProfileId(profile["id"]))
        profile["catalog"] = catalog(ProfileId(profile["id"]))
        profile["board"] = site_schema(ProfileId(profile["id"]))
    return view

"""Named, immutable agent versions: prompt, toolset, skills, verification and the model for each step.

A run records the version's config in its manifest. A version's parent follows from its name (v3.2 branches from v3,
v3 follows v2) unless it names a base, and it lists exactly what changed.
"""

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from pathlib import Path

PROMPTS = Path(__file__).parent / "prompts"

BASE_TOOLS = (
    "run_checks",
    "get_facts",
    "inspect_entity",
    "get_requirements",
    "search_documents",
    "list_documents",
    "read_document",
)


LATER_FIELDS = {
    "toolset",
    "catalog",
    "report",
    "max_session_usd",
    "max_corrections",
    "request_limit",
    "timeout_seconds",
}


@dataclass(frozen=True)
class AgentVersion:
    """A limit left as None takes the caller's default, as every version before v6.1 did; a set limit is a ceiling."""

    name: str
    prompt: str
    world_model: bool
    tools: tuple[str, ...]
    skills: tuple[str, ...] = ()
    verify: str = "none"
    cite: bool = False
    review_sources: bool = False
    models: tuple[tuple[str, str], ...] = (("extraction", "arm"), ("auditor", "arm"))
    extraction: str = "v1"
    max_issues: int = 10
    reinstate: bool = False
    strict_rejections: bool = False
    changes: tuple[str, ...] = ()
    title: str = ""
    base: str | None = None
    toolset: int | None = None
    catalog: bool | None = None
    report: str | None = None
    max_session_usd: float | None = None
    max_corrections: int | None = None
    request_limit: int | None = None
    timeout_seconds: int | None = None

    @property
    def parent(self) -> str | None:
        if self.base:
            return self.base
        head, dot, _ = self.name.rpartition(".")
        if dot:
            return head
        number = int(self.name.removeprefix("v"))
        return f"v{number - 1}" if number > 1 else None

    def instructions(self) -> str:
        text = (PROMPTS / self.prompt).read_text().strip().replace("{max_issues}", str(self.max_issues))
        if not self.world_model:
            return text
        from oracle.ontology.render import render

        return f"{text}\n\n{render(catalog=self.catalog)}"

    def manifest(self) -> dict:
        """JSON-shaped, so it compares equal to the copy a run directory stored. Fields added after v6 appear only
        when set, so earlier versions' manifests are unchanged."""
        return {
            **{
                key: list(value) if isinstance(value, tuple) else value
                for key, value in asdict(self).items()
                if key != "base" and not (key in LATER_FIELDS and value is None)
            },
            "names": SCHEME,
            "parent": self.parent,
            "models": dict(self.models),
            "prompt_sha256": sha256((PROMPTS / self.prompt).read_bytes()).hexdigest(),
            "instructions_sha256": sha256(self.instructions().encode()).hexdigest(),
            **(
                {"verifier_prompt_sha256": sha256((PROMPTS / "verifier-v1.md").read_bytes()).hexdigest()}
                if "pass" in self.verify
                else {}
            ),
        }


V1 = AgentVersion(
    name="v1",
    title="Baseline harness",
    prompt="auditor-v1.md",
    world_model=False,
    tools=BASE_TOOLS,
    changes=("First harness: four numbered instructions over seven read-only tools.",),
)
V2 = AgentVersion(
    name="v2",
    title="Adds the world model",
    prompt="auditor-v1.md",
    world_model=True,
    tools=BASE_TOOLS,
    changes=("Appends the rendered ontology world model (entities, role slots, tasks, dated events, requirements).",),
)
V3 = AgentVersion(
    name="v3",
    title="Skills, fact corrections and citations",
    prompt="auditor-v3.md",
    world_model=True,
    tools=(*BASE_TOOLS, "correct_fact", "review_issues"),
    skills=("triage", "correct-extraction", "guided-review", "verify-draft", "cite-evidence"),
    verify="in-loop",
    cite=True,
    changes=(
        "Prompt v3: situation, role, tasks, principles and skills replace the four-step instruction list.",
        "Reviewer principles: content over labels, conditional requirements, conventions, extraction first,"
        " no repeats.",
        "Tool correct_fact: the agent fixes an extracted value with a verified quote and the checks rerun; logged.",
        "Tool review_issues: in-loop verification of the draft against current checks, duplicates and quotes.",
        "Evidence: code attaches page, quote and requirement source to check issues; uncited model-only issues drop.",
    ),
)
V3_1 = AgentVersion(
    name="v3.1",
    title="Reviews the page behind each issue",
    prompt="auditor-v3.md",
    world_model=True,
    tools=V3.tools,
    skills=V3.skills,
    verify="in-loop",
    cite=True,
    review_sources=True,
    changes=(
        "review_issues shows the page text behind each check-backed issue and asks for correct_fact when the text"
        " contradicts it. Targets check findings that rest on one misread fact (an end date, a required-equipment"
        " list).",
    ),
)

V3_2 = AgentVersion(
    name="v3.2",
    title="Adds a separate verifier",
    prompt="auditor-v3.md",
    world_model=True,
    tools=V3.tools,
    skills=V3.skills,
    verify="in-loop+pass",
    cite=True,
    models=(("extraction", "arm"), ("auditor", "arm"), ("verifier", "arm")),
    changes=(
        "Verification skill in a separate context: a fresh call with prompts/verifier-v1.md, which never saw the"
        " proposing session, keeps or drops each model-only issue against its cited pages. Its model is a step of"
        " its own, so a different model can verify.",
    ),
)

V4 = AgentVersion(
    name="v4",
    title="Better extraction inputs, checks kept unless rejected",
    prompt="auditor-v4.md",
    world_model=True,
    tools=V3.tools,
    skills=V3.skills,
    verify="in-loop",
    cite=True,
    extraction="v2",
    max_issues=20,
    reinstate=True,
    changes=(
        "Extraction v2: sharper document-type descriptions (unblinding procedure, delegation, training, calibration,"
        " budget, agreement), a signature description that counts a printed name with a date, normalizers that mark"
        " such a signature signed and treat a delegation log with no entries as no log.",
        "Reinstate-or-justify: code keeps every run_checks finding unless the answer rejects it in rejected_checks"
        " with a quote that is on the cited page; reinstated findings and rejections are logged.",
        "Check issues are ordered by engine rank. The answer holds up to 20 issues.",
        "Prompt v4: drops the sentence that an older CV is not a defect, which contradicts cv.stale.",
    ),
)

V5 = AgentVersion(
    name="v5",
    title="Reads scanned pages, accepts only refuting rejections",
    prompt="auditor-v5.md",
    world_model=True,
    tools=V3.tools,
    skills=V3.skills,
    verify="in-loop",
    cite=True,
    extraction="v3",
    max_issues=20,
    reinstate=True,
    strict_rejections=True,
    changes=(
        "Extraction v3: image-only PDFs get a hidden text layer from local OCR (rapidocr, 330 dpi) before any reader"
        " sees them; temperature and usage logs are described as other, not calibration. Own extraction cache.",
        "A rejection is accepted only if its quote is on the cited page, names the finding's subject (or its topic for"
        " a study-level finding) and, for a dated finding, shows a date.",
        "Prompt v5: tells the agent what a rejection quote must show.",
    ),
)

V6 = AgentVersion(
    name="v6",
    base="v5",
    title="Reads sponsor rules and reconciles ledgers",
    prompt="auditor-v6.md",
    world_model=True,
    tools=V3.tools,
    skills=V3.skills,
    verify="in-loop",
    cite=True,
    extraction="v4",
    max_issues=20,
    reinstate=True,
    strict_rejections=True,
    changes=(
        "Extraction v4: a date whose year wraps onto the next line in a narrow table column is rejoined before"
        " extraction, so delegation start dates are read. Two new document types: a sponsor delegation task matrix"
        " (task code to allowed roles) and an IP accountability ledger (dated rows of quantities in, out and balance).",
        "Check delegation.task_not_permitted_by_sponsor: a delegated task held by a role the sponsor task matrix filed"
        " in the binder does not allow.",
        "Checks ip.accountability_balance_mismatch and ip.accountability_receipt_mismatch: each ledger balance follows"
        " from the previous balance and the quantities in and out, and units received match the IP shipment receipts.",
        "Prompt v6: the guided review reads sponsor documents and other-typed documents as requirements to check the"
        " binder against, and checks the arithmetic of logs with quantities.",
    ),
)

V6_1 = AgentVersion(
    name="v6.1",
    base="v6",
    title="One prioritized report, scoped to anything that slows or endangers the trial",
    prompt="auditor-v6.1.md",
    world_model=True,
    catalog=False,
    toolset=2,
    tools=V3.tools,
    skills=("triage", "correct-extraction", "review", "prioritize", "verify-draft", "cite-evidence"),
    verify="in-loop",
    cite=True,
    extraction="v4",
    max_issues=40,
    reinstate=True,
    strict_rejections=True,
    report="prioritized",
    max_session_usd=3.0,
    max_corrections=12,
    request_limit=60,
    timeout_seconds=900,
    changes=(
        "Prompt v6.1: scope is anything that would block, slow or endanger the trial, such as a credential expiring"
        " during the study, most severe first. Skills are renamed workflows; the guided review becomes a method (read"
        " sponsor and other-typed documents as rules, look up requirements with get_requirements and inspect_entity,"
        " compare). Per-document requirement facts, the conditional-requirements principle and uncited conventions are"
        " removed; a ripple-effect principle asks for the root cause and the downstream issues it causes.",
        "World model: render(catalog=False), the new ontology render without the requirement catalog.",
        "Toolset 2: read_document reads PDF pages by range and names the next range; search_documents returns page"
        " numbers, a total and next_offset; inspect_entity shows an entity's role, tasks, duties, connections, check"
        " status (passed, violated, not evaluated) and dependency paths; get_requirements looks up by check id,"
        " requirement, document type, role, person or topic, with paging.",
        "One prioritized report: the agent tiers its own issues P0-P3 by the world model's criteria and orders check"
        " findings and its own issues together. Code orders by tier (check findings keep their catalog tier), keeps the"
        " agent's order within a tier, puts reinstated findings at the end of their tier, and caps from the bottom.",
        "Answer schema adds overview, total_found and truncated; issues carry a tier instead of a severity. Up to 40.",
        "A failed session (budget, timeout, invalid or missing output) falls back to the ranked run_checks findings,"
        " marked agent_incomplete with the error.",
        "Limits on the version: $3 per session, 12 corrections, 60 model requests, 900 s.",
    ),
)

V6_2 = AgentVersion(
    name="v6.2",
    base="v6.1",
    title="World model with the requirement catalog",
    prompt="auditor-v6.1.md",
    world_model=True,
    catalog=True,
    toolset=2,
    tools=V6_1.tools,
    skills=V6_1.skills,
    verify="in-loop",
    cite=True,
    extraction="v4",
    max_issues=40,
    reinstate=True,
    strict_rejections=True,
    report="prioritized",
    max_session_usd=3.0,
    max_corrections=12,
    request_limit=60,
    timeout_seconds=900,
    changes=("World model: render(catalog=True), which adds the requirement catalog to the rendered ontology.",),
)

V6_3 = AgentVersion(
    name="v6.3",
    base="v6.1",
    title="Extraction v5: fields by meaning, core fields flagged, generic records",
    prompt="auditor-v6.1.md",
    world_model=True,
    catalog=False,
    toolset=2,
    tools=V6_1.tools,
    skills=V6_1.skills,
    verify="in-loop",
    cite=True,
    extraction="v5",
    max_issues=40,
    reinstate=True,
    strict_rejections=True,
    report="prioritized",
    max_session_usd=3.0,
    max_corrections=12,
    request_limit=60,
    timeout_seconds=900,
    changes=(
        "Extraction v5 system prompt: says why a wrong value is worse than null, that one document type looks different"
        " across institutions so fields are found by meaning, how to choose among several dates, how to read tables,"
        " and never to infer.",
        'Extraction v5 document prompt names the type and what it is instead of "Extract the fields of this ...".',
        'Core fields: the fields the checks read, computed by projecting probe documents, are marked "Needed by the'
        ' checks" in the extraction schema.',
        "A core field extracted as null is flagged in get_facts and in inspect_entity's documents as core_fields_null,"
        " to re-read the page: a misread or a real gap. No new check.",
        "A document classified as other is read into a generic record (title, issuer, document date, people and"
        " organizations with roles, labelled dates, signatures, stated requirements); its facts stay Other with the"
        " title as description. get_facts shows the record, and inspect_entity lists the records that name the entity"
        " under named_in_other_documents.",
        "The extractor may add notes (missing, illegible, ambiguous, unexpected_format, with a quote) where it could"
        " not read a value cleanly; get_facts and inspect_entity's documents show them as extractor_notes beside"
        " core_fields_null. No rule reads them.",
        "The v5 classification prompt classifies by what a document is, not what it is about: a synopsis, log, plan,"
        " summary or correspondence about a protocol, approval, training or requirement is other.",
        "Extraction effort is part of the variant and passed to the Claude CLI: low for v5 (v5-medium for comparison);"
        " cached answers are keyed by effort.",
    ),
)

V6_4 = replace(
    V6_2,
    name="v6.4",
    base="v6.2",
    title="Catalog world model with batched classification",
    extraction="v5.1",
    changes=(
        "Extraction v5.1: the v5 extraction prompt, fields and classification rule, with classification batched 40"
        " documents to a call (path and first 1,500 characters each) and extractor notes off.",
    ),
)

V6_5 = replace(
    V6_4,
    name="v6.5",
    base="v6.4",
    title="Catalog world model that joins deviation and IRB logs",
    extraction="v5.2",
    changes=(
        "Extraction v5.2: the v5.1 variant plus two document types, a protocol deviation log and an IRB correspondence"
        " log, and sponsor requirements fields for the window in which deviations are reported to the IRB (days,"
        " working or calendar, category, counted from awareness or occurrence). Documents typed other may be reread as"
        " sponsor requirements when they state such a window.",
        "Check deviation.irb_submission_overdue (P1): a major deviation whose IRB submission is dated after the"
        " window from awareness, or that has none once the window has passed. With no sponsor window in the binder"
        " the check does not run.",
    ),
)

V6_6 = replace(
    V6_5,
    name="v6.6",
    base="v6.5",
    title="Catalog world model that joins staff credentials and task logs to the delegation log",
    extraction="v5.3",
    changes=(
        "Extraction v5.3: the v5.2 variant plus two document types, a task credential (person, credential, scope,"
        " issuer, issued, expires) and an activity log (log kind, task, dated entries with who did each), and sponsor"
        " requirements credential rules (credential, task, months until reissue).",
        "Check training.task_credential_lapsed (P1): staff delegated the task a sponsor ties to a credential have no"
        " credential issued within the sponsor's reissue period at activation. No credential rule in the binder, no"
        " check.",
        "Check delegation.log_entry_not_delegated (P1): an activity-log entry made by a person (named, or initials"
        " that fit exactly one known person) who does not hold the log's task on the delegation log on the entry's"
        " date. Initials that fit nobody or several people are not judged.",
    ),
)

V7 = replace(
    V6_6,
    name="v7",
    base="v6.6",
    title="Catalog world model with consent components, task log titles read as tasks and credential gaps at P2",
    extraction="v5.4",
    changes=(
        "Check training.task_credential_lapsed is P2: a lapsed task credential stops that person doing the task, which"
        " blocks enrollment work, not site activation.",
        "Activity log titles that spell out investigational product (or IMP, investigational drug) resolve to the IP"
        " task of the delegation legend, so delegation.log_entry_not_delegated judges IP handling logs.",
        "Extraction v5.4: the v5.3 variant plus a consent component (main, assent, parental permission, translation,"
        " short form) and language; components inherit the parent consent version and are not judged as standalone"
        " consents for version and date checks, and appear in get_facts and the consent version node.",
    ),
)

AGENTS = {
    version.name: version for version in (V1, V2, V3, V3_1, V3_2, V4, V5, V6, V6_1, V6_2, V6_3, V6_4, V6_5, V6_6, V7)
}
SCHEME = 2
SPEC_ALIASES = {"v3-pass": "v3.2"}
RENAMED = {
    **SPEC_ALIASES,
    "v4.1": "v5",
    "v4.2": "v6",
    "v5": "v6.1",
    "v5.1": "v6.2",
    "v5.2": "v6.3",
    "v5.3": "v6.4",
    "v5.4": "v6.5",
    "v5.5": "v6.6",
    "v5.6": "v7",
}
PROMOTED = ("v1", "v2", "v3", "v4", "v5", "v6", "v7")
PRODUCTION = PROMOTED[-1]
LEGACY_PREFIXES = {"agent:": "v1", "agent+onto:": "v2"}


def is_legacy(recorded: dict | None) -> bool:
    """A record without the naming scheme was written before the 2026-12-13 rename, so its names are the old ones."""
    return not recorded or recorded.get("names") != SCHEME


def current_name(name: str, recorded: dict | None) -> str:
    return RENAMED.get(name, name) if is_legacy(recorded) else name


def parse_spec(spec: str, recorded: dict | None = None, stored: bool = False) -> tuple[AgentVersion, str] | None:
    """agent:<model> is v1, agent+onto:<model> is v2, agent-<version>:<model> names any version. A spec read back from
    a run folder is stored=True, with the manifest entry that recorded it, and its version name goes through RENAMED
    unless that entry carries the current naming scheme."""
    for prefix, name in LEGACY_PREFIXES.items():
        if spec.startswith(prefix):
            return AGENTS[name], spec.removeprefix(prefix)
    if spec.startswith("agent-"):
        name, _, backend = spec.removeprefix("agent-").partition(":")
        name = current_name(name, recorded) if stored else SPEC_ALIASES.get(name, name)
        if name in AGENTS and backend:
            return AGENTS[name], backend
    return None

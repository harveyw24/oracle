"""Named, immutable agent versions: prompt, toolset, skills, verification and the model for each step.

A run records the version's config in its manifest. A version's parent follows from its name (v3.2 branches from v3,
v3 follows v2) unless it names a base, and it lists exactly what changed.
"""

from dataclasses import asdict, dataclass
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


@dataclass(frozen=True)
class AgentVersion:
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
        text = (PROMPTS / self.prompt).read_text().strip()
        if not self.world_model:
            return text
        from oracle.ontology.render import render

        return f"{text}\n\n{render()}"

    def manifest(self) -> dict:
        """JSON-shaped, so it compares equal to the copy a run directory stored."""
        return {
            **{
                key: list(value) if isinstance(value, tuple) else value
                for key, value in asdict(self).items()
                if key != "base"
            },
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

V4_1 = AgentVersion(
    name="v4.1",
    title="Reads scanned pages, accepts only refuting rejections",
    prompt="auditor-v4.1.md",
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
        "Prompt v4.1: tells the agent what a rejection quote must show.",
    ),
)

V4_2 = AgentVersion(
    name="v4.2",
    base="v4.1",
    title="Reads sponsor rules and reconciles ledgers",
    prompt="auditor-v4.2.md",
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
        "Prompt v4.2: the guided review reads sponsor documents and other-typed documents as requirements to check the"
        " binder against, and checks the arithmetic of logs with quantities.",
    ),
)

AGENTS = {version.name: version for version in (V1, V2, V3, V3_1, V3_2, V4, V4_1, V4_2)}
RENAMED = {"v3-pass": "v3.2"}
PRODUCTION = "v4.2"
LEGACY_PREFIXES = {"agent:": "v1", "agent+onto:": "v2"}


def parse_spec(spec: str) -> tuple[AgentVersion, str] | None:
    """agent:<model> is v1, agent+onto:<model> is v2, agent-<version>:<model> names any version."""
    for prefix, name in LEGACY_PREFIXES.items():
        if spec.startswith(prefix):
            return AGENTS[name], spec.removeprefix(prefix)
    if spec.startswith("agent-"):
        name, _, backend = spec.removeprefix("agent-").partition(":")
        name = RENAMED.get(name, name)
        if name in AGENTS and backend:
            return AGENTS[name], backend
    return None

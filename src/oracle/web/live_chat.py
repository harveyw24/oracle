"""Live chat over a binder: the audit harness with follow-up turns, every turn saved like an evaluation run.

A conversation is one run folder `live-<time>-<binder>` under the runs root. Turn 1 is saved as
`<binder>.session.json`; turn n is saved as `<binder>.t<n>.session.json`. Every turn runs the agent version with
CHAT_PREAMBLE before its instructions, so the agent answers, looks something up or runs the audit as the message needs.
Follow-ups continue the session: the Claude CLI resumes its saved session, and PydanticAI models (Anthropic API and
Codex) take the prior messages.
Only the binder's PDFs, the dates and the profile reach the model. The answer key is never read.
"""

import os
import shutil
import statistics
import tempfile
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from oracle import ocr
from oracle.agents import AGENTS, PRODUCTION
from oracle.calibrate import EXTRACTION_CACHE, TASK, write_json
from oracle.context import AuditContext
from oracle.extract import VARIANTS
from oracle.graph.profiles import ProfileId
from oracle.harness import TIMEOUT_SECONDS, Binder, run_session
from oracle.isolation import copy_pdfs
from oracle.llm import ollama_models
from oracle.session_log import SIDECAR_SUFFIX, ActivityCallback, ActivityKind
from oracle.synth.dataset import binder_dirs, load_truth
from oracle.web.runs import arm_identity, child, paths_with_suffix, read_object

OLLAMA_ENABLE = "Install Ollama, run `ollama pull {model}`, start `ollama serve` and reload."
MODELS = [
    {
        "id": "anthropic:claude-haiku-5-5",
        "name": "Claude Haiku 5.5",
        "detail": "Anthropic API · billed per turn",
        "label": "Claude Haiku 5.5 on the Anthropic API, hosted and billed",
        "hosted": True,
        "needs": "ANTHROPIC_API_KEY",
        "enable": "Set ANTHROPIC_API_KEY and restart.",
    },
    {
        "id": "claude:claude-haiku-5-5",
        "name": "Claude Haiku 5.5 (CLI)",
        "detail": "Claude CLI · billed per turn",
        "label": "Claude Haiku 5.5 through the Claude CLI, hosted and billed",
        "hosted": True,
        "needs": "claude",
        "enable": "Install the Claude CLI and restart.",
    },
    {
        "id": "codex:gpt-5.6-terra@medium",
        "name": "Codex Terra",
        "detail": "Codex CLI · plan credits",
        "label": "Codex Terra, hosted on plan credits",
        "hosted": True,
        "needs": "codex",
        "enable": "Install the Codex CLI and restart.",
    },
    {
        "id": "ollama:qwen3:8b",
        "name": "Qwen3 8B",
        "detail": "Ollama · local, free, one request at a time",
        "label": "Qwen3 8B on local Ollama, free but slow",
        "hosted": False,
        "needs": "ollama:qwen3:8b",
        "enable": OLLAMA_ENABLE.format(model="qwen3:8b"),
    },
    {
        "id": "ollama:qwen3.5:9b",
        "name": "Qwen3.5 9B",
        "detail": "Ollama · local, free, one request at a time",
        "label": "Qwen3.5 9B on local Ollama, free but slow",
        "hosted": False,
        "needs": "ollama:qwen3.5:9b",
        "enable": OLLAMA_ENABLE.format(model="qwen3.5:9b"),
    },
]
CITATION_PROMPT = (
    "Cite supporting PDFs with Markdown links to exact binder-relative file paths, for example "
    "[approval letter](IRB/approval.pdf#page=2). Include #page=N when you know the page and encode spaces as %20."
)
CHAT_PREAMBLE = f"""<chat>
You are chatting with the site's regulatory coordinator about one binder. These chat rules come before the
instructions that follow. Read each message and do only what it needs:
- A greeting, thanks or general question: answer in the reply field without calling tools.
- A question about something in the binder, such as a person, a date, a document or a log entry: find it with
  list_documents, search_documents and read_document, and answer from what the pages say. Do not call run_checks,
  get_facts, inspect_entity or review_issues for it: they read the whole binder and can take minutes.
- A question about readiness, problems or what to fix, or a request for an audit: do the audit that the instructions
  describe, starting with run_checks, and fill in the issues. The task is: {TASK}
Leave the issues empty unless you ran the audit for this message. Keep the reply short and plain, and explain any
check you mention in words. {CITATION_PROMPT}
</chat>"""
CHAT_MESSAGE = (
    "The coordinator says: {message}\n\nAnswer only this message, as the chat rules say: reply directly, look it up "
    "in the pages, or run the audit if it asks about readiness, problems or what to fix."
)


class ChatError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class ActivityRow(TypedDict):
    id: int
    kind: ActivityKind
    label: str
    elapsed_seconds: float


@dataclass
class ChatJob:
    id: str
    conversation: str
    turn: int
    message: str | None
    estimate: dict | None = None
    started: float = field(default_factory=time.monotonic)
    activity: deque[ActivityRow] = field(default_factory=lambda: deque(maxlen=40))
    outcome: dict = field(default_factory=dict)
    abandoned: bool = False

    def report(self, kind: ActivityKind, label: str) -> None:
        self.activity.append(
            {
                "id": self.activity[-1]["id"] + 1 if self.activity else 1,
                "kind": kind,
                "label": label,
                "elapsed_seconds": round(time.monotonic() - self.started, 2),
            }
        )

    def snapshot(self) -> dict:
        return {
            "job": self.id,
            "status": "running",
            "conversation": self.conversation,
            "turn": self.turn,
            "message": self.message,
            "estimate": self.estimate,
            "activity": list(self.activity),
            "elapsed_seconds": round(time.monotonic() - self.started, 2),
            **self.outcome,
        }


def usable(option: dict, local: list[str] | None = None) -> bool:
    """An environment variable, a CLI on PATH, or an Ollama model the server has pulled. `local` is one probe of the
    Ollama server, shared by every Ollama model in a call; it never blocks for more than the probe timeout."""
    need = option["needs"]
    if need.startswith("ollama:"):
        pulled = ollama_models() if local is None else local
        wanted = need.removeprefix("ollama:")
        return bool(pulled) and wanted in {name.removesuffix(":latest") for name in pulled}
    return bool(os.environ.get(need)) if need.isupper() else shutil.which(need) is not None


def model_option(model: str) -> dict:
    option = next((row for row in MODELS if row["id"] == model), None)
    if option is None:
        raise ChatError(400, f"Unknown chat model {model}")
    return option


def case_id(binder: str, turn: int) -> str:
    return binder if turn == 1 else f"{binder}.t{turn}"


def agent_version(name: str | None) -> str:
    version = name or PRODUCTION
    if version not in AGENTS:
        raise ChatError(400, f"Unknown agent version {version}")
    return version


def arm_name(model: str, version: str) -> str:
    return f"agent-{version}:{model}"


def saved_costs(root: Path, model: str, version: str) -> tuple[list[float], list[float]]:
    """Costs of saved sessions of this agent and model: audits (eval runs and first live turns), then follow-ups."""
    audits, follow_ups = [], []
    for run in root.iterdir() if root.is_dir() else []:
        if not run.is_dir() or run.is_symlink():
            continue
        manifest = read_object(run, "manifest.json")
        for arm in run.iterdir():
            if not arm.is_dir() or arm.is_symlink() or arm.name == "answer-keys":
                continue
            identity = arm_identity(arm.name, manifest)
            if identity["kind"] != "agent" or (identity["backend"], identity["version"]) != (model, version):
                continue
            for case in paths_with_suffix(arm, ".session.json"):
                session = read_object(arm, f"{case}.session.json")
                cost = session.get("cost_usd")
                if isinstance(cost, int | float) and not session.get("error"):
                    (follow_ups if (session.get("turn") or 1) > 1 else audits).append(cost)
    return audits, follow_ups


EXAMPLES = Path(__file__).parent / "chat_examples"
LIVE_ROOT = Path(tempfile.gettempdir()) / "oracle-live"
PREPARED = LIVE_ROOT / "_prepared"


def seed_examples(runs_root: Path, examples: Path = EXAMPLES) -> None:
    """Copy the committed example conversations into the runs root once, so a fresh checkout has chat history."""
    for folder in sorted(examples.glob("live-*")) if examples.is_dir() else []:
        if not (runs_root / folder.name).exists():
            shutil.copytree(folder, runs_root / folder.name)


def pdf_signature(folder: Path) -> list:
    return [
        [f.relative_to(folder).as_posix(), s.st_size, s.st_mtime_ns]
        for f in sorted((folder / "binder").rglob("*.pdf"))
        if (s := f.stat())
    ]


class LiveChat:
    def __init__(
        self,
        data_root: Path,
        runs_root: Path,
        *,
        cache: Path = EXTRACTION_CACHE,
        cap_usd: float = 0.25,
        runner: Callable[..., dict] = run_session,
        timeout: float | None = None,
    ) -> None:
        self.data_root, self.runs_root, self.cache, self.cap_usd, self.runner = (
            data_root,
            runs_root,
            cache,
            cap_usd,
            runner,
        )
        self.timeout = timeout
        self.jobs: dict[str, ChatJob] = {}
        self.active_jobs: dict[str, ChatJob] = {}
        self.warming: set[str] = set()
        self.lock = threading.Lock()

    def options(self) -> dict:
        binders = []
        for folder in binder_dirs(self.data_root, "dev"):
            truth = load_truth(folder)
            binders.append(
                {
                    "id": folder.name,
                    "split": folder.parent.name,
                    "as_of": truth.as_of.isoformat(),
                    "activation": truth.activation_date.isoformat(),
                }
            )
        local = ollama_models() or []
        models = [{**option, "available": usable(option, local)} for option in MODELS]
        return {
            "models": models,
            "default_model": next((row["id"] for row in models if row["available"]), models[0]["id"]),
            "versions": [
                {"id": name, "title": AGENTS[name].title, "production": name == PRODUCTION} for name in reversed(AGENTS)
            ],
            "agent_version": PRODUCTION,
            "binders": binders,
            "cap_usd": self.cap_usd,
        }

    def conversations(self) -> list[dict]:
        """Saved conversations on this dataset's binders, newest first."""
        binders = {folder.name for folder in binder_dirs(self.data_root, "dev")}
        examples = {folder.name for folder in EXAMPLES.glob("live-*")} if EXAMPLES.is_dir() else set()
        rows = []
        for folder in self.runs_root.glob("live-*") if self.runs_root.is_dir() else []:
            state = read_object(folder, "conversation.json")
            if not state.get("turns") or state.get("binder") not in binders:
                continue
            manifest = read_object(folder, "manifest.json")
            arm = next(iter(manifest.get("models", [])), arm_name(state["model"], PRODUCTION))
            rows.append(
                {
                    "id": folder.name,
                    "binder": state["binder"],
                    "model": state["model"],
                    "agent_version": arm_identity(arm, manifest)["version"],
                    "title": next((turn["message"] for turn in state["turns"] if turn.get("message")), None)
                    or "Activation audit",
                    "turns": len(state["turns"]),
                    "updated": (folder / "conversation.json").stat().st_mtime,
                    "example": folder.name in examples,
                }
            )
        return sorted(rows, key=lambda row: row["updated"], reverse=True)

    def estimate(self, model: str, kind: str, version: str | None = None) -> dict:
        model_option(model)
        version = agent_version(version)
        if model.startswith("codex:"):
            return {"usd": None, "basis": "Codex turns are not metered here. They use plan credits.", "samples": 0}
        audits, follow_ups = saved_costs(self.runs_root, model, version)
        if kind == "follow_up" and follow_ups:
            return self.median(follow_ups, "saved live follow-up turns")
        if not audits:
            return {"usd": None, "basis": f"No saved {version} sessions on {model} to estimate from.", "samples": 0}
        found = self.median(audits, "saved audit sessions")
        if kind == "follow_up":
            found = {
                **found,
                "basis": f"Rough: the audit median, as a resumed turn re-sends the audit context. {found['basis']}",
            }
        return found

    @staticmethod
    def median(costs: list[float], label: str) -> dict:
        return {
            "usd": round(statistics.median(costs), 4),
            "basis": f"Median of {len(costs)} {label}. Extraction not yet cached costs extra.",
            "samples": len(costs),
        }

    def folder(self, conversation: str) -> Path:
        found = child(self.runs_root, conversation)
        if found is None or not conversation.startswith("live-") or not found.is_dir():
            raise ChatError(404, f"No conversation {conversation}")
        return found

    def conversation(self, conversation: str) -> dict:
        with self.lock:
            state = self._read_conversation(conversation)
            job = self.active_jobs.get(conversation)
            return {**state, "active_job": job.snapshot() if job else None}

    def _read_conversation(self, conversation: str) -> dict:
        folder = self.folder(conversation)
        state = read_object(folder, "conversation.json")
        if not state:
            raise ChatError(404, f"No conversation {conversation}")
        manifest = read_object(folder, "manifest.json")
        arm = next(iter(manifest.get("models", [])), arm_name(state["model"], PRODUCTION))
        return {"id": conversation, **state, "arm": arm, "agent_version": arm_identity(arm, manifest)["version"]}

    def start(
        self,
        conversation: str | None,
        binder: str,
        model: str,
        message: str | None,
        allow_hosted: bool,
        version: str | None = None,
    ) -> dict:
        option = model_option(model)
        version = agent_version(version)
        if not usable(option):
            raise ChatError(400, f"{option['name']} is unavailable. {option['enable']}")
        if option["hosted"] and not (allow_hosted or self._consented(conversation)):
            raise ChatError(403, f"{option['label']} spends money or credits. Choose it as the model to accept that.")
        if conversation is None:
            conversation = self.create(binder, model, version, consent=option["hosted"])
        question = (message or "").strip() or None
        with self.lock:
            state = self._read_conversation(conversation)
            if (state["binder"], state["model"]) != (binder, model):
                raise ChatError(400, "A conversation keeps its binder and model")
            if state["id"] in self.active_jobs:
                raise ChatError(409, "This conversation is still answering the last turn")
            turn = len(state["turns"]) + 1
            if turn > 1 and question is None:
                raise ChatError(400, "Write a follow-up question")
            job = ChatJob(str(uuid.uuid4()), state["id"], turn, question)
            self.jobs[job.id] = self.active_jobs[job.conversation] = job
        try:
            estimate = self.estimate(model, "audit" if turn == 1 else "follow_up", state["agent_version"])
            with self.lock:
                job.estimate = estimate
                started = job.snapshot()
            threading.Thread(target=self.work, args=(job, state, estimate), daemon=True).start()
            limit = self.timeout or AGENTS[state["agent_version"]].timeout_seconds or TIMEOUT_SECONDS
            watchdog = threading.Timer(limit, self.abandon, args=(job, limit))
            watchdog.daemon = True
            watchdog.start()
        except Exception:
            with self.lock:
                del self.active_jobs[job.conversation], self.jobs[job.id]
            raise
        return started

    def job(self, job: str) -> dict:
        with self.lock:
            entry = self.jobs.get(job)
            if entry is None:
                raise ChatError(404, f"No job {job}")
            return entry.snapshot()

    def delete(self, conversation: str) -> None:
        folder = self.folder(conversation)
        with self.lock:
            if conversation in self.active_jobs:
                raise ChatError(409, "This conversation is still answering a turn. Wait for it to finish.")
            if (EXAMPLES / conversation).exists():
                raise ChatError(403, "Example conversations are read-only")
            shutil.rmtree(folder)
            self.jobs = {id: job for id, job in self.jobs.items() if job.conversation != conversation}
        shutil.rmtree(LIVE_ROOT / conversation, ignore_errors=True)

    def prepared(self, folder: Path) -> Path | None:
        """The warmed copy of a binder with text layers, if it is still current with the source PDFs."""
        target = PREPARED / folder.name
        stamp = read_object(target, "stamp.json")
        current = stamp.get("signature") == pdf_signature(folder)
        return target / "binder" if current and (target / "binder").is_dir() else None

    def prepare(self, binder: str) -> dict:
        """Copy the binder and add text layers in the background, so a first turn finds both done."""
        folder = next((d for d in binder_dirs(self.data_root, "dev") if d.name == binder), None)
        if folder is None:
            raise ChatError(404, f"No binder {binder}")
        with self.lock:
            if binder in self.warming:
                return {"binder": binder, "status": "preparing"}
        if self.prepared(folder) is not None or not ocr.scanned(folder / "binder"):
            return {"binder": binder, "status": "ready"}
        with self.lock:
            if binder in self.warming:
                return {"binder": binder, "status": "preparing"}
            self.warming.add(binder)
        threading.Thread(target=self._warm, args=(folder,), daemon=True).start()
        return {"binder": binder, "status": "preparing"}

    def _warm(self, folder: Path) -> None:
        target = PREPARED / folder.name
        try:
            shutil.rmtree(target, ignore_errors=True)
            target.mkdir(parents=True)
            copy_pdfs(folder / "binder", target / "binder")
            ocr.add_text_layers(target / "binder", self.cache / "scan-text")
            write_json(target / "stamp.json", {"signature": pdf_signature(folder)})
        except Exception:
            shutil.rmtree(target, ignore_errors=True)
        finally:
            with self.lock:
                self.warming.discard(folder.name)

    def _consented(self, conversation: str | None) -> bool:
        if conversation is None:
            return False
        return bool(read_object(self.folder(conversation), "conversation.json").get("consent"))

    def create(self, binder: str, model: str, version: str, consent: bool = False) -> str:
        folder = next((d for d in binder_dirs(self.data_root, "dev") if d.name == binder), None)
        if folder is None:
            raise ChatError(404, f"No binder {binder}")
        name = f"live-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}-{binder}"
        run = self.runs_root / name
        arm = arm_name(model, version)
        (run / arm).mkdir(parents=True)
        write_json(
            run / "manifest.json",
            {
                "protocol": "live-chat",
                "split": "live",
                "models": [arm],
                "agents": {arm: {**AGENTS[version].manifest(), "backend": model}},
                "binders": {binder: {}},
            },
        )
        state = {"binder": binder, "model": model, "turns": [], "corrections": [], "consent": consent}
        write_json(run / "conversation.json", state)
        return name

    def abandon(self, job: ChatJob, limit: float) -> None:
        """Fail a turn still running at its limit. The worker thread cannot be stopped, so its result is dropped."""
        with self.lock:
            if job.outcome:
                return
            job.abandoned = True
            minutes = f"{limit / 60:g} minutes" if limit >= 60 else f"{limit:g} seconds"
            job.outcome = {
                "status": "error",
                "error": f"No answer after {minutes}, the agent's time limit. The model may be busy or stuck. "
                "Try again, or choose another model.",
            }
            del self.active_jobs[job.conversation]

    def work(self, job: ChatJob, state: dict, estimate: dict) -> None:
        def report(kind: ActivityKind, label: str) -> None:
            with self.lock:
                job.report(kind, label)

        try:
            record, corrections = self.run_turn(job, state, estimate, report)
            with self.lock:
                if job.abandoned:
                    return
                record["activity"] = list(job.activity)
                if not record["error"] or record["findings"] or record["reply"]:
                    write_json(
                        self.folder(job.conversation) / "conversation.json",
                        {
                            "binder": state["binder"],
                            "model": state["model"],
                            "turns": [*state["turns"], record],
                            "corrections": corrections,
                            "consent": state.get("consent", False),
                        },
                    )
                job.outcome = {
                    "status": "done",
                    "turn_record": {**record, "run": job.conversation, "arm": state["arm"]},
                }
                del self.active_jobs[job.conversation]
        except Exception as failure:
            with self.lock:
                if job.abandoned:
                    return
                job.outcome = {"status": "error", "error": f"{type(failure).__name__}: {failure}"}
                del self.active_jobs[job.conversation]

    def run_turn(self, job: ChatJob, state: dict, estimate: dict, activity: ActivityCallback) -> tuple[dict, list]:
        turn, message = job.turn, job.message
        run = self.folder(job.conversation)
        arm = child(run, state["arm"])
        if arm is None or not arm.is_dir():
            raise ChatError(404, "The conversation's saved audit folder is missing")
        folder = next(d for d in binder_dirs(self.data_root, "dev") if d.name == state["binder"])
        truth = load_truth(folder)
        resume = None
        if turn > 1:
            previous = read_object(arm, f"{case_id(state['binder'], turn - 1)}.session.json")
            resume = {"claude_session_id": previous.get("claude_session_id"), "messages": previous.get("messages")}
        workspace = LIVE_ROOT / job.conversation / "binder"
        if not workspace.exists():
            activity("status", "Preparing the binder")
            workspace.parent.mkdir(parents=True, exist_ok=True)
            ready = self.prepared(folder) if VARIANTS[AGENTS[state["agent_version"]].extraction].ocr else None
            if ready is not None:
                shutil.copytree(ready, workspace)
            else:
                copy_pdfs(folder / "binder", workspace)
        binder = Binder(
            root=workspace,
            context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
            profile=ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND,
            extraction_model=state["model"],
            cache=self.cache,
            corrections=list(state["corrections"]),
        )
        said = CHAT_MESSAGE.format(message=message) if message else None
        session = self.runner(
            binder,
            state["model"],
            said or TASK,
            version=AGENTS.get(state["agent_version"], AGENTS[PRODUCTION]),
            max_usd=self.cap_usd,
            follow_up=said if turn > 1 else None,
            resume=resume,
            persist=True,
            retries=3,
            activity=activity,
            chat=CHAT_PREAMBLE if said else None,
        )
        if job.abandoned:
            raise ChatError(504, "The turn ran past its time limit")
        activity("status", "Saving the turn")
        actual = None if state["model"].startswith("codex:") else session["cost_usd"]
        results = session.pop("tool_results_full", None)
        session.update(binder=state["binder"], model=state["model"], turn=turn, input_mode="agent_tools")
        session["findings_returned"] = len(session["findings"])
        name = case_id(state["binder"], turn)
        if results:
            write_json(arm / f"{name}{SIDECAR_SUFFIX}", results)
        write_json(arm / f"{name}.session.json", session)
        record = {
            "turn": turn,
            "case": name,
            "message": message,
            "reply": session.get("reply"),
            "issues": session["findings_returned"],
            "findings": session["findings"],
            "error": session.get("error"),
            "estimated_usd": estimate["usd"],
            "estimate_basis": estimate["basis"],
            "actual_usd": actual,
            "wall_seconds": session["wall_seconds"],
            "model_calls": len(session.get("model_calls") or []),
            "input_tokens": sum(c.get("input_tokens") or 0 for c in session.get("model_calls") or []),
            "output_tokens": sum(c.get("output_tokens") or 0 for c in session.get("model_calls") or []),
        }
        return record, session["corrections"]

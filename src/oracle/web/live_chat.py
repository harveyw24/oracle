"""Live chat over a binder: the audit harness with follow-up turns, every turn saved like an evaluation run.

A conversation is one run folder `live-<time>-<binder>` under the runs root. Turn 1 is the audit, saved as
`<binder>.session.json`; turn n is saved as `<binder>.t<n>.session.json`. Follow-ups continue the audit session:
the Claude CLI resumes its saved session, and PydanticAI models (Ollama and Codex) take the prior messages.
Only the binder's PDFs, the dates and the profile reach the model. The answer key is never read.
"""

import statistics
import tempfile
import threading
import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from oracle.agents import AGENTS
from oracle.calibrate import EXTRACTION_CACHE, TASK, write_json
from oracle.context import AuditContext
from oracle.graph.profiles import ProfileId
from oracle.harness import Binder, run_session
from oracle.isolation import copy_pdfs
from oracle.session_log import SIDECAR_SUFFIX
from oracle.synth.dataset import binder_dirs, load_truth
from oracle.web.runs import arm_identity, child, paths_with_suffix, read_object

VERSION = "v3"
DEFAULT_MODEL = "ollama:qwen3:8b"
MODELS = [
    {"id": DEFAULT_MODEL, "label": "Ollama qwen3:8b, local", "hosted": False},
    {
        "id": "ollama:qwen3.5:9b",
        "label": "Ollama qwen3.5:9b, local",
        "hosted": False,
        "note": "qwen3.5:9b reasons without a limit in the tool loop and can fail before answering. Prefer qwen3:8b.",
    },
    {"id": "claude:claude-haiku-5-5", "label": "Claude Haiku 5.5, hosted and billed", "hosted": True},
    {"id": "codex:gpt-5.6-terra@medium", "label": "Codex Terra, hosted on plan credits", "hosted": True},
]
FOLLOW_UP_PROMPT = (
    "Follow-up question from the coordinator about the same binder and audit. Answer in the reply field. "
    "Use the tools if you need to check the binder, and name the check ids and files behind what you say. "
    "Do not produce a new issue list unless asked.\n\n"
)


class ChatError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def model_option(model: str) -> dict:
    option = next((row for row in MODELS if row["id"] == model), None)
    if option is None:
        raise ChatError(400, f"Unknown chat model {model}")
    return option


def case_id(binder: str, turn: int) -> str:
    return binder if turn == 1 else f"{binder}.t{turn}"


def arm_name(model: str) -> str:
    return f"agent-{VERSION}:{model}"


def saved_costs(root: Path, model: str) -> tuple[list[float], list[float]]:
    """Costs of saved sessions on this model: audits (agent runs and first live turns), then live follow-ups."""
    audits, follow_ups = [], []
    for run in root.iterdir() if root.is_dir() else []:
        if not run.is_dir() or run.is_symlink():
            continue
        manifest = read_object(run, "manifest.json")
        for arm in run.iterdir():
            if not arm.is_dir() or arm.is_symlink() or arm.name == "answer-keys":
                continue
            identity = arm_identity(arm.name, manifest)
            if identity["kind"] != "agent" or identity["backend"] != model:
                continue
            for case in paths_with_suffix(arm, ".session.json"):
                session = read_object(arm, f"{case}.session.json")
                cost = session.get("cost_usd")
                if isinstance(cost, int | float) and not session.get("error"):
                    (follow_ups if (session.get("turn") or 1) > 1 else audits).append(cost)
    return audits, follow_ups


class LiveChat:
    def __init__(
        self,
        data_root: Path,
        runs_root: Path,
        *,
        cache: Path = EXTRACTION_CACHE,
        cap_usd: float = 0.25,
        runner: Callable[..., dict] = run_session,
    ) -> None:
        self.data_root, self.runs_root, self.cache, self.cap_usd, self.runner = (
            data_root,
            runs_root,
            cache,
            cap_usd,
            runner,
        )
        self.jobs: dict[str, dict] = {}
        self.busy: set[str] = set()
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
        return {
            "models": MODELS,
            "default_model": DEFAULT_MODEL,
            "agent_version": VERSION,
            "binders": binders,
            "cap_usd": self.cap_usd,
        }

    def estimate(self, model: str, kind: str) -> dict:
        option = model_option(model)
        if not option["hosted"]:
            return {"usd": 0.0, "basis": "Runs locally on Ollama. No charge.", "samples": 0}
        if model.startswith("codex:"):
            return {"usd": None, "basis": "Codex turns are not metered here. They use plan credits.", "samples": 0}
        audits, follow_ups = saved_costs(self.runs_root, model)
        if kind == "follow_up" and follow_ups:
            return self.median(follow_ups, "saved live follow-up turns")
        if not audits:
            return {"usd": None, "basis": f"No saved sessions on {model} to estimate from.", "samples": 0}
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
        folder = self.folder(conversation)
        state = read_object(folder, "conversation.json")
        if not state:
            raise ChatError(404, f"No conversation {conversation}")
        manifest = read_object(folder, "manifest.json")
        arm = next(iter(manifest.get("models", [])), arm_name(state["model"]))
        return {"id": conversation, **state, "arm": arm, "agent_version": arm_identity(arm, manifest)["version"]}

    def start(self, conversation: str | None, binder: str, model: str, message: str | None, allow_hosted: bool) -> dict:
        option = model_option(model)
        if option["hosted"] and not allow_hosted:
            raise ChatError(403, f"{option['label']} spends money or credits. Tick the hosted spend box to use it.")
        if conversation is None:
            state = self.create(binder, model)
        else:
            state = self.conversation(conversation)
            if (state["binder"], state["model"]) != (binder, model):
                raise ChatError(400, "A conversation keeps its binder and model")
        turn = len(state["turns"]) + 1
        if turn > 1 and not (message or "").strip():
            raise ChatError(400, "Write a follow-up question")
        with self.lock:
            if state["id"] in self.busy:
                raise ChatError(409, "This conversation is still answering the last turn")
            self.busy.add(state["id"])
        estimate = self.estimate(model, "audit" if turn == 1 else "follow_up")
        job = str(uuid.uuid4())
        self.jobs[job] = {"status": "running", "conversation": state["id"], "turn": turn, "estimate": estimate}
        threading.Thread(
            target=self.work, args=(job, state, turn, (message or "").strip(), estimate), daemon=True
        ).start()
        return {"job": job, **self.jobs[job]}

    def job(self, job: str) -> dict:
        if job not in self.jobs:
            raise ChatError(404, f"No job {job}")
        return self.jobs[job]

    def create(self, binder: str, model: str) -> dict:
        folder = next((d for d in binder_dirs(self.data_root, "dev") if d.name == binder), None)
        if folder is None:
            raise ChatError(404, f"No binder {binder}")
        name = f"live-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{binder}"
        run = self.runs_root / name
        (run / arm_name(model)).mkdir(parents=True)
        version = AGENTS[VERSION].manifest()
        write_json(
            run / "manifest.json",
            {
                "protocol": "live-chat",
                "split": "live",
                "models": [arm_name(model)],
                "agents": {arm_name(model): {**version, "backend": model}},
                "binders": {binder: {}},
            },
        )
        state = {"binder": binder, "model": model, "turns": [], "corrections": []}
        write_json(run / "conversation.json", state)
        return {"id": name, **state}

    def work(self, job: str, state: dict, turn: int, message: str, estimate: dict) -> None:
        try:
            self.jobs[job] |= {"status": "done", "turn_record": self.run_turn(state, turn, message, estimate)}
        except Exception as failure:
            self.jobs[job] |= {"status": "error", "error": f"{type(failure).__name__}: {failure}"}
        finally:
            with self.lock:
                self.busy.discard(state["id"])

    def run_turn(self, state: dict, turn: int, message: str, estimate: dict) -> dict:
        run = self.folder(state["id"])
        arm = run / arm_name(state["model"])
        folder = next(d for d in binder_dirs(self.data_root, "dev") if d.name == state["binder"])
        truth = load_truth(folder)
        hosted = model_option(state["model"])["hosted"]
        resume = None
        if turn > 1:
            previous = read_object(arm, f"{case_id(state['binder'], turn - 1)}.session.json")
            resume = {"claude_session_id": previous.get("claude_session_id"), "messages": previous.get("messages")}
        workspace = Path(tempfile.gettempdir()) / "oracle-live" / state["id"] / "binder"
        if not workspace.exists():
            workspace.parent.mkdir(parents=True, exist_ok=True)
            copy_pdfs(folder / "binder", workspace)
        binder = Binder(
            root=workspace,
            context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
            profile=ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND,
            extraction_model=state["model"],
            cache=self.cache,
            corrections=list(state["corrections"]),
        )
        session = self.runner(
            binder,
            state["model"],
            f"{TASK}\n\nThe coordinator also asks: {message}" if turn == 1 and message else TASK,
            version=AGENTS[VERSION],
            max_usd=self.cap_usd,
            follow_up=FOLLOW_UP_PROMPT + message if turn > 1 else None,
            resume=resume,
            persist=True,
            retries=3,
        )
        metered = state["model"].startswith("claude:") or not hosted
        actual = session["cost_usd"] if metered else None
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
            "message": message or None,
            "reply": session.get("reply"),
            "issues": len(session["findings"]),
            "error": session.get("error"),
            "estimated_usd": estimate["usd"],
            "estimate_basis": estimate["basis"],
            "actual_usd": actual,
            "wall_seconds": session["wall_seconds"],
            "model_calls": len(session.get("model_calls") or []),
            "input_tokens": sum(c.get("input_tokens") or 0 for c in session.get("model_calls") or []),
            "output_tokens": sum(c.get("output_tokens") or 0 for c in session.get("model_calls") or []),
        }
        if not session.get("error") or session["findings"] or session.get("reply"):
            write_json(
                run / "conversation.json",
                {
                    "binder": state["binder"],
                    "model": state["model"],
                    "turns": [*state["turns"], record],
                    "corrections": session["corrections"],
                },
            )
        return {**record, "run": state["id"], "arm": arm_name(state["model"])}

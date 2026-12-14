import json
from contextvars import ContextVar
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from oracle.synth.dataset import SPLITS, load_truth
from oracle.web import agent_view, catalog, concepts_view, evals, runs
from oracle.web.catalog import BinderDetail, BinderSummary, GroundTruth
from oracle.web.live_chat import ChatError, LiveChat, seed_examples

STATIC = Path(__file__).parent / "static"


def datasets(data_root: Path) -> dict[str, Path]:
    """Each frozen dataset version under the data root, oldest first; the root itself holds the first."""
    found = {}
    for folder in [data_root, *sorted(p for p in data_root.iterdir() if p.is_dir())]:
        freeze = folder / "freeze.json"
        if freeze.exists():
            found[json.loads(freeze.read_text())["dataset"]] = folder
    return dict(sorted(found.items(), key=lambda item: [int(n) for n in item[0].removeprefix("v").split(".")])) or {
        "current": data_root
    }


DATASET_NOTES = {
    "v1": "Start-up binders with gaps you can see in one document: a missing CV, an expired license, an unsigned form. "
    "Too easy: Oracle agents scored 95 to 99% recall on the holdout and native Haiku 87%.",
    "v2": "Bigger staffs, a real IRB history, superseded versions filed beside current ones and 10 to 15 page "
    "protocols, so most issues need two documents compared. Agent v4 then found every planted issue on the binders "
    "it ran, because each issue type had a matching auditor check.",
    "v3": "Adds held-out issue types. The generator plants and verifies them, but the auditor has no check for them, "
    "so it has to reason from the documents and the regulations.",
    "v4": "Sponsor rules are no longer spelled out, requirements follow from what the trial is (its product, ages and "
    "languages), one change makes other records wrong (a new PI, a consent revision), and look-alikes punish date "
    "arithmetic. Native Haiku scores 54% on the holdout.",
}


class ChatTurn(BaseModel):
    binder: str
    model: str
    conversation: str | None = None
    message: str | None = None
    allow_hosted: bool = False
    version: str | None = None


def create_app(
    data_root: Path, runs_root: Path | None = None, chat: LiveChat | None = None, dataset: str | None = None
) -> FastAPI:
    app = FastAPI(title="oracle")
    run_dir = runs_root if runs_root is not None else data_root.parent / "runs"
    versions = datasets(data_root)
    latest = list(versions)[-1]
    default = dataset if dataset in versions else latest
    selected: ContextVar[str] = ContextVar("dataset", default=default)
    chats = {
        name: chat if name == default and chat is not None else LiveChat(folder, run_dir)
        for name, folder in versions.items()
    }

    @app.middleware("http")
    async def pick_dataset(request: Request, call_next):
        name = request.query_params.get("dataset") or request.cookies.get("dataset")
        token = selected.set(name if name in versions else default)
        try:
            return await call_next(request)
        finally:
            selected.reset(token)

    def root() -> Path:
        return versions[selected.get()]

    def live() -> LiveChat:
        return chats[selected.get()]

    @app.get("/api/datasets")
    def dataset_versions(summary: bool = True) -> dict:
        """Every dataset version: holdout size, best agent and Haiku baseline."""

        def summarize(name: str, folder: Path) -> dict:
            bench = evals.benchmark(run_dir, folder, "holdout")
            agents = [arm for arm in bench["arms"] if arm.get("kind") == "agent" and arm["metrics"].get("score")]
            best = max(agents, key=lambda arm: arm["metrics"]["score"], default=None)
            baseline = bench.get("baseline")
            return {
                "name": name,
                "summary": DATASET_NOTES.get(name),
                "frozen": (bench.get("dataset") or {}).get("frozen"),
                "binders": bench["binders"],
                "expected": bench["expected"],
                "best_agent": {"label": best["label"], "score": best["metrics"]["score"]} if best else None,
                "baseline": baseline["metrics"].get("score") if baseline else None,
            }

        return {
            "current": selected.get(),
            "latest": latest,
            "versions": [
                summarize(name, folder) if summary else {"name": name, "summary": DATASET_NOTES.get(name)}
                for name, folder in versions.items()
            ],
        }

    def chatting(action):
        try:
            return action()
        except ChatError as error:
            raise HTTPException(error.status, str(error)) from error

    def binder_dir(binder_id: str) -> Path:
        found = catalog.find_binder(root(), binder_id)
        if found is None:
            raise HTTPException(404, f"No binder {binder_id}")
        return found

    @app.get("/api/binders")
    def binders() -> list[BinderSummary]:
        return catalog.list_binders(root())

    @app.get("/api/binders/{binder_id}")
    def binder(binder_id: str) -> BinderDetail:
        return catalog.detail(binder_dir(binder_id))

    @app.get("/api/binders/{binder_id}/truth")
    def truth(binder_id: str) -> GroundTruth:
        return catalog.ground_truth(load_truth(binder_dir(binder_id)))

    @app.get("/api/binders/{binder_id}/files/{path:path}")
    def document(binder_id: str, path: str) -> FileResponse:
        pdf = catalog.resolve_document(binder_dir(binder_id), path)
        if pdf is None:
            raise HTTPException(404, "No such document in this binder")
        return FileResponse(pdf, media_type="application/pdf")

    @app.get("/api/runs")
    def evaluation_runs() -> list[dict]:
        return runs.list_runs(run_dir, root())

    @app.get("/api/runs/{run_id}/split")
    def evaluation_run_split(run_id: str) -> dict:
        path = runs.child(run_dir, run_id)
        manifest = runs.read_object(path, "manifest.json") if path is not None else {}
        return {"split": manifest.get("split")}

    @app.get("/api/evals")
    def evaluation_benchmark(split: str = "holdout") -> dict:
        if split not in SPLITS:
            raise HTTPException(404)
        return evals.benchmark(run_dir, root(), split)

    @app.get("/api/runs/{run_id}/models/{model}/binders/{binder_id}")
    def evaluation_case(run_id: str, model: str, binder_id: str) -> dict:
        result = runs.case_detail(run_dir, root(), run_id, model, binder_id)
        if result is None:
            raise HTTPException(404, "No such evaluation case")
        return result

    @app.get("/api/runs/{run_id}/models/{model}/binders/{binder_id}/graph")
    def evaluation_graph(run_id: str, model: str, binder_id: str) -> dict:
        result = runs.graph_view(run_dir, root(), run_id, model, binder_id)
        if result is None:
            raise HTTPException(404, "No graph trace for this case")
        return result

    @app.get("/api/runs/{run_id}/models/{model}/binders/{binder_id}/concepts")
    def evaluation_concepts(run_id: str, model: str, binder_id: str) -> dict:
        result = concepts_view.run_concepts(run_dir, root(), run_id, model, binder_id)
        if result is None:
            raise HTTPException(404, "No graph trace for this case")
        return result

    @app.get("/api/data/{split}/{binder_id}/concepts")
    def dataset_concepts(split: str, binder_id: str) -> dict:
        result = concepts_view.dataset_concepts(root(), split, binder_id)
        if result is None:
            raise HTTPException(404, f"No binder {split}/{binder_id}")
        return result

    @app.get("/api/agents/{name}")
    def agent_version(name: str) -> dict:
        result = agent_view.version_detail(name)
        if result is None:
            raise HTTPException(404, "no such agent version")
        return result

    @app.get("/api/agent/runs")
    def agent_runs() -> list[dict]:
        return agent_view.list_agent_runs(run_dir, root())

    @app.get("/api/agent/runs/{run_id}/models/{model}/binders/{binder_id}/trace")
    def agent_trace(run_id: str, model: str, binder_id: str) -> dict:
        result = agent_view.trace(run_dir, run_id, model, binder_id)
        if result is None:
            raise HTTPException(404, "No saved agent session for this case")
        return result

    @app.get("/api/agent/chat/options")
    def chat_options() -> dict:
        return {**live().options(), "dataset": selected.get()}

    @app.get("/api/agent/chat/estimate")
    def chat_estimate(model: str, kind: str = "audit", version: str | None = None) -> dict:
        return chatting(lambda: live().estimate(model, kind, version))

    @app.post("/api/agent/chat/turns", status_code=202)
    def chat_turn(turn: ChatTurn) -> dict:
        chat = live()
        return chatting(
            lambda: chat.start(
                turn.conversation, turn.binder, turn.model, turn.message, turn.allow_hosted, turn.version
            )
        )

    @app.get("/api/agent/chat/jobs/{job_id}")
    def chat_job(job_id: str) -> dict:
        return chatting(lambda: live().job(job_id))

    @app.get("/api/agent/chat/conversations")
    def chat_conversations() -> list[dict]:
        return live().conversations()

    @app.delete("/api/agent/chat/conversations/{conversation_id}")
    def chat_delete(conversation_id: str) -> dict:
        chatting(lambda: live().delete(conversation_id))
        return {"deleted": conversation_id}

    @app.post("/api/agent/chat/binders/{binder_id}/prepare", status_code=202)
    def chat_prepare(binder_id: str) -> dict:
        return chatting(lambda: live().prepare(binder_id))

    @app.get("/api/agent/chat/conversations/{conversation_id}")
    def chat_conversation(conversation_id: str) -> dict:
        return chatting(lambda: live().conversation(conversation_id))

    @app.get("/api/ontology")
    def ontology() -> dict:
        return catalog.ontology_view(root())

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.middleware("http")
    async def revalidate_assets(request: Request, call_next):
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    return app


def serve(data_root: Path, host: str = "127.0.0.1", port: int = 8000, runs_root: Path | None = None) -> None:
    runs_root = runs_root if runs_root is not None else data_root.parent / "runs"
    runs_root.mkdir(parents=True, exist_ok=True)
    seed_examples(runs_root)
    uvicorn.run(create_app(data_root, runs_root), host=host, port=port)

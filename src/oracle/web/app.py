from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from oracle.synth.dataset import SPLITS, load_truth
from oracle.web import agent_view, catalog, concepts_view, evals, runs
from oracle.web.catalog import BinderDetail, BinderSummary, GroundTruth
from oracle.web.live_chat import ChatError, LiveChat

STATIC = Path(__file__).parent / "static"


class ChatTurn(BaseModel):
    binder: str
    model: str
    conversation: str | None = None
    message: str | None = None
    allow_hosted: bool = False


def create_app(data_root: Path, runs_root: Path | None = None, chat: LiveChat | None = None) -> FastAPI:
    app = FastAPI(title="oracle")
    run_dir = runs_root if runs_root is not None else data_root.parent / "runs"
    live = chat or LiveChat(data_root, run_dir)

    def chatting(action):
        try:
            return action()
        except ChatError as error:
            raise HTTPException(error.status, str(error)) from error

    def binder_dir(binder_id: str) -> Path:
        found = catalog.find_binder(data_root, binder_id)
        if found is None:
            raise HTTPException(404, f"No binder {binder_id}")
        return found

    @app.get("/api/binders")
    def binders() -> list[BinderSummary]:
        return catalog.list_binders(data_root)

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
        return runs.list_runs(run_dir, data_root)

    @app.get("/api/evals")
    def evaluation_benchmark(split: str = "holdout") -> dict:
        if split not in SPLITS:
            raise HTTPException(404)
        return evals.benchmark(run_dir, data_root, split)

    @app.get("/api/trends")
    def evaluation_trends() -> dict:
        return runs.trends(run_dir)

    @app.get("/api/runs/{run_id}/models/{model}/binders/{binder_id}")
    def evaluation_case(run_id: str, model: str, binder_id: str) -> dict:
        result = runs.case_detail(run_dir, data_root, run_id, model, binder_id)
        if result is None:
            raise HTTPException(404, "No such evaluation case")
        return result

    @app.get("/api/runs/{run_id}/models/{model}/binders/{binder_id}/graph")
    def evaluation_graph(run_id: str, model: str, binder_id: str) -> dict:
        result = runs.graph_view(run_dir, data_root, run_id, model, binder_id)
        if result is None:
            raise HTTPException(404, "No graph trace for this case")
        return result

    @app.get("/api/runs/{run_id}/models/{model}/binders/{binder_id}/concepts")
    def evaluation_concepts(run_id: str, model: str, binder_id: str) -> dict:
        result = concepts_view.run_concepts(run_dir, data_root, run_id, model, binder_id)
        if result is None:
            raise HTTPException(404, "No graph trace for this case")
        return result

    @app.get("/api/data/{split}/{binder_id}/concepts")
    def dataset_concepts(split: str, binder_id: str) -> dict:
        result = concepts_view.dataset_concepts(data_root, split, binder_id)
        if result is None:
            raise HTTPException(404, f"No binder {split}/{binder_id}")
        return result

    @app.get("/api/agent/runs")
    def agent_runs() -> list[dict]:
        return agent_view.list_agent_runs(run_dir)

    @app.get("/api/agent/architecture")
    def agent_architecture(version: str | None = None) -> dict:
        result = agent_view.architecture(version)
        if result is None:
            raise HTTPException(404, f"No agent version {version}")
        return result

    @app.get("/api/agent/versions")
    def agent_versions() -> dict:
        return agent_view.version_metrics(run_dir)

    @app.get("/api/agent/runs/{run_id}/models/{model}/binders/{binder_id}/trace")
    def agent_trace(run_id: str, model: str, binder_id: str) -> dict:
        result = agent_view.trace(run_dir, run_id, model, binder_id)
        if result is None:
            raise HTTPException(404, "No saved agent session for this case")
        return result

    @app.get("/api/agent/chat/options")
    def chat_options() -> dict:
        return live.options()

    @app.get("/api/agent/chat/estimate")
    def chat_estimate(model: str, kind: str = "audit") -> dict:
        return chatting(lambda: live.estimate(model, kind))

    @app.post("/api/agent/chat/turns", status_code=202)
    def chat_turn(turn: ChatTurn) -> dict:
        return chatting(lambda: live.start(turn.conversation, turn.binder, turn.model, turn.message, turn.allow_hosted))

    @app.get("/api/agent/chat/jobs/{job_id}")
    def chat_job(job_id: str) -> dict:
        return chatting(lambda: live.job(job_id))

    @app.get("/api/agent/chat/conversations/{conversation_id}")
    def chat_conversation(conversation_id: str) -> dict:
        return chatting(lambda: live.conversation(conversation_id))

    @app.get("/api/ontology")
    def ontology() -> dict:
        return catalog.ontology_view(data_root)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def serve(data_root: Path, host: str = "127.0.0.1", port: int = 8000, runs_root: Path | None = None) -> None:
    uvicorn.run(create_app(data_root, runs_root), host=host, port=port)

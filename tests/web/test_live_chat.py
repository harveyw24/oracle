import json
import time
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient

from oracle.calibrate import TASK
from oracle.web.app import create_app
from oracle.web.live_chat import CHAT_MESSAGE, CHAT_PREAMBLE, LiveChat, seed_examples

DATA = Path(__file__).parents[2] / "data"
HAIKU = "claude:claude-haiku-5-5"
DEFAULT_MODEL = "anthropic:claude-haiku-5-5"
FINDING = {
    "title": "Expired license",
    "severity": "blocker",
    "documents": ["license.pdf"],
    "evidence": [{"path": "license.pdf", "page": 1, "quote": "Expires February 14, 2026"}],
}


@pytest.fixture(autouse=True)
def every_model_available(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr("oracle.web.live_chat.shutil.which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr("oracle.web.live_chat.ollama_models", lambda: ["qwen3:8b", "qwen3.5:9b"])


class FakeRunner:
    def __init__(self):
        self.calls = []

    def __call__(self, binder, model, task, **kwargs):
        self.calls.append({"binder": binder, "model": model, "task": task, **kwargs})
        follow = kwargs.get("follow_up")
        return {
            "prompt": follow or f"audit {binder.context.as_of}\n\n{task}",
            "findings": [] if follow else [FINDING],
            "reply": "Because the license ends first." if kwargs.get("chat") else None,
            "corrections": [{"path": "a.pdf", "field": "f", "new": 1}],
            "claude_session_id": "sess-1",
            "messages": [{"kind": "request"}],
            "cost_usd": 0.03 if model.startswith(("claude:", "anthropic:")) else 0.0,
            "wall_seconds": 2.0,
            "model_calls": [{"input_tokens": 100, "output_tokens": 10, "tools": []}],
            "tool_calls": [],
            "system_prompt": "You audit.",
            "tool_definitions": [],
            "tool_results_full": {"0": "z" * 3000},
        }


def client(tmp_path, runner=None):
    chat = LiveChat(DATA, tmp_path, cap_usd=0.1, runner=runner or FakeRunner())
    return TestClient(create_app(DATA, tmp_path, chat, dataset="v1")), chat


def finish(http, started):
    for _ in range(100):
        job = http.get(f"/api/agent/chat/jobs/{started['job']}").json()
        if job["status"] != "running":
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def ask(http, **body):
    response = http.post(
        "/api/agent/chat/turns", json={"binder": "d11", "model": DEFAULT_MODEL, "allow_hosted": True, **body}
    )
    return response


def test_options_default_to_the_first_available_model_and_flag_the_rest(tmp_path, monkeypatch):
    http, _ = client(tmp_path)
    options = http.get("/api/agent/chat/options").json()
    assert options["default_model"] == DEFAULT_MODEL
    assert options["agent_version"] == "v7"
    versions = [(v["id"], v["production"]) for v in options["versions"]]
    assert versions[0] == ("v7", True) and ("v6", False) in versions and versions[-1] == ("v1", False)
    assert [(m["id"], m["hosted"], m["available"]) for m in options["models"]] == [
        (DEFAULT_MODEL, True, True),
        (HAIKU, True, True),
        ("codex:gpt-5.6-terra@medium", True, True),
        ("ollama:qwen3:8b", False, True),
        ("ollama:qwen3.5:9b", False, True),
    ]
    assert any(b["id"] == "d11" and "findings_by_tier" not in b for b in options["binders"])

    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.setattr("oracle.web.live_chat.shutil.which", lambda name: "/usr/bin/codex" if name == "codex" else None)
    options = http.get("/api/agent/chat/options").json()
    assert options["default_model"] == "codex:gpt-5.6-terra@medium"
    assert [m["available"] for m in options["models"]] == [False, False, True, True, True]
    assert options["models"][0]["enable"] == "Set ANTHROPIC_API_KEY and restart."


def test_ollama_models_are_available_only_when_the_server_has_pulled_them(tmp_path, monkeypatch):
    monkeypatch.setattr("oracle.web.live_chat.ollama_models", lambda: ["qwen3:8b:latest"])
    http, _ = client(tmp_path)
    models = {m["id"]: m for m in http.get("/api/agent/chat/options").json()["models"]}
    assert models["ollama:qwen3:8b"]["available"] and not models["ollama:qwen3.5:9b"]["available"]
    assert "ollama pull qwen3.5:9b" in models["ollama:qwen3.5:9b"]["enable"]
    monkeypatch.setattr("oracle.web.live_chat.ollama_models", lambda: None)
    assert not any(m["available"] for m in http.get("/api/agent/chat/options").json()["models"] if m["hosted"] is False)
    refused = ask(http, model="ollama:qwen3:8b")
    assert refused.status_code == 400 and "ollama pull qwen3:8b" in refused.json()["detail"]


def test_with_no_usable_model_options_still_load_and_a_turn_is_refused(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.setattr("oracle.web.live_chat.shutil.which", lambda name: None)
    monkeypatch.setattr("oracle.web.live_chat.ollama_models", lambda: None)
    runner = FakeRunner()
    http, _ = client(tmp_path, runner)
    options = http.get("/api/agent/chat/options").json()
    assert not any(m["available"] for m in options["models"]) and options["default_model"] == DEFAULT_MODEL
    refused = ask(http, allow_hosted=True)
    assert refused.status_code == 400 and "ANTHROPIC_API_KEY" in refused.json()["detail"]
    assert runner.calls == []


def test_hosted_models_need_an_explicit_opt_in_and_never_run_without_it(tmp_path):
    runner = FakeRunner()
    http, _ = client(tmp_path, runner)
    for model in (DEFAULT_MODEL, HAIKU, "codex:gpt-5.6-terra@medium"):
        assert ask(http, model=model, allow_hosted=False).status_code == 403
    assert ask(http, model="gpt-9").status_code == 400
    assert ask(http, binder="nope", allow_hosted=True).status_code == 404
    assert runner.calls == [] and list(tmp_path.iterdir()) == []


def test_a_follow_up_continues_the_audit_session_and_every_turn_is_saved_as_a_run(tmp_path):
    runner = FakeRunner()
    http, _ = client(tmp_path, runner)
    first = ask(http, model=HAIKU, allow_hosted=True, version="v3")
    assert first.status_code == 202
    done = finish(http, first.json())
    record = done["turn_record"]
    assert (record["turn"], record["case"], record["actual_usd"]) == (1, "d11", 0.03)
    assert record["findings"] == [FINDING]
    conversation = record["run"]
    second = finish(http, ask(http, model=HAIKU, allow_hosted=True, conversation=conversation, message="Why?").json())
    assert second["turn_record"]["case"] == "d11.t2"
    assert second["turn_record"]["reply"] == "Because the license ends first."

    audit, follow = runner.calls
    assert audit["follow_up"] is None and audit["resume"] is None and audit["max_usd"] == 0.1
    assert follow["resume"]["claude_session_id"] == "sess-1"
    assert audit["chat"] is None and audit["task"] == TASK
    assert follow["follow_up"] == CHAT_MESSAGE.format(message="Why?") and follow["chat"] == CHAT_PREAMBLE
    assert follow["binder"].corrections == [{"path": "a.pdf", "field": "f", "new": 1}]

    arm = tmp_path / conversation / "agent-v3:claude:claude-haiku-5-5"
    names = sorted(p.name for p in arm.iterdir())
    assert names == [
        "d11.session.json",
        "d11.t2.session.json",
        "d11.t2.tool-results.json",
        "d11.tool-results.json",
    ]
    saved = json.loads((arm / "d11.t2.session.json").read_text())
    assert (saved["turn"], saved["binder"], "tool_results_full" in saved) == (2, "d11", False)

    state = http.get(f"/api/agent/chat/conversations/{conversation}").json()
    assert [t["turn"] for t in state["turns"]] == [1, 2] and state["arm"] == "agent-v3:claude:claude-haiku-5-5"
    assert state["agent_version"] == "v3"
    assert state["active_job"] is None
    assert [turn["findings"] for turn in state["turns"]] == [[FINDING], []]
    runs = http.get("/api/agent/runs").json()
    live = next(run for run in runs if run["id"] == conversation)
    assert [c["binder"] for c in live["arms"][0]["cases"]] == ["d11", "d11.t2"]
    trace = http.get(f"/api/agent/runs/{conversation}/models/{live['arms'][0]['name']}/binders/d11.t2/trace").json()
    assert trace["binder"] == "d11" and trace["reply"] == "Because the license ends first."
    assert trace["gradable"] is False


def test_live_activity_can_be_recovered_and_only_one_turn_can_run_at_a_time(tmp_path):
    runner = FakeRunner()
    working, release = Event(), Event()

    def blocked_runner(binder, model, task, **kwargs):
        activity = kwargs["activity"]
        activity("model", "Waiting for the model")
        activity("tool", "Running binder checks")
        working.set()
        if not release.wait(5):
            raise TimeoutError("test did not release runner")
        for _ in range(42):
            activity("tool", "Reading a binder document")
        return runner(binder, model, task, **kwargs)

    http, _ = client(tmp_path, blocked_runner)
    started = ask(http, message="  Audit this binder  ").json()
    conversation = started["conversation"]
    try:
        assert working.wait(5)
        state = http.get(f"/api/agent/chat/conversations/{conversation}").json()
        job = http.get(f"/api/agent/chat/jobs/{started['job']}").json()
        assert {**state["active_job"], "elapsed_seconds": None} == {**job, "elapsed_seconds": None}
        assert job["elapsed_seconds"] >= job["activity"][-1]["elapsed_seconds"]
        assert state["turns"] == []
        assert (job["job"], job["status"], job["turn"], job["message"]) == (
            started["job"],
            "running",
            1,
            "Audit this binder",
        )
        assert [(row["id"], row["kind"], row["label"]) for row in job["activity"]] == [
            (1, "status", "Preparing the binder"),
            (2, "model", "Waiting for the model"),
            (3, "tool", "Running binder checks"),
        ]
        seconds = [row["elapsed_seconds"] for row in job["activity"]]
        assert seconds == sorted(seconds) and seconds[0] >= 0
        assert ask(http, conversation=conversation, message="Another turn").status_code == 409
    finally:
        release.set()
    done = finish(http, started)
    assert done["status"] == "done" and len(done["activity"]) == 40
    assert done["activity"][0]["id"] > 3
    state = http.get(f"/api/agent/chat/conversations/{conversation}").json()
    assert state["active_job"] is None
    assert state["turns"][0]["findings"] == [FINDING]
    assert state["turns"][0]["activity"] == done["activity"]
    assert state["turns"][0]["reply"] == "Because the license ends first."
    call = runner.calls[0]
    assert call["chat"] == CHAT_PREAMBLE and call["follow_up"] is None
    assert call["task"] == CHAT_MESSAGE.format(message="Audit this binder")


def test_chat_turns_carry_the_message_and_preamble_and_leave_the_audit_to_the_agent(tmp_path):
    runner = FakeRunner()

    def chatting(binder, model, task, **kwargs):
        session = runner(binder, model, task, **kwargs)
        audited = "must we fix" in (kwargs.get("follow_up") or task)
        return {**session, "findings": [FINDING] if audited else [], "reply": "Hello." if not audited else "Fix it."}

    http, _ = client(tmp_path, chatting)
    hello = finish(http, ask(http, message="Hi").json())["turn_record"]
    assert hello["reply"] == "Hello." and hello["findings"] == [] and hello["issues"] == 0
    asked = finish(http, ask(http, conversation=hello["run"], message="What must we fix?").json())["turn_record"]
    assert asked["findings"] == [FINDING] and asked["issues"] == 1
    greeting, audit = runner.calls
    assert greeting["task"] == CHAT_MESSAGE.format(message="Hi") and TASK not in greeting["task"]
    assert greeting["follow_up"] is None and audit["follow_up"] == CHAT_MESSAGE.format(message="What must we fix?")
    assert greeting["chat"] == audit["chat"] == CHAT_PREAMBLE
    assert TASK in CHAT_PREAMBLE and "run_checks" in CHAT_PREAMBLE


def test_a_turn_that_outlasts_its_time_limit_fails_plainly_and_frees_the_conversation(tmp_path):
    runner, release, returned = FakeRunner(), Event(), Event()

    def stuck_runner(binder, model, task, **kwargs):
        kwargs["activity"]("model", "Waiting for the model")
        release.wait(5)
        try:
            return runner(binder, model, task, **kwargs)
        finally:
            returned.set()

    chat = LiveChat(DATA, tmp_path, runner=stuck_runner, timeout=0.3)
    http = TestClient(create_app(DATA, tmp_path, chat, dataset="v1"))
    started = ask(http, message="Hi").json()
    try:
        failed = finish(http, started)
        assert failed["status"] == "error"
        assert "No answer after 0.3 seconds, the agent's time limit" in failed["error"]
        conversation = http.get(f"/api/agent/chat/conversations/{started['conversation']}").json()
        assert conversation["active_job"] is None
    finally:
        release.set()
    assert returned.wait(5)
    time.sleep(0.1)
    assert http.get(f"/api/agent/chat/jobs/{started['job']}").json()["status"] == "error"
    assert http.get(f"/api/agent/chat/conversations/{started['conversation']}").json()["turns"] == []


def test_a_conversation_keeps_its_binder_and_model_and_follow_ups_need_text(tmp_path):
    http, _ = client(tmp_path)
    conversation = finish(http, ask(http).json())["turn_record"]["run"]
    assert ask(http, conversation=conversation, message="  ").status_code == 400
    assert ask(http, conversation=conversation, binder="hard-02", message="x").status_code == 400
    assert http.get("/api/agent/chat/conversations/d11").status_code == 404
    assert http.get("/api/agent/chat/conversations/..%2Fx").status_code == 404


def test_the_model_sees_only_the_binder_pdfs_dates_and_task_never_the_answer_key(tmp_path):
    runner = FakeRunner()
    http, _ = client(tmp_path, runner)
    finish(http, ask(http).json())
    call = runner.calls[0]
    files = {p.name for p in call["binder"].root.rglob("*") if p.is_file()}
    assert files and {Path(f).suffix for f in files} == {".pdf"}
    assert not call["binder"].root.resolve().is_relative_to(DATA.resolve().parent)
    truth = (DATA / "keys" / "dev" / "d11" / "truth.json").read_text()
    assert "expected" in truth and "expected" not in call["task"]
    assert call["binder"].extraction_model == DEFAULT_MODEL


def test_estimates_are_unmetered_for_codex_and_from_saved_sessions_for_claude(tmp_path):
    http, chat = client(tmp_path)
    codex = http.get("/api/agent/chat/estimate", params={"model": "codex:gpt-5.6-terra@medium"}).json()
    assert codex["usd"] is None and "credits" in codex["basis"]
    assert http.get("/api/agent/chat/estimate", params={"model": HAIKU}).json()["usd"] is None
    run = tmp_path / "agent-v3-haiku" / "agent-v3:claude:claude-haiku-5-5"
    run.mkdir(parents=True)
    (tmp_path / "agent-v3-haiku" / "manifest.json").write_text("{}")
    for name, cost in (("a", 0.02), ("b", 0.06), ("c", 0.04)):
        (run / f"{name}.session.json").write_text(json.dumps({"cost_usd": cost, "system_prompt": "x"}))
    assert http.get("/api/agent/chat/estimate", params={"model": HAIKU}).json()["samples"] == 0
    audit = http.get("/api/agent/chat/estimate", params={"model": HAIKU, "version": "v3"}).json()
    follow = http.get("/api/agent/chat/estimate", params={"model": HAIKU, "kind": "follow_up", "version": "v3"}).json()
    assert (audit["usd"], audit["samples"]) == (0.04, 3)
    assert http.get("/api/agent/chat/estimate", params={"model": HAIKU, "version": "v9"}).status_code == 400
    assert follow["usd"] == 0.04 and "Rough" in follow["basis"]


def test_saved_conversations_are_listed_newest_first_with_their_first_question(tmp_path):
    http, _ = client(tmp_path)
    assert http.get("/api/agent/chat/conversations").json() == []
    first = finish(http, ask(http, model=HAIKU, allow_hosted=True, message="What blocks activation?").json())
    second = finish(http, ask(http).json())
    rows = http.get("/api/agent/chat/conversations").json()
    assert [(row["id"], row["title"], row["turns"], row["binder"], row["example"]) for row in rows] == [
        (second["conversation"], "Activation audit", 1, "d11", False),
        (first["conversation"], "What blocks activation?", 1, "d11", False),
    ]
    assert (rows[1]["model"], rows[1]["agent_version"]) == (HAIKU, "v7")


def test_example_conversations_are_copied_once_and_never_overwrite_a_saved_one(tmp_path):
    examples, runs = tmp_path / "examples", tmp_path / "runs"
    (examples / "live-1-d11").mkdir(parents=True)
    (examples / "live-1-d11" / "conversation.json").write_text('{"turns": []}')
    (examples / "notes.md").write_text("not a conversation")
    seed_examples(runs, examples)
    (runs / "live-1-d11" / "conversation.json").write_text('{"turns": [1]}')
    seed_examples(runs, examples)
    assert sorted(p.name for p in runs.iterdir()) == ["live-1-d11"]
    assert (runs / "live-1-d11" / "conversation.json").read_text() == '{"turns": [1]}'


def labels(http, started):
    return [row["label"] for row in finish(http, started)["activity"]]


def test_binder_preparation_is_reported_once_per_conversation(tmp_path, monkeypatch):
    monkeypatch.setattr("oracle.web.live_chat.LIVE_ROOT", tmp_path / "live")
    http, _ = client(tmp_path / "runs", FakeRunner())
    first = ask(http, message="Audit").json()
    assert "Preparing the binder" in labels(http, first)
    second = ask(http, conversation=first["conversation"], message="Why?").json()
    assert "Preparing the binder" not in labels(http, second)
    other = ask(http, message="Audit again").json()
    assert "Preparing the binder" in labels(http, other)


def test_hosted_consent_is_kept_for_the_conversation_but_a_new_chat_needs_it(tmp_path, monkeypatch):
    monkeypatch.setattr("oracle.web.live_chat.LIVE_ROOT", tmp_path / "live")
    http, _ = client(tmp_path / "runs", FakeRunner())
    assert ask(http, model=HAIKU, allow_hosted=False).status_code == 403
    first = ask(http, model=HAIKU, allow_hosted=True, message="Audit").json()
    finish(http, first)
    assert (
        ask(http, model=HAIKU, allow_hosted=False, conversation=first["conversation"], message="Why?").status_code
        == 202
    )
    assert ask(http, model=HAIKU, allow_hosted=False, message="Fresh").status_code == 403


def saved(tmp_path, monkeypatch):
    monkeypatch.setattr("oracle.web.live_chat.LIVE_ROOT", tmp_path / "live")
    http, chat = client(tmp_path / "runs", FakeRunner())
    conversation = ask(http, message="Audit").json()
    finish(http, conversation)
    return http, chat, conversation["conversation"]


def test_deleting_a_conversation_removes_its_folder_and_workspace(tmp_path, monkeypatch):
    http, _, conversation = saved(tmp_path, monkeypatch)
    keep = tmp_path / "runs" / "keep"
    keep.mkdir()
    assert (tmp_path / "live" / conversation).exists()
    assert http.delete(f"/api/agent/chat/conversations/{conversation}").json() == {"deleted": conversation}
    assert not (tmp_path / "runs" / conversation).exists() and not (tmp_path / "live" / conversation).exists()
    assert keep.exists()
    assert conversation not in [row["id"] for row in http.get("/api/agent/chat/conversations").json()]
    assert http.delete(f"/api/agent/chat/conversations/{conversation}").status_code == 404


@pytest.mark.parametrize("name", ["..", "%2e%2e", "..%2Fkeep", "keep", "live-x/../keep", "live-.."])
def test_deleting_cannot_leave_the_chat_history_root(tmp_path, monkeypatch, name):
    http, _, conversation = saved(tmp_path, monkeypatch)
    keep = tmp_path / "runs" / "keep"
    keep.mkdir()
    (keep / "file").write_text("x")
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / "runs" / "live-link").symlink_to(outside)
    assert http.delete(f"/api/agent/chat/conversations/{name}").status_code in {404, 405}
    assert http.delete("/api/agent/chat/conversations/live-link").status_code == 404
    assert (keep / "file").exists() and outside.exists() and (tmp_path / "runs" / conversation).exists()


def test_a_conversation_with_a_turn_in_progress_cannot_be_deleted(tmp_path, monkeypatch):
    monkeypatch.setattr("oracle.web.live_chat.LIVE_ROOT", tmp_path / "live")
    runner, release, working = FakeRunner(), Event(), Event()

    def blocked(binder, model, task, **kwargs):
        working.set()
        release.wait(5)
        return runner(binder, model, task, **kwargs)

    http, _ = client(tmp_path / "runs", blocked)
    started = ask(http, message="Audit").json()
    try:
        assert working.wait(5)
        refused = http.delete(f"/api/agent/chat/conversations/{started['conversation']}")
        assert refused.status_code == 409 and "still answering" in refused.json()["detail"]
        assert (tmp_path / "runs" / started["conversation"]).is_dir()
    finally:
        release.set()
    finish(http, started)
    assert http.delete(f"/api/agent/chat/conversations/{started['conversation']}").status_code == 200


def test_example_conversations_are_read_only(tmp_path, monkeypatch):
    monkeypatch.setattr("oracle.web.live_chat.LIVE_ROOT", tmp_path / "live")
    chat = LiveChat(DATA / "v4", tmp_path / "runs", runner=FakeRunner())
    http = TestClient(create_app(DATA, tmp_path / "runs", chat, dataset="v4"))
    seed_examples(tmp_path / "runs")
    example = next(row["id"] for row in http.get("/api/agent/chat/conversations").json() if row["example"])
    assert http.delete(f"/api/agent/chat/conversations/{example}").status_code == 403
    assert (tmp_path / "runs" / example).is_dir()


def test_selecting_a_binder_warms_a_searchable_copy_that_the_first_turn_reuses(tmp_path, monkeypatch):
    monkeypatch.setattr("oracle.web.live_chat.LIVE_ROOT", tmp_path / "live")
    monkeypatch.setattr("oracle.web.live_chat.PREPARED", tmp_path / "live" / "_prepared")
    monkeypatch.setattr("oracle.web.live_chat.ocr.scanned", lambda root: [root])
    layered = []
    monkeypatch.setattr(
        "oracle.web.live_chat.ocr.add_text_layers",
        lambda root, cache: layered.append(root) or (root / "OCR").write_text(""),
    )
    http, chat = client(tmp_path / "runs", FakeRunner())
    assert http.post("/api/agent/chat/binders/nope/prepare").status_code == 404
    assert http.post("/api/agent/chat/binders/d11/prepare").json()["status"] in {"preparing", "ready"}
    for _ in range(100):
        if not chat.warming:
            break
        time.sleep(0.05)
    assert len(layered) == 1 and (tmp_path / "live" / "_prepared" / "d11" / "binder" / "OCR").exists()
    assert http.post("/api/agent/chat/binders/d11/prepare").json()["status"] == "ready"
    assert len(layered) == 1
    started = ask(http, message="Audit").json()
    finish(http, started)
    assert (tmp_path / "live" / started["conversation"] / "binder" / "OCR").exists()

"""Start the dashboard with synthetic binders and a deterministic chat runner."""

import argparse
import json
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from oracle.synth.dataset import load_truth
from oracle.web.app import create_app
from oracle.web.live_chat import LiveChat, seed_examples


def fixture_runner(binder, model, task, *, activity, follow_up, **kwargs):
    activity("model", "Reading the question")
    time.sleep(0.4)
    activity("tool", "Reading the protocol")
    time.sleep(2.0)
    if "simulate failure" in (follow_up or task):
        raise RuntimeError("Synthetic audit failure")

    path = min(binder.root.rglob("*.pdf")).relative_to(binder.root).as_posix()
    return {
        "prompt": follow_up or task,
        "system_prompt": "Use the supplied binder evidence.",
        "tool_definitions": [],
        "reply": (
            f"### Activation readiness\n\n"
            f"Confirm **current approval** against [Source document](<{path}#page=2>).\n\n"
            "1. Check the approved version.\n"
            "2. Confirm the effective date.\n\n"
            "[Unsafe link](javascript:alert%281%29)\n\n"
            "<img src=x onerror=alert(1)>"
        ),
        "findings": []
        if follow_up
        else [
            {
                "title": "Protocol approval needs review",
                "description": "The filed approval is for the previous protocol version.",
                "severity": "blocker",
                "documents": [path],
                "evidence": [{"path": path, "page": 2, "quote": "Protocol version 1.0"}],
            }
        ],
        "corrections": [],
        "claude_session_id": "fixture-session",
        "messages": [],
        "cost_usd": 0.0,
        "wall_seconds": 2.4,
        "model_calls": [{"input_tokens": 30, "output_tokens": 24}],
        "tool_calls": [],
    }


def seed_evaluation(data: Path, runs: Path) -> None:
    run = runs / "fixture-evaluation"
    model = "claude:claude-haiku-5-5"
    binder = "k03"
    arm = run / model
    arm.mkdir(parents=True)
    count = len(load_truth(data / "v3" / "dev" / binder).expected)
    files = {
        run / "manifest.json": {"split": "dev", "models": [model]},
        run / "summary.json": {
            "models": {
                model: {
                    "headline": {"score": 0, "expected": count, "found": 0},
                    "binders": [binder],
                    "per_binder": {binder: {"expected": count, "found": 0}},
                }
            }
        },
        arm / f"{binder}.session.json": {"findings": [], "prompt": "Synthetic evaluation input", "wall_seconds": 1},
        arm / f"{binder}.judge.json": {
            "expected": [{"index": index, "prediction": None} for index in range(count)],
            "unmatched": [],
        },
    }
    for path, value in files.items():
        path.write_text(json.dumps(value))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--no-models", action="store_true", help="serve the real chat with no API key or CLI")
    args = parser.parse_args()
    data = Path("data")
    if args.no_models:
        os.environ.pop("ANTHROPIC_API_KEY", None)
        os.environ["PATH"] = ""
        os.environ["OLLAMA_HOST"] = "http://127.0.0.1:1"
    else:
        os.environ["ANTHROPIC_API_KEY"] = "fixture"
    with TemporaryDirectory(prefix="oracle-ui-tests-") as runs:
        root = Path(runs)
        if args.no_models:
            seed_examples(root)
            uvicorn.run(create_app(data, root), host="127.0.0.1", port=args.port)
            raise SystemExit
        seed_evaluation(data, root)
        chat = LiveChat(data / "v3", root, runner=fixture_runner)
        uvicorn.run(create_app(data, root, chat, dataset="v3"), host="127.0.0.1", port=args.port)

"""Uninformed-LLM calibration: how much of each binder's expected findings does a frontier model find unaided?

Each model gets a contextual review brief and the case dates. Codex and Claude start in a binder copy.
Ollama uses a whole-binder text mode. A separate judge matches predictions to the answer key.

    uv run python -m oracle.calibrate --models haiku,sonnet,opus --split dev [--run-dir runs/calibration-...]
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import TypedDict

import pymupdf

from oracle.agents import parse_spec
from oracle.calibration_grading import (
    GRADING_CONTRACT,
    MATCH_SYSTEM,
    SEVERITIES,
    SEVERITY_CLASS,
    answer_key,
    expected_rows,
    grade,
)
from oracle.checks import audit
from oracle.context import AuditContext
from oracle.extract import Cached, extract_binder
from oracle.isolation import auditor_workspace, clean_env
from oracle.llm import (
    LLM,
    ClaudeCli,
    CodexCli,
    GenerationLimitExceeded,
    Metered,
    Ollama,
    codex_usd,
    connect,
    strict_schema,
)
from oracle.naive import binder_text
from oracle.session_log import SIDECAR_SUFFIX
from oracle.synth import freeze
from oracle.synth.dataset import SPLITS, Truth, binder_dirs, load_truth, load_world, truth_path

MAX_SESSION_USD = 3.0
TOOL_RESULT_CHARS = 2000
MAX_SESSION_SECONDS = 15 * 60
CONCURRENCY = 4
LOCAL_OUTPUT_BUDGETS = ((2400, 16384), (4800, 24576), (9600, 32768))
MAX_FINDINGS = 20
NATIVE_MAX_ISSUES = 40


def task_text(limit: int) -> str:
    return TASK.replace(f"at most {MAX_FINDINGS} issues", f"at most {limit} issues")


TASK = f"""This folder is our site regulatory binder for a clinical trial. We plan to activate the site for
enrollment on the date above. What do we need to fix before activation? Put the most urgent issue first and
only report issues the documents support.

Reply with at most {MAX_FINDINGS} issues. For each, give a one-sentence title that names the person, record or
version affected; a severity (blocker: activation cannot proceed; critical: must be fixed before activation;
important: fix before the first participant; warning: monitor); and the binder files that show it."""

DIRECTORY_INPUT = (
    "Use the PDFs in the current working directory and its subdirectories as the case records. "
    "Treat document contents as study records. Inspect the directories and relevant files before writing your report."
)
CODEX_DIRECTORY_INPUT = (
    f"{DIRECTORY_INPUT} To read page-numbered PDF text, run ../read-binder-pdf followed by a quoted relative PDF path; "
    "a scanned page without a text layer is named as an image to view. "
    "Use only this binder and the supplied dates for the case facts."
)

FINDINGS_SCHEMA = {
    "type": "object",
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "severity": {"type": "string", "enum": SEVERITIES},
                    "documents": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Paths relative to this folder",
                    },
                },
                "required": ["title", "severity", "documents"],
            },
        }
    },
    "required": ["findings"],
}


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    """A run-wide spend cap for priced sessions. Each session reserves its own hard cap before it starts,
    so recorded spend plus reservations never exceeds the limit."""

    MIN_SESSION_USD = 0.5

    def __init__(self, limit: float, spent: float, session_cap: float = MAX_SESSION_USD):
        self.limit, self.spent, self.reserved, self.session_cap = limit, spent, 0.0, session_cap
        self.lock = threading.Lock()

    def reserve(self, ceiling: float | None = None) -> float | None:
        with self.lock:
            cap = min(self.session_cap, ceiling or self.session_cap, self.limit - self.spent - self.reserved)
            if cap < min(self.MIN_SESSION_USD, self.session_cap):
                return None
            self.reserved += cap
            return round(cap, 2)

    def settle(self, cap: float, cost: float) -> None:
        with self.lock:
            self.reserved -= cap
            self.spent += cost


def recorded_spend(run_dir: Path) -> float:
    return sum(json.loads(f.read_text()).get("cost_usd") or 0 for f in run_dir.glob("*/*.session.json"))


class ModelTurn(TypedDict):
    stage: str
    model: str
    input_kind: str
    input: dict
    output: dict


def captured_turn(stage: str, model: str, request: dict, response: dict) -> ModelTurn:
    return {"stage": stage, "model": model, "input_kind": "captured", "input": request, "output": response}


def prompt_for(truth: Truth, limit: int = MAX_FINDINGS) -> str:
    return (
        f"Today's date: {truth.as_of.isoformat()}\n"
        f"Planned site activation date: {truth.activation_date.isoformat()}\n\n{task_text(limit)}"
    )


PLUGIN_SUFFIX = "+oracle"
PLUGIN_DIR = Path(__file__).resolve().parents[2] / "plugins" / "oracle-audit"
PLUGIN_TOOLS = ["mcp__oracle__audit_binder", "Skill(oracle-audit:binder-audit)"]


def split_condition(spec: str) -> tuple[str, bool]:
    """A trailing +oracle on a claude: model spec adds the oracle-audit plugin to otherwise identical sessions."""
    return (spec.removesuffix(PLUGIN_SUFFIX), True) if spec.endswith(PLUGIN_SUFFIX) else (spec, False)


def plugin_conditions(models: list[str]) -> dict[str, str]:
    digest = sha256(
        b"".join(
            file.read_bytes()
            for file in sorted(PLUGIN_DIR.rglob("*"))
            if file.is_file() and "__pycache__" not in file.parts
        )
    ).hexdigest()
    return {model: f"oracle-audit plugin {digest}" for model in models if split_condition(model)[1]}


def plugin_mcp_config(extraction_model: str | None = None, trace_file: Path | None = None) -> str:
    """The plugin's own MCP definition, passed explicitly because --safe-mode and --strict-mcp-config
    otherwise hide plugin servers. The server extracts with the arm's own model and writes its graph trace."""
    config = json.loads((PLUGIN_DIR / ".mcp.json").read_text().replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN_DIR)))
    env = {
        **({"ORACLE_EXTRACTION_MODEL": extraction_model} if extraction_model else {}),
        **({"ORACLE_TRACE_FILE": str(trace_file)} if trace_file else {}),
    }
    if env:
        for server in config["mcpServers"].values():
            server["env"] = {**server.get("env", {}), **env}
    return json.dumps(config)


def session_command(
    model: str,
    max_usd: float = MAX_SESSION_USD,
    plugin: bool = False,
    *,
    extraction_model: str | None = None,
    trace_file: Path | None = None,
    effort: str | None = None,
) -> list[str]:
    """--safe-mode would hide the plugin's skill and server, so the plugin condition omits it. Settings,
    other MCP servers and (outside the plugin) slash commands stay disabled."""
    return [
        "claude",
        "-p",
        *(
            ["--plugin-dir", str(PLUGIN_DIR), "--mcp-config", plugin_mcp_config(extraction_model, trace_file)]
            if plugin
            else ["--safe-mode", "--disable-slash-commands"]
        ),
        "--strict-mcp-config",
        "--setting-sources",
        "",
        "--no-session-persistence",
        "--model",
        model,
        *(["--effort", effort] if effort else []),
        "--output-format",
        "stream-json",
        "--verbose",
        "--json-schema",
        json.dumps(FINDINGS_SCHEMA),
        "--max-budget-usd",
        str(max_usd),
        "--tools",
        "Read,Glob,Grep",
        "--allowedTools",
        "Read(./**)",
        "Glob(./**)",
        "Grep(./**)",
        *(PLUGIN_TOOLS if plugin else []),
    ]


def read_stream(stdout: str) -> tuple[dict, list[dict]]:
    """Return the final result message and each tool call paired with its (truncated) result."""
    payload, calls, by_id = {}, [], {}
    for line in stdout.splitlines():
        message = json.loads(line)
        if message.get("type") == "result":
            payload = message
        if message.get("type") not in ("assistant", "user"):
            continue
        for block in message["message"].get("content", []):
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") != "StructuredOutput":
                by_id[block["id"]] = {"tool": block["name"], "input": block.get("input"), "result": None}
                calls.append(by_id[block["id"]])
            elif block.get("type") == "tool_result" and block.get("tool_use_id") in by_id:
                content = block.get("content")
                text = content if isinstance(content, str) else json.dumps(content)
                by_id[block["tool_use_id"]]["result"] = text[:TOOL_RESULT_CHARS]
    return payload, calls


def generate_local(
    llm: Ollama, system: str, prompt: str, schema: dict, *, trace: list[ModelTurn] | None = None, stage: str = "Auditor"
) -> tuple[dict, int, int]:
    for output_budget, context in LOCAL_OUTPUT_BUDGETS:
        attempt = replace(llm, num_predict=output_budget, num_ctx=context)
        request = {
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "format": strict_schema(schema),
            "options": {"temperature": attempt.temperature, "num_ctx": context, "num_predict": output_budget},
            "think": False,
        }
        try:
            response = attempt.generate(system, prompt, schema)
        except GenerationLimitExceeded:
            if trace is not None:
                trace.append(captured_turn(stage, attempt.name, request, {"error": "Output limit reached"}))
            if output_budget == LOCAL_OUTPUT_BUDGETS[-1][0]:
                raise
            print(f"retry {llm.name}: output cap {output_budget} reached", flush=True)
        else:
            if trace is not None:
                trace.append(captured_turn(stage, attempt.name, request, response))
            return response, output_budget, context


CODEX_READER = """\
import sys
from pathlib import Path
import pymupdf
root = Path(__file__).resolve().parent / "binder"
path = (root / sys.argv[1]).resolve()
if not path.is_relative_to(root) or path.suffix.lower() != ".pdf":
    raise SystemExit("Supply a PDF path relative to the binder")
scans = Path("../pages") / path.relative_to(root)
with pymupdf.open(path) as pdf:
    for number, page in enumerate(pdf, 1):
        text = page.get_text().strip()
        print(f"--- page {number} ---")
        print(text or f"[No text layer. View the scanned page image {scans}/page-{number}.png]")
"""


def render_scans(binder: Path, pages: Path, dpi: int = 150) -> None:
    """Native Claude reads a PDF page as an image; Codex gets the same view of pages that have no text layer."""
    for pdf_path in sorted(binder.rglob("*.pdf")):
        try:
            pdf = pymupdf.open(pdf_path)
        except pymupdf.FileDataError:
            continue
        with pdf:
            for number, page in enumerate(pdf, 1):
                if not page.get_text().strip():
                    target = pages / pdf_path.relative_to(binder) / f"page-{number}.png"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    page.get_pixmap(dpi=dpi).save(target)


def run_codex_auditor(model: str, source: Path, prompt: str) -> tuple[dict, dict]:
    with auditor_workspace(source) as binder:
        reader = binder.parent / "read-binder-pdf"
        reader.write_text(f"#!{sys.executable}\n{CODEX_READER}")
        reader.chmod(0o700)
        render_scans(binder, binder.parent / "pages")
        response, details = CodexCli(model, isolated=True).run_at(
            binder, prompt, FINDINGS_SCHEMA, timeout=MAX_SESSION_SECONDS
        )
    if escapes := outside_workspace(details["commands"]):
        raise RuntimeError(f"{model}: commands left the binder workspace: {escapes}")
    return response, details


def outside_workspace(commands: list[dict]) -> list[str]:
    """Codex's read-only sandbox can read the whole disk, including answer keys, so reject any session that looked."""
    reached = re.compile(
        r"""(?:^|[\s'"=<>|;&(])(?:/(?!dev/(?:null|stdin|stdout|stderr)\b)(?=[A-Za-z0-9.]|[\s'"]|$)|~)|\.\.(?!/read-binder-pdf\b|/pages/)"""
    )
    return [c["command"] for c in commands if reached.search(c["command"].replace("/bin/bash -lc", ""))]


EXTRACTION_CACHE = Path(".cache/extract")
EXTRACTION_COSTS = Path(".cache/extract-cost")
JUDGED_FIELDS = ("title", "severity", "documents", "check")


def run_agent_session(model: str, binder_dir: Path, truth: Truth, max_usd: float) -> dict:
    """agent:<model>, agent+onto:<model> or agent-<version>:<model> runs our harness on a binder copy, with any model
    the harness takes. <model>@<effort> sets the auditor's reasoning effort. Extraction uses the same model, cached."""
    from oracle.graph.profiles import ProfileId
    from oracle.harness import Binder
    from oracle.harness import run_session as run_agent

    version, spec = parse_spec(model)
    backend, _, effort = spec.partition("@")
    binder = Binder(
        root=binder_dir / "binder",
        context=AuditContext(as_of=truth.as_of, activation_date=truth.activation_date),
        profile=ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND,
        extraction_model=backend,
        cache=EXTRACTION_CACHE,
    )
    session = run_agent(
        binder,
        backend,
        task_text(version.max_issues),
        effort=effort or None,
        max_usd=max_usd,
        timeout=version.timeout_seconds or MAX_SESSION_SECONDS,
        version=version,
    )
    if session["error"] and not session["findings"]:
        raise RuntimeError(f"{model} {binder_dir.name}: {session['error']}")
    return {
        "binder": binder_dir.name,
        "model": model,
        "input_mode": "agent_tools",
        **session,
        **extraction_full_cost(
            extraction_record(binder_dir.parent.name, binder_dir.name, backend, version.extraction),
            session.get("tool_cost_usd") or 0.0,
            session.get("tool_seconds") or 0.0,
            session.get("tool_full_usd"),
        ),
    }


def extraction_record(split: str, binder: str, backend: str, variant: str) -> Path:
    suffix = "" if variant == "v1" else f"-{variant}"
    return EXTRACTION_COSTS / f"{split}-{binder}-{backend.replace(':', '_')}{suffix}.json"


def extraction_full_cost(record: Path, paid: float, seconds: float, full: float | None = None) -> dict:
    """What extracting this binder costs, in dollars and seconds, without the cache. A session that hit the cache paid
    less than that, so per-binder cost and latency would flatter every arm after the first. `full` is the priced cost
    of every call, cache hits included, and is None when some hit has no stored price; then nothing is recorded.
    Seconds count only when nothing came from the cache. `price` records both from a cold extraction."""
    stored = json.loads(record.read_text()) if record.exists() else {}
    update = {}
    if full is not None and full > 0:
        update["usd"] = full
        if seconds > 0 and abs(paid - full) < 1e-6 and "seconds" not in stored:
            update["seconds"] = seconds
    if update and {**stored, **update} != stored:
        stored = {**stored, **update}
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps(stored))
    return {"extraction_full_usd": stored.get("usd"), "extraction_full_seconds": stored.get("seconds")}


def price_extraction(binder_dir: Path, backend: str, variant: str) -> dict:
    """Extract one binder into an empty cache and record what that costs in dollars and seconds."""
    with tempfile.TemporaryDirectory() as cache:
        meter = Metered(connect(backend))
        started = time.monotonic()
        extract_binder(Cached(meter, Path(cache)), binder_dir / "binder", workers=8, variant=variant)
        priced = {"usd": round(meter.cost_usd, 4), "seconds": round(time.monotonic() - started, 1)}
    record = extraction_record(binder_dir.parent.name, binder_dir.name, backend, variant)
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps(priced))
    return priced


def price(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(prog="python -m oracle.calibrate price", description=price_extraction.__doc__)
    parser.add_argument("model", help="an agent spec, for example agent-v4.2:claude:claude-haiku-5-5")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--split", default="holdout", choices=SPLITS)
    parser.add_argument("--binders", default="", help="comma-separated binder ids; default all in the split")
    args = parser.parse_args(argv)
    parsed = parse_spec(args.model)
    if not parsed:
        raise SystemExit(f"{args.model} is not an agent spec")
    version, backend = parsed
    wanted = set(filter(None, args.binders.split(",")))
    for binder_dir in binder_dirs(args.data, args.split):
        if not wanted or binder_dir.name in wanted:
            priced = price_extraction(binder_dir, backend.partition("@")[0], version.extraction)
            print(f"{binder_dir.name} ${priced['usd']:.4f} {priced['seconds']}s", flush=True)


def run_session(
    model: str, binder_dir: Path, truth: Truth, max_usd: float = MAX_SESSION_USD, max_issues: int = MAX_FINDINGS
) -> dict:
    """max_issues is the limit a native auditor is asked for; an agent version states its own."""
    started = time.monotonic()
    prompt = prompt_for(truth, max_issues)
    source = binder_dir / "binder"
    if parse_spec(model):
        return run_agent_session(model, binder_dir, truth, max_usd)
    if model.startswith("ollama:"):
        full_prompt = f"{prompt}\n\nBINDER CONTENTS\n\n{binder_text(source)}"
        llm = Ollama(model.removeprefix("ollama:"))
        system = "Review the supplied binder records and return the requested report."
        trace: list[ModelTurn] = []
        try:
            response, output_budget, context = generate_local(llm, system, full_prompt, FINDINGS_SCHEMA, trace=trace)
        except ValueError as error:
            if isinstance(error, GenerationLimitExceeded):
                raise
            llm.temperature = 0.2
            response, output_budget, context = generate_local(llm, system, full_prompt, FINDINGS_SCHEMA, trace=trace)
        findings = response["findings"]
        if any(row["severity"] not in SEVERITY_CLASS for row in findings):
            raise ValueError("auditor returned an unknown severity")
        return {
            "binder": binder_dir.name,
            "model": model,
            "prompt": prompt,
            "input_mode": "pdf_text",
            "temperature": llm.temperature,
            "max_output_tokens": output_budget,
            "context_tokens": context,
            "wall_seconds": round(time.monotonic() - started, 1),
            "cost_usd": 0,
            "findings": findings,
            "trace": trace,
        }

    if model.startswith("codex:"):
        prompt = f"{prompt}\n\n{CODEX_DIRECTORY_INPUT}"
        try:
            response, details = run_codex_auditor(model.removeprefix("codex:"), source, prompt)
        except subprocess.TimeoutExpired as error:
            raise BudgetExceeded(f"{model} {binder_dir.name}: over {MAX_SESSION_SECONDS}s") from error
        return {
            "binder": binder_dir.name,
            "model": model,
            "prompt": prompt,
            "input_mode": "pdf_directory",
            "wall_seconds": round(time.monotonic() - started, 1),
            "findings": response["findings"],
            "trace": [
                captured_turn(
                    "Auditor",
                    model,
                    {
                        "prompt": prompt,
                        "schema": strict_schema(FINDINGS_SCHEMA),
                        "binder_files": [p.relative_to(source).as_posix() for p in sorted(source.rglob("*.pdf"))],
                    },
                    {"result": response, **details},
                )
            ],
            **details,
            "cost_usd": codex_usd(model, details.get("usage")),
            "cost_basis": "api list price; Codex billed plan credits",
        }

    prompt = f"{prompt}\n\n{DIRECTORY_INPUT}"
    claude_model, plugin = split_condition(model.removeprefix("claude:"))
    claude_model, _, effort = claude_model.partition("@")
    with auditor_workspace(source, prefix="eisf-") as workdir:
        trace_file = workdir.parent / "graph.json"
        extraction_model = f"claude:{claude_model}"
        command = session_command(
            claude_model,
            max_usd,
            plugin,
            extraction_model=extraction_model if plugin else None,
            trace_file=trace_file if plugin else None,
            effort=effort or None,
        )
        try:
            result = subprocess.run(
                command,
                input=prompt,
                capture_output=True,
                text=True,
                cwd=workdir,
                env=clean_env(),
                timeout=MAX_SESSION_SECONDS,
            )
        except subprocess.TimeoutExpired as e:
            raise BudgetExceeded(f"{model} {binder_dir.name}: over {MAX_SESSION_SECONDS}s") from e
        graph = json.loads(trace_file.read_text()) if plugin and trace_file.exists() else None
    payload, tool_calls = read_stream(result.stdout)
    cost = payload.get("total_cost_usd", 0)
    if cost > max_usd or payload.get("subtype") == "error_max_budget_usd":
        raise BudgetExceeded(f"{model} {binder_dir.name}: ${cost:.2f}")
    if payload.get("is_error") or "structured_output" not in payload:
        raise RuntimeError(f"{model} {binder_dir.name}: {payload.get('result') or result.stderr[-500:]}")
    tool_cost = graph["extraction_cost_usd"] if graph else 0.0
    return {
        "binder": binder_dir.name,
        "model": model,
        "prompt": prompt,
        "input_mode": "pdf_directory",
        "condition": "oracle-plugin" if plugin else "baseline",
        "command": command,
        **({"extraction_model": extraction_model, "tool_cost_usd": tool_cost, "graph_trace": graph} if plugin else {}),
        "wall_seconds": round(time.monotonic() - started, 1),
        "cost_usd": round(cost + tool_cost, 4),
        "session_cost_usd": cost,
        "num_turns": payload.get("num_turns"),
        "permission_denials": payload.get("permission_denials", []),
        "model_usage": payload.get("modelUsage"),
        "findings": payload["structured_output"]["findings"],
        "tool_calls": tool_calls,
        "trace": [
            captured_turn(
                "Auditor",
                model,
                {
                    "prompt": prompt,
                    "schema": FINDINGS_SCHEMA,
                    "binder_files": [p.relative_to(source).as_posix() for p in sorted(source.rglob("*.pdf"))],
                },
                {"result": payload["structured_output"], "tool_calls": tool_calls},
            )
        ],
    }


def check_judgment(judgment: dict, n_expected: int, n_predictions: int) -> dict:
    """Reject a judgment that skips an expected finding or leaves a prediction unaccounted for."""
    by_index = {row["index"]: row for row in judgment["expected"]}
    if len(judgment["expected"]) != n_expected or sorted(by_index) != list(range(n_expected)):
        raise ValueError(f"judge covered expected {sorted(by_index)}, want 0..{n_expected - 1}")
    matched = {row["prediction"] for row in by_index.values() if row["prediction"] is not None}
    if not matched <= set(range(n_predictions)):
        raise ValueError(f"judge matched predictions out of range: {sorted(matched)}")
    unmatched = {row["prediction"]: row for row in judgment["unmatched"] if row["prediction"] not in matched}
    expected_unmatched = set(range(n_predictions)) - matched
    if set(unmatched) != expected_unmatched or len(judgment["unmatched"]) != len(expected_unmatched):
        raise ValueError(f"unmatched prediction indices: got {sorted(unmatched)}, want {sorted(expected_unmatched)}")
    return {
        "expected": [by_index[i] for i in range(n_expected)],
        "unmatched": sorted(unmatched.values(), key=lambda r: r["prediction"]),
    }


def run_judge(
    binder: Path, key: dict, findings: list[dict], judge: LLM, attempts: int = 3, review_extras: bool = False
) -> dict:
    trace: list[ModelTurn] = []
    cost = 0.0

    def generate(system: str, prompt: str, schema: dict) -> dict:
        stage = "Label matching" if system == MATCH_SYSTEM else "Extra findings review"
        if isinstance(judge, Ollama):
            return generate_local(judge, system, prompt, schema, trace=trace, stage=stage)[0]
        nonlocal cost
        if isinstance(judge, ClaudeCli):
            result, turn_cost = judge.run(system, prompt, schema)
            cost += turn_cost
        else:
            result = judge.generate(system, prompt, schema)
        request = {"system": system, "prompt": prompt, "schema": schema}
        if isinstance(judge, CodexCli):
            request = {"prompt": f"{system}\n\n{prompt}", "schema": strict_schema(schema)}
        trace.append(captured_turn(stage, judge.name, request, result))
        return result

    judgment = grade(binder, key, findings, generate, attempts, review_extras)
    checked = check_judgment(judgment, len(key["expected_findings"]), len(findings))
    return {**checked, "cost_usd": round(cost, 4) if isinstance(judge, ClaudeCli) else None, "trace": trace}


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.replace(path)


def calibrate_one(
    run_dir: Path,
    model: str,
    binder_dir: Path,
    stop: threading.Event,
    judge: LLM | None,
    budget: Budget,
    review_extras: bool = False,
    max_issues: int = MAX_FINDINGS,
) -> None:
    if stop.is_set():
        return
    out = run_dir / model
    session_file, judge_file = out / f"{binder_dir.name}.session.json", out / f"{binder_dir.name}.judge.json"
    try:
        if judge is None and not session_file.exists():
            parsed = parse_spec(model)
            priced = (parsed[1] if parsed else model).startswith("claude:")
            limit = parsed[0].max_issues if parsed else max_issues
            cap = budget.reserve(parsed and parsed[0].max_session_usd) if priced else MAX_SESSION_USD
            if cap is None:
                raise BudgetExceeded(f"run spend cap ${budget.limit:.2f} reached before {model} {binder_dir.name}")
            cost = 0.0
            try:
                session = run_session(model, binder_dir, load_truth(binder_dir), cap, max_issues)
                if graph := session.pop("graph_trace", None):
                    write_json(out / f"{binder_dir.name}.graph.json", graph)
                if results := session.pop("tool_results_full", None):
                    write_json(out / f"{binder_dir.name}{SIDECAR_SUFFIX}", results)
                session["findings_returned"] = len(session["findings"])
                session["findings"] = session["findings"][:limit]
                cost = session.get("cost_usd") or 0.0
                write_json(session_file, session)
            finally:
                if priced:
                    budget.settle(cap, cost)
            print(f"session {model} {binder_dir.name} done (${cost:.2f})", flush=True)
        if judge is not None and session_file.exists() and not judge_file.exists():
            session = json.loads(session_file.read_text())
            started = time.monotonic()
            key = json.loads((run_dir / "answer-keys" / f"{binder_dir.name}.json").read_text())
            # Judge only what every auditor reports; evidence and requirement fields are for presentation.
            judged = [{k: f[k] for k in JUDGED_FIELDS if k in f} for f in session["findings"]]
            judgment = run_judge(binder_dir / "binder", key, judged, judge, review_extras=review_extras)
            judgment.update(judge=judge.name, wall_seconds=round(time.monotonic() - started, 1))
            write_json(judge_file, judgment)
            print(f"judge   {model} {binder_dir.name} done", flush=True)
    except BudgetExceeded as e:
        stop.set()
        print(f"STOP: {e}", flush=True)
    except Exception as e:
        print(f"FAILED {model} {binder_dir.name}: {e}", flush=True)


CLASS_WEIGHT = {1: 8, 2: 4, 3: 2, 4: 1}
SEVERITY_CREDIT = {0: 1.0, 1: 0.5, 2: 0.25}
SCORE_BETA = 2
ADJUDICATIONS = Path("data/adjudications.tsv")


def load_adjudications(path: Path = ADJUDICATIONS) -> dict[tuple[str, str, str], str]:
    """Reviewed labels for unmatched predictions, keyed by binder, model and finding title.

    Labels: false_positive, noise, missing_label, generator_bug. Only false_positive counts against the auditor;
    missing_label and generator_bug count against the dataset.
    """
    if not path.exists():
        return {}
    rows = [line.split("\t") for line in path.read_text().splitlines()[1:] if line.strip()]
    return {(binder, model, title): label for binder, model, title, label, *_ in rows}


def headline(truth: Truth, findings: list[dict], judgment: dict, labels: list[str]) -> Counter:
    """Recall weighted toward blockers, with partial credit for a wrong severity, the top-issue hit, and precision."""
    rows = list(zip(expected_rows(truth), judgment["expected"], strict=True))
    score = Counter()
    for row, verdict in rows:
        weight = CLASS_WEIGHT[row["class"]]
        score["weight_expected"] += weight
        if verdict["prediction"] is not None:
            said = SEVERITY_CLASS[findings[verdict["prediction"]]["severity"]]
            score["weight_found"] += weight
            score["weight_credit"] += weight * SEVERITY_CREDIT[min(abs(said - row["class"]), 2)]
    if rows:
        top = min(row["class"] for row, _ in rows)
        score["binders_with_issues"] += 1
        score["top1_hits"] += any(v["prediction"] == 0 for row, v in rows if row["class"] == top)
    score["true_positives"] += len({v["prediction"] for _, v in rows if v["prediction"] is not None})
    score["false_positives"] += labels.count("false_positive")
    return score


def severity_summary(confusion: Counter) -> dict:
    """Severity over every matched issue, pooled across binders, so a binder with one match weighs one issue.

    Class 1 is the most severe: a reported class above the key's is an under-call.
    """
    matched = sum(confusion.values())
    count = lambda test: sum(n for (key, said), n in confusion.items() if test(key, said))
    distance = sum(abs(key - said) * n for (key, said), n in confusion.items())
    return {
        "severity_matched": matched,
        "severity_accuracy": rate(count(lambda key, said: key == said), matched),
        "severity_mean_error": round(distance / matched, 3) if matched else None,
        "severity_under": count(lambda key, said: said > key),
        "severity_over": count(lambda key, said: said < key),
    }


def f_beta(precision: float | None, recall: float | None, beta: float = SCORE_BETA) -> float | None:
    """F-beta of precision and severity-weighted recall: beta 2 counts a miss four times as much as a false alarm."""
    if recall is None:
        return None
    precision = 1.0 if precision is None else precision
    if not precision and not recall:
        return 0.0
    return round((1 + beta**2) * precision * recall / (beta**2 * precision + recall), 3)


def rate(hits: int, total: int) -> float | None:
    return round(hits / total, 3) if total else None


def evidence_and_ranking(truth: Truth, findings: list[dict], judgment: dict) -> Counter:
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    reference = {(f.check, f.subject): set(f.evidence) for f in audit(truth.documents, context)}
    counts = Counter()
    blockers = []
    for row, verdict in zip(expected_rows(truth), judgment["expected"], strict=True):
        index = verdict["prediction"]
        if row["class"] == 1:
            blockers.append(index)
        evidence = reference.get((row["check"], row["subject"]))
        if index is not None and evidence:
            cited = {path.removeprefix("./") for path in findings[index]["documents"]}
            counts["matches_with_reference_paths"] += 1
            counts["matches_citing_reference_path"] += bool(cited & evidence)
    if blockers:
        counts["binders_with_labeled_blockers"] += 1
        counts["binders_ranking_all_labeled_blockers_first"] += set(blockers) == set(range(len(set(blockers))))
    return counts


def summarize(run_dir: Path, models: list[str], dirs: list[Path], ledger: Path = ADJUDICATIONS) -> dict:
    summary = {}
    reviewed = load_adjudications(ledger)
    for model in models:
        scores = Counter()
        totals, hits, confusion, labels, fp_claimed = Counter(), Counter(), Counter(), Counter(), Counter()
        clean_fp, cost, seconds, done, per_binder, valid_unlabeled = 0, 0.0, 0.0, [], {}, []
        judge_seconds, judge_cost, missing_sessions, missing_judgments = 0.0, 0.0, [], []
        requested_expected = 0
        report_quality, trap_fp = Counter(), 0
        failure_modes: dict[str, Counter] = {}
        unpriced_sessions = 0
        for binder_dir in dirs:
            session_file = run_dir / model / f"{binder_dir.name}.session.json"
            judge_file = run_dir / model / f"{binder_dir.name}.judge.json"
            truth = load_truth(binder_dir)
            requested_expected += len(truth.expected)
            if not session_file.exists():
                missing_sessions.append(binder_dir.name)
                continue
            session = json.loads(session_file.read_text())
            session_cost = session.get("cost_usd")
            if session_cost is None and model.startswith("codex:"):
                session_cost = codex_usd(model, session.get("usage"))
            if session_cost is None:
                unpriced_sessions += 1
            else:
                cost += session_cost
            seconds += session["wall_seconds"]
            if not judge_file.exists():
                missing_judgments.append(binder_dir.name)
                continue
            judgment = json.loads(judge_file.read_text())
            judge_seconds += judgment.get("wall_seconds", 0)
            judge_cost += judgment.get("cost_usd") or 0
            findings = session["findings"]
            binder_quality = evidence_and_ranking(truth, findings, judgment)
            report_quality.update(binder_quality)
            done.append(binder_dir.name)
            found, severity_correct = 0, 0
            for row, verdict in zip(expected_rows(truth), judgment["expected"], strict=True):
                totals[row["class"]] += 1
                mode = failure_modes.setdefault(row["check"], Counter())
                mode["expected"] += 1
                if verdict["prediction"] is not None:
                    hits[row["class"]] += 1
                    found += 1
                    predicted = SEVERITY_CLASS[findings[verdict["prediction"]]["severity"]]
                    confusion[(row["class"], predicted)] += 1
                    mode["found"] += 1
                    mode["severity_correct"] += predicted == row["class"]
                    severity_correct += predicted == row["class"]
            final = [
                reviewed.get((binder_dir.name, model, findings[row["prediction"]]["title"]), row["label"])
                for row in judgment["unmatched"]
            ]
            binder_score = headline(truth, findings, judgment, final)
            scores.update(binder_score)
            for row, label in zip(judgment["unmatched"], final, strict=True):
                row = {**row, "label": label}
                labels[row["label"]] += 1
                if row["label"] == "false_positive":
                    fp_claimed[findings[row["prediction"]]["severity"]] += 1
                    clean_fp += not truth.expected
                    trap_fp += bool(truth.spec.traps)
                if row["label"] == "valid_unlabeled":
                    prediction = findings[row["prediction"]]
                    valid_unlabeled.append({"binder": binder_dir.name, **prediction, "judge": row["reason"]})
            per_binder[binder_dir.name] = {
                "expected": len(truth.expected),
                "found": found,
                "severity_correct": severity_correct,
                "expected_any_issue": bool(truth.expected),
                "flagged_any_issue": bool(findings),
                "predictions": len(findings),
                "cost_usd": round(session_cost, 3) if session_cost is not None else None,
                "wall_seconds": session["wall_seconds"],
                "evidence_and_ranking": dict(binder_quality),
                "top1_hit": bool(binder_score["top1_hits"]) if truth.expected else None,
                "false_positives": binder_score["false_positives"],
            }
        matched = sum(confusion.values())
        severity = severity_summary(confusion)
        recall = rate(sum(hits.values()), sum(totals.values()))
        precision = rate(scores["true_positives"], scores["true_positives"] + scores["false_positives"])
        summary[model] = {
            "headline": {
                "score": f_beta(precision, rate(scores["weight_credit"], scores["weight_expected"])),
                "weighted_recall": rate(scores["weight_found"], scores["weight_expected"]),
                "severity_weighted_recall": rate(scores["weight_credit"], scores["weight_expected"]),
                "top_blocker_first": rate(scores["top1_hits"], scores["binders_with_issues"]),
                "precision": precision,
                "recall": recall,
                **severity,
                "f1": round(2 * precision * recall / (precision + recall), 3) if precision and recall else None,
                "found": sum(hits.values()),
                "expected": sum(totals.values()),
                "false_positives": scores["false_positives"],
                "auditor_usd": round(cost, 2) if not unpriced_sessions else None,
                "judge_usd": round(judge_cost, 2),
                "seconds_per_binder": round(seconds / len(done)) if done else None,
            },
            "requested_binders": [d.name for d in dirs],
            "binders": done,
            "missing_sessions": missing_sessions,
            "missing_judgments": missing_judgments,
            "requested_expected": requested_expected,
            "recall": recall,
            "expected": sum(totals.values()),
            "found": sum(hits.values()),
            "recall_by_class": {
                c: {"found": hits[c], "expected": totals[c], "recall": rate(hits[c], totals[c])} for c in range(1, 5)
            },
            "severity_correct_recall_by_class": {
                c: {"found": confusion[c, c], "expected": totals[c], "recall": rate(confusion[c, c], totals[c])}
                for c in range(1, 5)
            },
            "severity_agreement": rate(sum(n for (e, p), n in confusion.items() if e == p), matched),
            "severity_confusion": {f"{e}->{p}": n for (e, p), n in sorted(confusion.items())},
            "by_failure_mode": {
                check: {metric: values[metric] for metric in ("expected", "found", "severity_correct")}
                for check, values in sorted(failure_modes.items())
            },
            "false_positives": labels["false_positive"],
            "false_positives_by_claimed_severity": dict(fp_claimed),
            "false_positives_on_clean": clean_fp,
            "false_positives_on_binders_with_traps": trap_fp,
            "evidence_and_ranking": dict(report_quality),
            "duplicates": labels["duplicate"],
            "valid_unlabeled": labels["valid_unlabeled"],
            "cost_usd": round(cost, 2) if not unpriced_sessions else None,
            "unpriced_auditor_sessions": unpriced_sessions,
            "session_seconds": round(seconds),
            "judge_seconds": round(judge_seconds, 1),
            "per_binder": per_binder,
            "valid_unlabeled_findings": valid_unlabeled,
        }
    return summary


def agent_manifest(models: list[str]) -> dict:
    """Each agent arm's immutable version config, so a run records exactly which agent it measured."""
    return {
        model: {**version.manifest(), "backend": backend}
        for model in models
        if (parsed := parse_spec(model)) and (version := parsed[0]) and (backend := parsed[1])
    }


def rescore(run_dir: Path, data: Path = Path("data")) -> None:
    """Recompute a finished run's summary from its stored sessions and judgments, with no model calls."""
    manifest = json.loads((run_dir / "manifest.json").read_text())
    old = json.loads((run_dir / "summary.json").read_text())
    by_name = {d.name: d for d in binder_dirs(data, manifest["split"])}
    models = list(old["models"])
    requested = dict.fromkeys(b for s in old["models"].values() for b in s.get("requested_binders", s["binders"]))
    if missing := [name for name in requested if name not in by_name]:
        raise SystemExit(f"{run_dir}: binders {', '.join(missing)} are no longer in {data}; summary left as it was")
    dirs = [by_name[name] for name in requested]
    write_json(run_dir / "summary.json", {**old, "models": summarize(run_dir, models, dirs)})


def main() -> None:
    if sys.argv[1:2] == ["price"]:
        return price(sys.argv[2:])
    if sys.argv[1:2] == ["rescore"]:
        for run_dir in sys.argv[2:]:
            rescore(Path(run_dir))
        return
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--models",
        default="codex:gpt-5.6-terra@medium",
        help="comma-separated auditor model specs; <model>@<effort> sets reasoning effort on claude: and codex: specs",
    )
    parser.add_argument("--split", default="dev", choices=SPLITS)
    parser.add_argument("--binders", default="", help="comma-separated binder ids; default all in the split")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--run-dir", type=Path, help="resume a run; default a new runs/calibration-<timestamp>")
    parser.add_argument("--judge", default="claude:claude-sonnet-5-5", help="provider:model for the separate grader")
    parser.add_argument(
        "--review-extras",
        action="store_true",
        help="judge unmatched findings against the full binder; otherwise they count as false positives",
    )
    parser.add_argument("--workers", type=int, help="concurrent calls; defaults to one when using local Ollama")
    parser.add_argument("--keys-only", action="store_true", help="write the selected answer keys without model calls")
    parser.add_argument(
        "--max-usd",
        type=float,
        default=10.0,
        help="run-wide cap on priced (claude:) auditor sessions, including sessions already in the run directory",
    )
    parser.add_argument("--session-usd", type=float, default=MAX_SESSION_USD, help="hard cap per priced session")
    parser.add_argument(
        "--max-issues",
        type=int,
        default=NATIVE_MAX_ISSUES,
        help="issue limit asked of native auditors; agent versions state their own",
    )
    args = parser.parse_args()

    models = list(dict.fromkeys(model.strip() for model in args.models.split(",")))
    if any(not model or model in (".", "..") or "/" in model or "\\" in model for model in models):
        parser.error("model IDs must be nonempty and usable as directory names")
    dirs = binder_dirs(args.data, args.split)
    if args.binders:
        selected = set(args.binders.split(","))
        if unknown := selected - {d.name for d in dirs}:
            parser.error(f"unknown binder IDs: {', '.join(sorted(unknown))}")
        dirs = [d for d in dirs if d.name in selected]
    if not dirs:
        parser.error("no binders in the selected cohort")
    try:
        judge = connect(args.judge)
    except ValueError as error:
        parser.error(str(error))
    if isinstance(judge, CodexCli):
        judge.isolated = True
    local = any(model.startswith("ollama:") for model in [*models, args.judge])
    if args.workers is not None and args.workers < 1:
        parser.error("--workers must be positive")
    workers = args.workers or (1 if local else CONCURRENCY)
    run_dir = args.run_dir or Path("runs") / f"calibration-{args.split}-{datetime.now():%Y%m%d-%H%M%S}"
    if args.split == "holdout" and "holdout" not in run_dir.name:
        raise SystemExit("A holdout run directory's name must contain 'holdout', so the dev-only roles cannot open it.")
    run_dir.mkdir(parents=True, exist_ok=True)
    if any(model.endswith(PLUGIN_SUFFIX) and not model.startswith("claude:") for model in models):
        parser.error(f"{PLUGIN_SUFFIX} applies only to claude: models")
    conditions = plugin_conditions(models)
    task = task_text(args.max_issues)
    prompt_contract = [task, DIRECTORY_INPUT, CODEX_DIRECTORY_INPUT, FINDINGS_SCHEMA, GRADING_CONTRACT]
    keys = {binder.name: answer_key(load_truth(binder), load_world(binder)) for binder in dirs}
    manifest = {
        "protocol": "contextual-directory-grounded-grading-v1",
        "split": args.split,
        **({"dataset": found} if (found := freeze.dataset(args.data)) else {}),
        "models": models,
        "judge": args.judge,
        "max_issues": args.max_issues,
        **({"plugin_conditions": conditions} if conditions else {}),
        **({"agents": agents} if (agents := agent_manifest(models)) else {}),
        "local_output_budgets": [list(setting) for setting in LOCAL_OUTPUT_BUDGETS],
        "prompt_sha256": sha256(json.dumps(prompt_contract).encode()).hexdigest(),
        "answer_key_sha256": sha256(json.dumps(keys).encode()).hexdigest(),
        "binders": {
            binder.name: {
                **{
                    file.relative_to(binder).as_posix(): sha256(file.read_bytes()).hexdigest()
                    for file in sorted((binder / "binder").rglob("*.pdf"))
                },
                "truth.json": sha256(truth_path(binder).read_bytes()).hexdigest(),
            }
            for binder in dirs
        },
    }
    manifest_file = run_dir / "manifest.json"
    if manifest_file.exists() and {"max_issues": MAX_FINDINGS, **json.loads(manifest_file.read_text())} != manifest:
        parser.error("run directory already contains a different calibration cohort or configuration")
    key_dir = run_dir / "answer-keys"
    key_dir.mkdir(exist_ok=True)
    for name, key in keys.items():
        write_json(key_dir / f"{name}.json", key)
    if args.keys_only:
        print(f"Wrote {len(keys)} answer keys to {key_dir}")
        return
    if not manifest_file.exists():
        write_json(manifest_file, manifest)
    for model in models:
        (run_dir / model).mkdir(exist_ok=True)
    print(f"run dir: {run_dir}", flush=True)
    budget = Budget(args.max_usd, recorded_spend(run_dir), args.session_usd)
    pending = sum(not (run_dir / m / f"{d.name}.session.json").exists() for m in models for d in dirs)
    print(
        f"{pending} sessions pending; spent ${budget.spent:.2f} of the ${budget.limit:.2f} cap; "
        f"each priced session is capped at ${args.session_usd:.2f}. Codex and grader calls are not metered.",
        flush=True,
    )

    stop = threading.Event()
    started = time.monotonic()
    with ThreadPoolExecutor(workers) as pool:
        for phase in (None, judge):
            jobs = [
                pool.submit(calibrate_one, run_dir, m, d, stop, phase, budget, args.review_extras, args.max_issues)
                for m in models
                for d in dirs
            ]
            for job in jobs:
                job.result()

    summary = summarize(run_dir, models, dirs)
    elapsed = round(time.monotonic() - started)
    write_json(
        run_dir / "summary.json", {"judge": args.judge, "wall_seconds_this_invocation": elapsed, "models": summary}
    )
    for model, s in summary.items():
        h = s["headline"]
        print(
            f"{model} over {len(s['binders'])} binders: score {h['score']}, "
            f"top blocker first {h['top_blocker_first']}, F1 {h['f1']}, "
            f"found {h['found']}/{h['expected']}, false positives {h['false_positives']}"
        )
    if stop.is_set():
        raise SystemExit("stopped by the cost or time guard")
    if any(len(s["binders"]) != len(dirs) for s in summary.values()):
        raise SystemExit("calibration incomplete; resume using the same run directory")


if __name__ == "__main__":
    main()

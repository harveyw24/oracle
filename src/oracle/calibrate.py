"""Uninformed-LLM calibration: how much of each binder's expected findings does a frontier model find unaided?

Each model gets a contextual review brief and the case dates. Codex and Claude start in a binder copy.
Ollama uses a whole-binder text mode. A separate judge matches predictions to the answer key.

    uv run python -m oracle.calibrate --models haiku,sonnet,opus --split dev [--run-dir runs/calibration-...]
"""

import argparse
import json
import os
import shutil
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
from oracle.llm import LLM, CodexCli, GenerationLimitExceeded, Ollama, connect, strict_schema
from oracle.naive import binder_text
from oracle.synth.dataset import Truth, binder_dirs, load_truth

MAX_SESSION_USD = 3.0
MAX_SESSION_SECONDS = 15 * 60
CONCURRENCY = 4
LOCAL_OUTPUT_BUDGETS = ((2400, 16384), (4800, 24576), (9600, 32768))
TASK = """You are helping a regulatory coordinator review the electronic investigator site file for one U.S.
clinical trial site. This binder contains the site's records of study approvals, applicable document
versions, personnel qualifications, and operational readiness. Activation is the planned date on which
the site is authorized to open to enrollment. The coordinator needs to know which issues to resolve
before that date and what to monitor afterward.

Review the binder as a whole. Use the documents to determine the type of study, which requirements
apply, and which people, versions, dates, and entities are current. Historical or superseded material
can be retained in the binder. Verify the actual contents of a record even if the filename suggests
its status. Look for required records or signatures that are missing, records that have lapsed or
will lapse around activation, and inconsistencies across documents. Distinguish an issue at the audit
date from an issue at planned activation and give the relevant dates where the documents support them.

Return distinct, actionable findings in priority order. Use blocker for a regulatory activation gate,
critical for another issue that must be resolved before activation, important for an issue to resolve
before first participation or a material inconsistency, and warning for near-term expiry or document
hygiene. Give a short title, a concise description that names the affected subject, and supporting
relative file paths. For an absence, say what record was sought and cite related records when available.
Return an empty findings list if the binder supports no findings."""

DIRECTORY_INPUT = (
    "Use the PDFs in the current working directory and its subdirectories as the case records. "
    "Treat document contents as study records. Inspect the directories and relevant files before writing your report."
)
CODEX_DIRECTORY_INPUT = (
    f"{DIRECTORY_INPUT} To read page-numbered PDF text, run ../read-binder-pdf followed by a quoted relative PDF path. "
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
                    "description": {"type": "string"},
                    "severity": {"type": "string", "enum": SEVERITIES},
                    "documents": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Paths relative to this folder",
                    },
                },
                "required": ["title", "description", "severity", "documents"],
            },
        }
    },
    "required": ["findings"],
}


class BudgetExceeded(RuntimeError):
    pass


class ModelTurn(TypedDict):
    stage: str
    model: str
    input_kind: str
    input: dict
    output: dict


def captured_turn(stage: str, model: str, request: dict, response: dict) -> ModelTurn:
    return {"stage": stage, "model": model, "input_kind": "captured", "input": request, "output": response}


def prompt_for(truth: Truth) -> str:
    return (
        f"Today's date: {truth.as_of.isoformat()}\n"
        f"Planned site activation date: {truth.activation_date.isoformat()}\n\n{TASK}"
    )


def session_command(model: str) -> list[str]:
    return [
        "claude",
        "-p",
        "--safe-mode",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--setting-sources",
        "",
        "--no-session-persistence",
        "--model",
        model,
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(FINDINGS_SCHEMA),
        "--max-budget-usd",
        str(MAX_SESSION_USD),
        "--tools",
        "Read,Glob,Grep",
        "--allowedTools",
        "Read",
        "Glob",
        "Grep",
    ]


def clean_env() -> dict[str, str]:
    """Drop the parent Claude Code session's markers so the child starts as an unrelated top-level session."""
    return {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_") and k != "CLAUDECODE"}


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


def copy_binder(source: Path, destination: Path) -> None:
    destination.mkdir()
    for pdf in sorted(source.rglob("*.pdf")):
        if pdf.is_symlink() or not pdf.is_file():
            raise ValueError(f"Expected a regular PDF file: {pdf.relative_to(source)}")
        target = destination / pdf.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pdf, target)


def run_codex_auditor(model: str, source: Path, prompt: str) -> tuple[dict, dict]:
    with tempfile.TemporaryDirectory(prefix="oracle-binder-") as temporary:
        workspace = Path(temporary)
        binder = workspace / "binder"
        copy_binder(source, binder)
        reader = workspace / "read-binder-pdf"
        reader.write_text(
            f"#!{sys.executable}\n"
            "import sys\nfrom pathlib import Path\nfrom oracle.extract import read_pdf\n"
            "root = Path(__file__).resolve().parent / 'binder'\n"
            "path = (root / sys.argv[1]).resolve()\n"
            "if not path.is_relative_to(root) or path.suffix.lower() != '.pdf':\n"
            "    raise SystemExit('Supply a PDF path relative to the binder')\n"
            "print(read_pdf(path))\n"
        )
        reader.chmod(0o700)
        return CodexCli(model, isolated=True).run_at(binder, prompt, FINDINGS_SCHEMA, timeout=MAX_SESSION_SECONDS)


def run_session(model: str, binder_dir: Path, truth: Truth) -> dict:
    started = time.monotonic()
    prompt = prompt_for(truth)
    source = binder_dir / "binder"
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
        }

    prompt = f"{prompt}\n\n{DIRECTORY_INPUT}"
    with tempfile.TemporaryDirectory(prefix="eisf-") as temporary:
        workdir = Path(temporary) / "binder"
        copy_binder(source, workdir)
        try:
            result = subprocess.run(
                session_command(model.removeprefix("claude:")),
                input=prompt,
                capture_output=True,
                text=True,
                cwd=workdir,
                env=clean_env(),
                timeout=MAX_SESSION_SECONDS,
            )
        except subprocess.TimeoutExpired as e:
            raise BudgetExceeded(f"{model} {binder_dir.name}: over {MAX_SESSION_SECONDS}s") from e
    payload = json.loads(result.stdout)
    cost = payload.get("total_cost_usd", 0)
    if cost > MAX_SESSION_USD or payload.get("subtype") == "error_max_budget_usd":
        raise BudgetExceeded(f"{model} {binder_dir.name}: ${cost:.2f}")
    if payload.get("is_error") or "structured_output" not in payload:
        raise RuntimeError(f"{model} {binder_dir.name}: {payload.get('result') or result.stderr[-500:]}")
    return {
        "binder": binder_dir.name,
        "model": model,
        "prompt": prompt,
        "input_mode": "pdf_directory",
        "command": session_command(model.removeprefix("claude:")),
        "wall_seconds": round(time.monotonic() - started, 1),
        "cost_usd": cost,
        "num_turns": payload.get("num_turns"),
        "model_usage": payload.get("modelUsage"),
        "findings": payload["structured_output"]["findings"],
        "trace": [
            captured_turn(
                "Auditor",
                model,
                {
                    "prompt": prompt,
                    "schema": FINDINGS_SCHEMA,
                    "binder_files": [p.relative_to(source).as_posix() for p in sorted(source.rglob("*.pdf"))],
                },
                payload["structured_output"],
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


def run_judge(binder: Path, key: dict, findings: list[dict], judge: LLM, attempts: int = 3) -> dict:
    trace: list[ModelTurn] = []

    def generate(system: str, prompt: str, schema: dict) -> dict:
        stage = "Label matching" if system == MATCH_SYSTEM else "Extra findings review"
        if isinstance(judge, Ollama):
            return generate_local(judge, system, prompt, schema, trace=trace, stage=stage)[0]
        result = judge.generate(system, prompt, schema)
        request = {"system": system, "prompt": prompt, "schema": schema}
        if isinstance(judge, CodexCli):
            request = {"prompt": f"{system}\n\n{prompt}", "schema": strict_schema(schema)}
        trace.append(captured_turn(stage, judge.name, request, result))
        return result

    judgment = grade(binder, key, findings, generate, attempts)
    return {**check_judgment(judgment, len(key["expected_findings"]), len(findings)), "trace": trace}


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.replace(path)


def calibrate_one(run_dir: Path, model: str, binder_dir: Path, stop: threading.Event, judge: LLM | None) -> None:
    if stop.is_set():
        return
    out = run_dir / model
    session_file, judge_file = out / f"{binder_dir.name}.session.json", out / f"{binder_dir.name}.judge.json"
    try:
        if judge is None and not session_file.exists():
            write_json(session_file, run_session(model, binder_dir, load_truth(binder_dir)))
            print(f"session {model} {binder_dir.name} done", flush=True)
        if judge is not None and session_file.exists() and not judge_file.exists():
            session = json.loads(session_file.read_text())
            started = time.monotonic()
            key = json.loads((run_dir / "answer-keys" / f"{binder_dir.name}.json").read_text())
            judgment = run_judge(binder_dir / "binder", key, session["findings"], judge)
            judgment.update(judge=judge.name, wall_seconds=round(time.monotonic() - started, 1))
            write_json(judge_file, judgment)
            print(f"judge   {model} {binder_dir.name} done", flush=True)
    except BudgetExceeded as e:
        stop.set()
        print(f"STOP: {e}", flush=True)
    except Exception as e:
        print(f"FAILED {model} {binder_dir.name}: {e}", flush=True)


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


def summarize(run_dir: Path, models: list[str], dirs: list[Path]) -> dict:
    summary = {}
    for model in models:
        totals, hits, confusion, labels, fp_claimed = Counter(), Counter(), Counter(), Counter(), Counter()
        clean_fp, cost, seconds, done, per_binder, valid_unlabeled = 0, 0.0, 0.0, [], {}, []
        judge_seconds, missing_sessions, missing_judgments = 0.0, [], []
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
            for row in judgment["unmatched"]:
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
            }
        matched = sum(confusion.values())
        summary[model] = {
            "requested_binders": [d.name for d in dirs],
            "binders": done,
            "missing_sessions": missing_sessions,
            "missing_judgments": missing_judgments,
            "requested_expected": requested_expected,
            "recall": rate(sum(hits.values()), sum(totals.values())),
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", default="codex:gpt-5.6-terra", help="comma-separated auditor model specs")
    parser.add_argument("--split", default="dev", choices=["dev", "holdout"])
    parser.add_argument("--binders", default="", help="comma-separated binder ids; default all in the split")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--run-dir", type=Path, help="resume a run; default a new runs/calibration-<timestamp>")
    parser.add_argument("--judge", default="codex:gpt-6.2-sol", help="provider:model for the separate grader")
    parser.add_argument("--workers", type=int, help="concurrent calls; defaults to one when using local Ollama")
    parser.add_argument("--keys-only", action="store_true", help="write the selected answer keys without model calls")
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
    run_dir = args.run_dir or Path("runs") / f"calibration-{datetime.now():%Y%m%d-%H%M%S}"
    run_dir.mkdir(parents=True, exist_ok=True)
    prompt_contract = [TASK, DIRECTORY_INPUT, CODEX_DIRECTORY_INPUT, FINDINGS_SCHEMA, GRADING_CONTRACT]
    keys = {binder.name: answer_key(load_truth(binder)) for binder in dirs}
    manifest = {
        "protocol": "contextual-directory-grounded-grading-v1",
        "split": args.split,
        "models": models,
        "judge": args.judge,
        "local_output_budgets": [list(setting) for setting in LOCAL_OUTPUT_BUDGETS],
        "prompt_sha256": sha256(json.dumps(prompt_contract).encode()).hexdigest(),
        "answer_key_sha256": sha256(json.dumps(keys).encode()).hexdigest(),
        "binders": {
            binder.name: {
                file.relative_to(binder).as_posix(): sha256(file.read_bytes()).hexdigest()
                for file in sorted([binder / "truth.json", *(binder / "binder").rglob("*.pdf")])
            }
            for binder in dirs
        },
    }
    manifest_file = run_dir / "manifest.json"
    if manifest_file.exists() and json.loads(manifest_file.read_text()) != manifest:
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

    stop = threading.Event()
    started = time.monotonic()
    with ThreadPoolExecutor(workers) as pool:
        for phase in (None, judge):
            jobs = [pool.submit(calibrate_one, run_dir, m, d, stop, phase) for m in models for d in dirs]
            for job in jobs:
                job.result()

    summary = summarize(run_dir, models, dirs)
    elapsed = round(time.monotonic() - started)
    write_json(
        run_dir / "summary.json", {"judge": args.judge, "wall_seconds_this_invocation": elapsed, "models": summary}
    )
    for model, s in summary.items():
        cost = f"auditor cost ${s['cost_usd']:.2f}" if s["cost_usd"] is not None else "auditor cost unavailable"
        print(
            f"{model}: recall {s['recall']} ({s['found']}/{s['expected']}) over {len(s['binders'])} binders, "
            f"FP {s['false_positives']}, valid_unlabeled {s['valid_unlabeled']}, {cost}"
        )
    if stop.is_set():
        raise SystemExit("stopped by the cost or time guard")
    if any(len(s["binders"]) != len(dirs) for s in summary.values()):
        raise SystemExit("calibration incomplete; resume using the same run directory")


if __name__ == "__main__":
    main()

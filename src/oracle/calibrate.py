"""Uninformed-LLM calibration: how much of each binder's expected findings does a frontier model find unaided?

Each model gets the binder and its audit and activation dates. Claude opens a binder copy with read tools.
Ollama gets all PDF text with filenames and page markers. A separate judge matches the findings to labels.

    uv run python -m oracle.calibrate --models haiku,sonnet,opus --split dev [--run-dir runs/calibration-...]
"""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from oracle.checks import audit
from oracle.context import AuditContext
from oracle.extract import read_pdf
from oracle.findings import CHECKS
from oracle.llm import LLM, Ollama, connect
from oracle.naive import binder_text
from oracle.synth.dataset import Truth, binder_dirs, load_truth

SEVERITIES = ["blocker", "critical", "important", "warning"]
SEVERITY_CLASS = {name: i + 1 for i, name in enumerate(SEVERITIES)}
MAX_SESSION_USD = 3.0
MAX_SESSION_SECONDS = 15 * 60
CONCURRENCY = 4
LOCAL_MAX_TOKENS = 2400
LOCAL_AUDIT_SYSTEM = (
    "Review the supplied binder and return your findings in priority order. "
    "Give at most 16 distinct, concrete findings. Use a short title, one sentence per finding, "
    "and at most two supporting file paths. If you find no problems, return an empty list."
)

TASK = (
    "This folder is a clinical trial site's regulatory binder (eISF) for a study about to activate. "
    "Review every document. Identify everything that is missing, expired or expiring soon, "
    "or inconsistent across documents, and rank by what would block site activation first."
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

JUDGE_SYSTEM = """You grade an audit of a clinical-trial regulatory binder against an answer key.

You get the answer key (expected findings), the full text of every document in the binder, \
and the auditor's numbered predictions in free text.

1. For each expected finding, give the index of the prediction that reports the same underlying problem \
(same person, lab, equipment or study-level item, and the same kind of defect), or null if none does. \
Ignore severity and wording when matching. A prediction that only gestures at the area without naming the \
actual problem is not a match. One prediction may match several expected findings only if it reports each.
2. Every prediction not used in step 1 gets exactly one label:
   - valid_unlabeled: a concrete problem that the document text shows (a date conflict, an internal \
inconsistency, an expiry, a missing signature, a required document that is absent), but the answer key \
does not list. The answer key is not a list of everything that can go wrong: judge the documents, not the key.
   - duplicate: restates a problem already reported by another prediction.
   - false_positive: not a real problem given the documents: a misread fact, a benign variation such as a \
name format or a superseded version kept on file, a requirement that does not apply to this study, a request \
for documents a US IND site file does not normally hold, or generic advice and speculation.
Give a one-line reason for each decision, citing the document text you relied on."""

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "expected": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "prediction": {"type": ["integer", "null"]},
                    "reason": {"type": "string"},
                },
                "required": ["index", "prediction", "reason"],
            },
        },
        "unmatched": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "prediction": {"type": "integer"},
                    "label": {"type": "string", "enum": ["valid_unlabeled", "duplicate", "false_positive"]},
                    "reason": {"type": "string"},
                },
                "required": ["prediction", "label", "reason"],
            },
        },
    },
    "required": ["expected", "unmatched"],
}

LOCAL_FINDINGS_SCHEMA = deepcopy(FINDINGS_SCHEMA)
LOCAL_FINDINGS_SCHEMA["properties"]["findings"]["maxItems"] = 16
local_item = LOCAL_FINDINGS_SCHEMA["properties"]["findings"]["items"]["properties"]
local_item["title"]["maxLength"] = 100
local_item["description"]["maxLength"] = 240
local_item["documents"]["maxItems"] = 2
local_item["documents"]["items"]["maxLength"] = 160


class BudgetExceeded(RuntimeError):
    pass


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


def run_session(model: str, binder_dir: Path, truth: Truth) -> dict:
    if model.startswith("ollama:"):
        started = time.monotonic()
        prompt = prompt_for(truth)
        full_prompt = f"{prompt}\n\nBINDER CONTENTS\n\n{binder_text(binder_dir / 'binder')}"
        llm = Ollama(model.removeprefix("ollama:"), num_predict=LOCAL_MAX_TOKENS)
        try:
            response = llm.generate(LOCAL_AUDIT_SYSTEM, full_prompt, LOCAL_FINDINGS_SCHEMA)
        except ValueError:
            llm.temperature = 0.2
            response = llm.generate(LOCAL_AUDIT_SYSTEM, full_prompt, LOCAL_FINDINGS_SCHEMA)
        findings = response["findings"]
        if any(row["severity"] not in SEVERITY_CLASS for row in findings):
            raise ValueError("auditor returned an unknown severity")
        return {
            "binder": binder_dir.name,
            "model": model,
            "prompt": prompt,
            "input_mode": "pdf_text",
            "temperature": llm.temperature,
            "wall_seconds": round(time.monotonic() - started, 1),
            "cost_usd": 0,
            "findings": findings,
        }

    workdir = Path(tempfile.mkdtemp(prefix="eisf-"))
    try:
        shutil.copytree(binder_dir / "binder", workdir, dirs_exist_ok=True)
        started = time.monotonic()
        try:
            result = subprocess.run(
                session_command(model.removeprefix("claude:")),
                input=prompt_for(truth),
                capture_output=True,
                text=True,
                cwd=workdir,
                env=clean_env(),
                timeout=MAX_SESSION_SECONDS,
            )
        except subprocess.TimeoutExpired as e:
            raise BudgetExceeded(f"{model} {binder_dir.name}: over {MAX_SESSION_SECONDS}s") from e
        wall = time.monotonic() - started
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    payload = json.loads(result.stdout)
    cost = payload.get("total_cost_usd", 0)
    if cost > MAX_SESSION_USD or payload.get("subtype") == "error_max_budget_usd":
        raise BudgetExceeded(f"{model} {binder_dir.name}: ${cost:.2f}")
    if payload.get("is_error") or "structured_output" not in payload:
        raise RuntimeError(f"{model} {binder_dir.name}: {payload.get('result') or result.stderr[-500:]}")
    return {
        "binder": binder_dir.name,
        "model": model,
        "prompt": prompt_for(truth),
        "command": session_command(model.removeprefix("claude:")),
        "wall_seconds": round(wall, 1),
        "cost_usd": cost,
        "num_turns": payload.get("num_turns"),
        "model_usage": payload.get("modelUsage"),
        "findings": payload["structured_output"]["findings"],
    }


def expected_rows(truth: Truth) -> list[dict]:
    return [
        {
            "index": i,
            "check": e.check,
            "subject": e.subject,
            "title": CHECKS[e.check].title,
            "class": CHECKS[e.check].tier + 1,
        }
        for i, e in enumerate(truth.expected)
    ]


def judge_prompt(binder: Path, truth: Truth, findings: list[dict]) -> str:
    key = {
        "audit_date": truth.as_of.isoformat(),
        "activation_date": truth.activation_date.isoformat(),
        "injected_defects": [f"{name}:{target}" if target else name for name, target in truth.spec.defects],
        "expected_findings": [{k: r[k] for k in ("index", "check", "subject", "title")} for r in expected_rows(truth)],
    }
    documents = [{"path": str(pdf.relative_to(binder)), "text": read_pdf(pdf)} for pdf in sorted(binder.rglob("*.pdf"))]
    predictions = [{"index": i, **f} for i, f in enumerate(findings)]
    return (
        f"ANSWER KEY\n{json.dumps(key, indent=1)}\n\n"
        f"DOCUMENTS ({len(documents)})\n{json.dumps(documents)}\n\n"
        f"PREDICTIONS ({len(predictions)})\n{json.dumps(predictions, indent=1)}"
    )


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


def local_judge_schema(n_expected: int, n_predictions: int) -> dict:
    reason = {"type": "string", "maxLength": 180}
    expected = {
        "type": "object",
        "properties": {"prediction": {"enum": [None, *range(n_predictions)]}, "reason": reason},
    }
    prediction = {
        "type": "object",
        "properties": {
            "label": {"enum": ["matched", "valid_unlabeled", "duplicate", "false_positive"]},
            "reason": reason,
        },
    }
    return {
        "type": "object",
        "properties": {
            "expected": {"type": "object", "properties": {str(i): expected for i in range(n_expected)}},
            "predictions": {"type": "object", "properties": {str(i): prediction for i in range(n_predictions)}},
        },
    }


def decode_local_judgment(response: dict) -> dict:
    expected = [{"index": int(i), **row} for i, row in response["expected"].items()]
    used = {row["prediction"] for row in expected if row["prediction"] is not None}
    unmatched = [{"prediction": int(i), **row} for i, row in response["predictions"].items() if int(i) not in used]
    if missing := [row["prediction"] for row in unmatched if row["label"] == "matched"]:
        raise ValueError(f"predictions {missing} have no corresponding expected match; label each as unmatched")
    return {"expected": expected, "unmatched": unmatched}


def run_judge(binder: Path, truth: Truth, findings: list[dict], judge: LLM, attempts: int = 3) -> dict:
    prompt = judge_prompt(binder, truth, findings)
    system, schema = JUDGE_SYSTEM, JUDGE_SCHEMA
    local = isinstance(judge, Ollama)
    if local:
        system += (
            "\nFor the JSON response, use objects keyed by the numbered indices. "
            "Include every prediction in the predictions object. Use the label 'matched' when a prediction "
            "is assigned to an expected finding, and use one of the three unmatched labels otherwise. "
            "Keep reasons short. Use an empty object when there are no indices."
        )
        schema = local_judge_schema(len(truth.expected), len(findings))
    feedback = ""
    for attempt in range(attempts):
        try:
            response = judge.generate(system, prompt + feedback, schema)
            return check_judgment(
                decode_local_judgment(response) if local else response,
                len(truth.expected),
                len(findings),
            )
        except (KeyError, ValueError, RuntimeError) as error:
            if attempt == attempts - 1:
                raise
            feedback = f"\n\nValidation error from previous attempt: {error}. Cover every index exactly as directed."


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
            judgment = run_judge(binder_dir / "binder", load_truth(binder_dir), session["findings"], judge)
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
        for binder_dir in dirs:
            session_file = run_dir / model / f"{binder_dir.name}.session.json"
            judge_file = run_dir / model / f"{binder_dir.name}.judge.json"
            truth = load_truth(binder_dir)
            requested_expected += len(truth.expected)
            if not session_file.exists():
                missing_sessions.append(binder_dir.name)
                continue
            if not judge_file.exists():
                missing_judgments.append(binder_dir.name)
                continue
            session, judgment = json.loads(session_file.read_text()), json.loads(judge_file.read_text())
            judge_seconds += judgment.get("wall_seconds", 0)
            findings = session["findings"]
            binder_quality = evidence_and_ranking(truth, findings, judgment)
            report_quality.update(binder_quality)
            done.append(binder_dir.name)
            cost += session["cost_usd"]
            seconds += session["wall_seconds"]
            found = 0
            for row, verdict in zip(expected_rows(truth), judgment["expected"], strict=True):
                totals[row["class"]] += 1
                if verdict["prediction"] is not None:
                    hits[row["class"]] += 1
                    found += 1
                    predicted = SEVERITY_CLASS[findings[verdict["prediction"]]["severity"]]
                    confusion[(row["class"], predicted)] += 1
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
                "predictions": len(findings),
                "cost_usd": round(session["cost_usd"], 3),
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
            "false_positives": labels["false_positive"],
            "false_positives_by_claimed_severity": dict(fp_claimed),
            "false_positives_on_clean": clean_fp,
            "false_positives_on_binders_with_traps": trap_fp,
            "evidence_and_ranking": dict(report_quality),
            "duplicates": labels["duplicate"],
            "valid_unlabeled": labels["valid_unlabeled"],
            "cost_usd": round(cost, 2),
            "session_seconds": round(seconds),
            "judge_seconds": round(judge_seconds, 1),
            "per_binder": per_binder,
            "valid_unlabeled_findings": valid_unlabeled,
        }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", default="haiku,sonnet,opus")
    parser.add_argument("--split", default="dev", choices=["dev", "holdout"])
    parser.add_argument("--binders", default="", help="comma-separated binder ids; default all in the split")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--run-dir", type=Path, help="resume a run; default a new runs/calibration-<timestamp>")
    parser.add_argument("--judge", default="claude:opus", help="provider:model for the separate grader")
    parser.add_argument("--workers", type=int, help="concurrent calls; defaults to one when using local Ollama")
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
    if isinstance(judge, Ollama):
        judge.num_predict = LOCAL_MAX_TOKENS
    local = any(model.startswith("ollama:") for model in [*models, args.judge])
    if args.workers is not None and args.workers < 1:
        parser.error("--workers must be positive")
    workers = args.workers or (1 if local else CONCURRENCY)
    run_dir = args.run_dir or Path("runs") / f"calibration-{datetime.now():%Y%m%d-%H%M%S}"
    for model in models:
        (run_dir / model).mkdir(parents=True, exist_ok=True)
    prompt_contract = [TASK, LOCAL_AUDIT_SYSTEM, FINDINGS_SCHEMA, LOCAL_FINDINGS_SCHEMA, JUDGE_SYSTEM, JUDGE_SCHEMA]
    manifest = {
        "split": args.split,
        "models": models,
        "judge": args.judge,
        "local_max_tokens": LOCAL_MAX_TOKENS,
        "prompt_sha256": sha256(json.dumps(prompt_contract).encode()).hexdigest(),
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
    if not manifest_file.exists():
        write_json(manifest_file, manifest)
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
        print(
            f"{model}: recall {s['recall']} ({s['found']}/{s['expected']}) over {len(s['binders'])} binders, "
            f"FP {s['false_positives']}, valid_unlabeled {s['valid_unlabeled']}, ${s['cost_usd']}"
        )
    if stop.is_set():
        raise SystemExit("stopped by the cost or time guard")
    if any(len(s["binders"]) != len(dirs) for s in summary.values()):
        raise SystemExit("calibration incomplete; resume using the same run directory")


if __name__ == "__main__":
    main()

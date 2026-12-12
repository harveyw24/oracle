import json
from hashlib import sha256
from pathlib import Path

from oracle.calibration_grading import answer_key
from oracle.context import AuditContext
from oracle.graph.profiles import ProfileId
from oracle.graph.trace import build_trace, diff_traces, subject_links
from oracle.synth.dataset import Truth, load_truth
from oracle.web.catalog import find_binder, pdf_paths

TRACE_INPUT_KINDS = {"captured", "saved_brief", "unavailable"}


def child(root: Path, name: str) -> Path | None:
    if not name or name in {".", ".."} or Path(name).name != name:
        return None
    path = root / name
    return path if not path.is_symlink() and path.resolve().is_relative_to(root.resolve()) else None


def read_object(root: Path, filename: str) -> dict:
    path = child(root, filename)
    if path is None:
        return {}
    try:
        value = json.loads(path.read_text())
    except OSError, ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def paths_with_suffix(folder: Path, suffix: str) -> set[str]:
    return {path.name.removesuffix(suffix) for path in folder.glob(f"*{suffix}") if not path.is_symlink()}


def scorecards(report: dict, review: dict, judge: str | None) -> list[dict]:
    scores = []
    if review:
        scores.append(
            {
                "source": "Reviewed matches",
                "found": review["matches"],
                "expected": review["labels"],
                "severity_correct": review.get("severity_correct_matches"),
                "by_class": {
                    tier: {
                        "found": row["matches"],
                        "expected": row["labels"],
                        "severity_correct": row["severity_correct"],
                    }
                    for tier, row in review.get("by_class", {}).items()
                },
                "evidence_and_ranking": review.get("evidence_and_ranking", {}),
            }
        )
    if report.get("expected") is not None and report.get("binders"):
        confusion = report.get("severity_confusion")
        correct = report.get("severity_correct_recall_by_class", {})
        by_class = {}
        for tier, row in report.get("recall_by_class", {}).items():
            fallback = confusion.get(f"{tier}->{tier}", 0) if confusion is not None else None
            by_class[tier] = {**row, "severity_correct": correct.get(tier, {}).get("found", fallback)}
        severity_correct = None
        if correct:
            severity_correct = sum(row["found"] for row in correct.values())
        elif confusion is not None:
            severity_correct = sum(confusion.get(f"{tier}->{tier}", 0) for tier in by_class)
        scores.append(
            {
                "source": judge or "Saved grading",
                "found": report["found"],
                "expected": report["expected"],
                "headline": report.get("headline"),
                "severity_correct": severity_correct,
                "by_class": by_class,
                "evidence_and_ranking": report.get("evidence_and_ranking", {}),
                "extra_findings": {
                    label: report[field]
                    for label, field in (
                        ("False positives", "false_positives"),
                        ("Duplicates", "duplicates"),
                        ("Valid unlabeled issues", "valid_unlabeled"),
                    )
                    if field in report
                },
            }
        )
    return scores


def run_overview(path: Path) -> dict | None:
    summary = read_object(path, "summary.json")
    manifest = read_object(path, "manifest.json")
    reviewed = read_object(path, "reviewed-summary.json").get("models", {})
    review_rows = read_object(path, "reviewed-label-matches.json").get("models", {})
    judge = summary.get("judge", manifest.get("judge"))
    models = []
    for name in dict.fromkeys([*manifest.get("models", []), *summary.get("models", {})]):
        folder = child(path, name)
        if folder is None or not folder.is_dir():
            continue
        report = summary.get("models", {}).get(name, {})
        sessions = paths_with_suffix(folder, ".session.json")
        judged = paths_with_suffix(folder, ".judge.json") & sessions
        requested = set(report.get("requested_binders", manifest.get("binders", {}))) | sessions
        per_binder = report.get("per_binder", {})
        cases = []
        for binder in sorted(requested):
            row = per_binder.get(binder, {})
            matches = review_rows.get(name, {}).get(binder)
            if not row and binder in sessions:
                predictions = read_object(folder, f"{binder}.session.json").get("findings", [])
                row = {"predictions": len(predictions)}
                if binder in judged:
                    decisions = read_object(folder, f"{binder}.judge.json").get("expected", [])
                    row.update(expected=len(decisions), found=sum(item["prediction"] is not None for item in decisions))
            cases.append(
                {
                    "id": binder,
                    "status": "Graded" if binder in judged else "Awaiting grade" if binder in sessions else "Pending",
                    "expected": row.get("expected", len(matches) if matches is not None else None),
                    "found": row.get("found"),
                    "reviewed_found": sum(i is not None for i in matches) if matches is not None else None,
                    "predictions": row.get("predictions"),
                    "top1_hit": row.get("top1_hit"),
                    "false_positives": row.get("false_positives"),
                }
            )
        models.append(
            {
                "name": name,
                "requested": len(requested),
                "audited": len(sessions),
                "graded": len(judged),
                "expected": report.get("expected") if judged else None,
                "found": report.get("found") if judged else None,
                "reviewed_expected": reviewed.get(name, {}).get("labels"),
                "reviewed_found": reviewed.get(name, {}).get("matches"),
                "scores": scorecards(report, reviewed.get(name, {}), judge),
                "audit_seconds": report.get("session_seconds"),
                "cases": cases,
            }
        )
    if not any(model["audited"] for model in models) and not (manifest.get("protocol") and models):
        return None
    return {
        "id": path.name,
        "protocol": manifest.get("protocol"),
        "split": manifest.get("split"),
        "judge": judge,
        "models": models,
    }


def list_runs(root: Path) -> list[dict]:
    if not root.is_dir():
        return []
    folders = [path for path in root.iterdir() if path.is_dir() and not path.is_symlink()]
    return [
        run
        for path in sorted(folders, key=lambda item: (item.stat().st_mtime, item.name), reverse=True)
        if (run := run_overview(path)) is not None
    ]


def get_key(run: Path, binder_id: str, binder: Path | None) -> tuple[dict, str | None]:
    key_dir = child(run, "answer-keys")
    if key_dir is not None and (key := read_object(key_dir, f"{binder_id}.json")):
        return key, "Saved with run"
    if binder is not None:
        truth = (binder / "truth.json").read_bytes()
        checksum = read_object(run, "manifest.json").get("binders", {}).get(binder_id, {}).get("truth.json")
        if checksum is None or sha256(truth).hexdigest() == checksum:
            return answer_key(Truth.model_validate_json(truth)), "Rebuilt from benchmark fixture"
    return {}, None


def grade_view(key: dict, predictions: list[dict], expected: list[dict], extras: list[dict], source: str) -> dict:
    labels = {row["index"]: row for row in key.get("expected_findings", [])}
    matched = [row for row in expected if row["prediction"] is not None]
    correct = sum(
        labels[row["index"]]["severity"] == predictions[row["prediction"]]["severity"]
        for row in matched
        if row["index"] in labels and 0 <= row["prediction"] < len(predictions)
    )
    return {
        "source": source,
        "found": len(matched),
        "expected": len(expected),
        "severity_correct": correct if key else None,
        "matches": expected,
        "extras": extras,
    }


def trace_view(session: dict, model: str) -> dict:
    raw_trace = session.get("trace")
    if isinstance(raw_trace, list) and raw_trace:
        turns = []
        for raw in raw_trace:
            if not isinstance(raw, dict):
                continue
            input_kind = raw.get("input_kind")
            if input_kind not in TRACE_INPUT_KINDS:
                input_kind = "captured" if "input" in raw else "unavailable"
            turns.append(
                {
                    "stage": raw.get("stage") or "Auditor",
                    "model": raw.get("model") or model,
                    "input_kind": input_kind,
                    "input": raw.get("input"),
                    "output": raw.get("output"),
                }
            )
        return {"turns": turns}

    if "prompt" not in session and "findings" not in session:
        return {"turns": []}
    return {
        "turns": [
            {
                "stage": "Auditor",
                "model": session.get("model") or model,
                "input_kind": "saved_brief" if session.get("prompt") else "unavailable",
                "input": session.get("prompt"),
                "output": {
                    "findings": session.get("findings"),
                    **{key: session[key] for key in ("commands", "tool_calls") if key in session},
                },
            }
        ]
    }


def graph_view(root: Path, data_root: Path, run_id: str, model: str, binder_id: str) -> dict | None:
    """The graph a plugin session built, beside the same projection and rules run on the binder's truth documents."""
    run = child(root, run_id)
    folder = child(run, model) if run is not None else None
    if folder is None:
        return None
    extracted = read_object(folder, f"{binder_id}.graph.json")
    if not extracted:
        return None
    result = {"extracted": extracted, "links": subject_links(extracted["records"]), "truth": None, "diff": None}
    binder = find_binder(data_root, binder_id)
    if binder is None:
        return result
    truth = load_truth(binder)
    choice = ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND
    reference = build_trace(truth.documents, AuditContext.model_validate(extracted["context"]), choice)
    expected = [{"check": item.check, "subject": item.subject} for item in truth.expected]
    result["diff"] = diff_traces(reference, extracted, expected)
    result["truth"] = {
        **{key: value for key, value in reference.items() if key != "documents"},
        "links": subject_links(reference["records"]),
    }
    return result


def case_detail(root: Path, data_root: Path, run_id: str, model: str, binder_id: str) -> dict | None:
    run = child(root, run_id)
    if run is None or (overview := run_overview(run)) is None:
        return None
    model_view = next((m for m in overview["models"] if m["name"] == model), None)
    if model_view is None or not any(row["id"] == binder_id for row in model_view["cases"]):
        return None
    folder = child(run, model)
    if folder is None:
        return None
    binder = find_binder(data_root, binder_id)
    key, key_source = get_key(run, binder_id, binder)
    session = read_object(folder, f"{binder_id}.session.json")
    predictions = session.get("findings")
    judgment = read_object(folder, f"{binder_id}.judge.json")
    grades = []
    if judgment and predictions is not None:
        grades.append(
            grade_view(
                key,
                predictions,
                judgment.get("expected", []),
                judgment.get("unmatched", []),
                judgment.get("judge") or overview["judge"] or "Saved judge",
            )
        )
    review = read_object(run, "reviewed-label-matches.json").get("models", {}).get(model, {}).get(binder_id)
    if review is not None and predictions is not None:
        matches = [{"index": i, "prediction": prediction} for i, prediction in enumerate(review)]
        grades.insert(0, grade_view(key, predictions, matches, [], "Reviewed matches"))
    return {
        "binder": binder_id,
        "key": key or None,
        "key_source": key_source,
        "predictions": predictions,
        "trace": {
            "turns": trace_view(session, model)["turns"]
            + (trace_view(judgment, judgment.get("judge") or "Judge")["turns"] if judgment else [])
        },
        "input_mode": session.get("input_mode"),
        "wall_seconds": session.get("wall_seconds"),
        "extraction_model": session.get("extraction_model"),
        "tool_cost_usd": session.get("tool_cost_usd"),
        "has_graph": child(folder, f"{binder_id}.graph.json") is not None
        and (folder / f"{binder_id}.graph.json").is_file(),
        "grades": grades,
        "available_paths": pdf_paths(binder / "binder") if binder is not None else [],
    }

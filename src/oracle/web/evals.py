"""The Evaluations page: headline metrics per agent version and native baseline on the frozen benchmark.

Runs on retired binders are archived, not deleted. Several runs of one arm average into one point, so each version
has one number per metric.
"""

import json
from functools import cache
from hashlib import sha256
from pathlib import Path

from oracle.agents import AGENTS, PRODUCTION, parse_spec
from oracle.calibrate import extraction_record, f_beta, headline, load_adjudications
from oracle.extract import VARIANTS
from oracle.extraction_quality import CACHE as EXTRACT_CACHE
from oracle.llm import codex_usd
from oracle.synth import freeze
from oracle.synth.dataset import binder_dirs, load_truth, truth_path
from oracle.web.runs import arm_identity, child, current_binders, is_legacy, read_object

METRICS = (
    "score",
    "weighted_recall",
    "recall",
    "precision",
    "f1",
    "top_blocker_first",
    "severity_accuracy",
    "severity_mean_error",
    "false_positives",
    "false_positives_per_binder",
    "usd_per_binder",
    "seconds_per_binder",
)
BASELINE = "claude:claude-haiku-5-5"
MODEL_NAMES = {
    "claude-haiku-5-5": "Haiku 5.5",
    "claude-sonnet-5-5": "Sonnet 5.5",
    "claude-opus-5-5": "Opus 5.5",
    "gpt-5.6-terra": "Terra 5.6",
    "gpt-5.6-luna": "Luna 5.6",
    "gpt-6.1-terra": "Terra 6.1",
    "gpt-6.2-sol": "Sol 6.2",
}


def model_name(spec: str) -> str:
    bare = spec.split(":", 1)[-1].split("@")[0]
    return MODEL_NAMES.get(bare, bare)


HARNESSES = {"claude": "Native Claude", "codex": "Native Codex"}


def arm_key(model: str, identity: dict) -> tuple[str, str, str]:
    """Key, label and harness: Oracle for an agent version, otherwise the native CLI that ran the model."""
    if identity["kind"] == "agent":
        return (
            f"{identity['version']}:{identity['backend']}",
            f"{identity['version']} · {model_name(identity['backend'])}",
            "Oracle",
        )
    harness = HARNESSES.get(model.partition(":")[0], model.partition(":")[0])
    return model.split("@")[0], f"{harness} · {model_name(model)}", harness


@cache
def mean_call_usd(namespace: Path) -> float | None:
    prices = [float(p.read_text()) for p in namespace.glob("*.usd")]
    return sum(prices) / len(prices) if prices else None


def estimated_extraction_usd(session: dict, extraction: str) -> float | None:
    """Calls cached by a run that recorded no price count at the mean price of the calls in the same cache."""
    meter = session.get("extraction") or {}
    if meter.get("full_usd") is None:
        return None
    unpriced = meter.get("unpriced_hits") or 0
    mean = mean_call_usd(EXTRACT_CACHE / VARIANTS[extraction].cache_namespace) if unpriced else 0.0
    return None if mean is None else meter["full_usd"] + unpriced * mean


def binder_totals(arm: Path, model: str, binder: str, split: str) -> tuple[float | None, float]:
    """Agent cost and latency count a full extraction even when the session read it from the cache. With no known
    full price the cost is unknown, since a partly cached session paid only part of it."""
    parsed = parse_spec(model)
    backend = parsed[1].partition("@")[0] if parsed else None
    session = read_object(arm, f"{binder}.session.json")
    cost, wall = session.get("cost_usd"), session.get("wall_seconds") or 0
    if backend:
        path = extraction_record(split, binder, backend, parsed[0].extraction)
        record = json.loads(path.read_text()) if path.exists() else {}
        full = (
            session.get("tool_full_usd")
            or record.get("usd")
            or session.get("extraction_full_usd")
            or estimated_extraction_usd(session, parsed[0].extraction)
        )
        if cost is not None:
            cost = None if full is None else cost - (session.get("tool_cost_usd") or 0.0) + full
        full_seconds = record.get("seconds") or session.get("extraction_full_seconds")
        if full_seconds is not None and "tool_seconds" in session:
            wall = wall - session["tool_seconds"] + full_seconds
    if cost is None and model.startswith("codex:"):
        cost = codex_usd(model, session.get("usage"))
    return cost, wall


def session_totals(arm: Path, model: str, binders: list[str], split: str) -> tuple[float | None, float | None]:
    rows = [binder_totals(arm, model, binder, split) for binder in binders]
    costs = [cost for cost, _ in rows]
    return (None if None in costs else sum(costs)), sum(wall for _, wall in rows)


def binder_score(truth, session: dict, judgment: dict, model: str, binder: str, reviewed: dict) -> float | None:
    """The run score formula on one binder; None when the binder has nothing expected."""
    if "expected" not in judgment:
        return None
    findings = session.get("findings", [])
    labels = [
        reviewed.get((binder, model, findings[row["prediction"]]["title"]), row["label"])
        for row in judgment.get("unmatched", [])
    ]
    tally = headline(truth, findings, judgment, labels)
    reported = tally["true_positives"] + tally["false_positives"]
    precision = tally["true_positives"] / reported if reported else None
    credit = tally["weight_credit"] / tally["weight_expected"] if tally["weight_expected"] else None
    return f_beta(precision, credit)


def run_cases(arm: Path, model: str, report: dict, split: str, dirs: dict[str, Path], reviewed: dict) -> list[dict]:
    cases = []
    for binder in report["binders"]:
        row = report.get("per_binder", {}).get(binder, {})
        usd, seconds = binder_totals(arm, model, binder, split)
        session, judgment = read_object(arm, f"{binder}.session.json"), read_object(arm, f"{binder}.judge.json")
        score = (
            binder_score(load_truth(dirs[binder]), session, judgment, model, binder, reviewed)
            if binder in dirs
            else None
        )
        cases.append(
            {
                "binder": binder,
                "found": row.get("found"),
                "expected": row.get("expected"),
                "false_positives": row.get("false_positives"),
                "reported": row.get("predictions"),
                "score": score,
                "usd": round(usd, 4) if usd is not None else None,
                "seconds": round(seconds, 1),
            }
        )
    return cases


def graded_on_other_keys(manifest: dict, dirs: dict[str, Path]) -> bool:
    """A run graded against an earlier build of a binder that kept its name, such as a regenerated dataset."""
    return any(
        name in dirs and files.get("truth.json") != sha256(truth_path(dirs[name]).read_bytes()).hexdigest()
        for name, files in manifest.get("binders", {}).items()
    )


def run_points(path: Path, split: str, current: set[str], dirs: dict[str, Path], reviewed: dict) -> list[dict]:
    summary, manifest = read_object(path, "summary.json"), read_object(path, "manifest.json")
    if manifest.get("split") != split or graded_on_other_keys(manifest, dirs):
        return []
    points = []
    for model, report in summary.get("models", {}).items():
        head, binders = report.get("headline", {}), report.get("binders", [])
        arm = child(path, model)
        if not binders or head.get("score") is None or arm is None or is_legacy(split, set(binders), current):
            continue
        identity = arm_identity(model, manifest)
        if identity["kind"] == "plugin":
            continue
        usd, seconds = session_totals(arm, model, binders, split)
        key, label, harness = arm_key(model, identity)
        found, expected, false_positives = head.get("found"), head.get("expected"), head.get("false_positives") or 0
        points.append(
            {
                "run": path.name,
                "judge": summary.get("judge", manifest.get("judge")),
                "sessions": sha256(
                    b"".join((arm / f"{b}.session.json").read_bytes() for b in sorted(binders))
                ).hexdigest(),
                "model": model,
                "key": key,
                "label": label,
                "harness": harness,
                "kind": identity["kind"],
                "version": identity["version"],
                "binders": len(binders),
                "complete": len(binders) >= len(dirs),
                "cases": run_cases(arm, model, report, split, dirs, reviewed),
                "dataset": manifest.get("dataset"),
                "score": head["score"],
                "weighted_recall": head.get("weighted_recall"),
                "f1": head.get("f1"),
                "false_positives": false_positives,
                "recall": head.get("recall", ratio(found, expected)),
                "precision": head.get("precision", ratio(found, (found or 0) + false_positives)),
                "top_blocker_first": head.get("top_blocker_first"),
                "severity_accuracy": head.get("severity_accuracy", severity_fallback(report)),
                "severity_mean_error": head.get("severity_mean_error"),
                "severity_matched": head.get("severity_matched"),
                "false_positives_per_binder": round(false_positives / len(binders), 2),
                "usd_per_binder": round(usd / len(binders), 4) if usd is not None else None,
                "seconds_per_binder": round(seconds / len(binders), 1),
            }
        )
    return points


JUDGE_RANK = ("opus", "sonnet")


def regrades_resolved(points: list[dict]) -> list[dict]:
    """A regrade copies an arm's sessions into a new run under another judge. Count those sessions once, under the
    strongest judge, so a regrade replaces its source instead of averaging with it."""
    rank = lambda point: next(
        (i for i, name in enumerate(JUDGE_RANK) if name in (point["judge"] or "")), len(JUDGE_RANK)
    )
    best: dict[tuple, dict] = {}
    for point in points:
        group = (point["key"], point["sessions"])
        if group not in best or rank(point) < rank(best[group]):
            best[group] = point
    return [point for point in points if best[(point["key"], point["sessions"])] is point]


def severity_fallback(report: dict) -> float | None:
    """Older summaries hold severity per class but no pooled accuracy."""
    correct, found = report.get("severity_correct_recall_by_class"), report.get("recall_by_class")
    if not correct or not found:
        return None
    return ratio(sum(row["found"] for row in correct.values()), sum(row["found"] for row in found.values()))


def ratio(part: int | None, whole: int | None) -> float | None:
    return round(part / whole, 3) if part is not None and whole else None


def mean(values: list) -> float | None:
    present = [v for v in values if v is not None]
    return round(sum(present) / len(present), 4) if present else None


def benchmark(root: Path, data_root: Path, split: str = "holdout") -> dict:
    dirs = binder_dirs(data_root, split)
    current = current_binders(data_root) or set()
    folders = sorted((p for p in root.iterdir() if p.is_dir() and not p.is_symlink()), key=lambda p: p.stat().st_mtime)
    named, reviewed = {d.name: d for d in dirs}, load_adjudications()
    points = regrades_resolved(
        [point for path in folders for point in run_points(path, split, current, named, reviewed)]
    )
    arms: dict[str, dict] = {}
    for point in points:
        arm = arms.setdefault(
            point["key"],
            {key: point[key] for key in ("key", "label", "harness", "kind", "version", "model")} | {"runs": []},
        )
        arm["runs"].append(
            {
                key: point[key]
                for key in (
                    "run",
                    "model",
                    "judge",
                    "binders",
                    "complete",
                    "dataset",
                    "cases",
                    "severity_matched",
                    *METRICS,
                )
            }
        )
    for arm in arms.values():
        arm["metrics"] = {metric: mean([run[metric] for run in arm["runs"]]) for metric in METRICS}
        arm["complete"] = any(run["complete"] for run in arm["runs"])
        arm["severity_matched"] = sum(run["severity_matched"] or 0 for run in arm["runs"])
    order = list(AGENTS)
    ranked = sorted(
        arms.values(),
        key=lambda a: (a["kind"] != "agent", order.index(a["version"]) if a["version"] in order else 99, a["label"]),
    )
    baseline = arms.get(BASELINE)
    manifests = [read_object(path, "manifest.json") for path in folders]
    return {
        "split": split,
        "earlier_build_runs": sum(m.get("split") == split and graded_on_other_keys(m, named) for m in manifests),
        "binders": len(dirs),
        "expected": sum(len(load_truth(d).expected) for d in dirs),
        "dataset": freeze.dataset(data_root),
        "baseline": {"key": BASELINE, "label": baseline["label"], "metrics": baseline["metrics"]} if baseline else None,
        "arms": ranked,
        "versions": [version_card(name, arms) for name in AGENTS],
    }


def version_card(name: str, arms: dict) -> dict:
    version = AGENTS[name]
    on_haiku = [
        arm for key, arm in arms.items() if arm["version"] == name and key.split("@")[0] == f"{name}:{BASELINE}"
    ]
    measured = max(on_haiku, key=lambda arm: len(arm["runs"]), default=None)
    return {
        "name": name,
        "title": version.title,
        "parent": version.parent,
        "production": name == PRODUCTION,
        "headline": version.changes[0],
        "changes": list(version.changes),
        "tools": len(version.tools),
        "skills": list(version.skills),
        "world_model": version.world_model,
        "verify": version.verify,
        "cite": version.cite,
        "metrics": measured["metrics"] if measured else None,
        "runs": len(measured["runs"]) if measured else 0,
    }

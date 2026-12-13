"""The Evaluations page: headline metrics per agent version and native baseline on the frozen benchmark.

Runs on retired binders are archived, not deleted. Several runs of one arm average into one point, so each version
has one number per metric.
"""

import json
from hashlib import sha256
from pathlib import Path

from oracle.agents import AGENTS, PRODUCTION, parse_spec
from oracle.calibrate import extraction_record
from oracle.llm import codex_usd
from oracle.synth import freeze
from oracle.synth.dataset import binder_dirs, load_truth
from oracle.web.runs import arm_identity, child, current_binders, is_legacy, read_object

METRICS = (
    "score",
    "recall",
    "precision",
    "top_blocker_first",
    "severity_accuracy",
    "severity_mean_error",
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


def session_totals(arm: Path, model: str, binders: list[str], split: str) -> tuple[float | None, float | None]:
    """Agent cost and latency count a full extraction even when the session read it from the cache."""
    usd, seconds = 0.0, 0.0
    parsed = parse_spec(model)
    backend = parsed[1].partition("@")[0] if parsed else None
    for binder in binders:
        session = read_object(arm, f"{binder}.session.json")
        cost, wall = session.get("cost_usd"), session.get("wall_seconds") or 0
        if backend:
            path = extraction_record(split, binder, backend, parsed[0].extraction)
            record = json.loads(path.read_text()) if path.exists() else {}
            full = session.get("extraction_full_usd") or record.get("usd")
            if cost is not None and full is not None:
                cost = cost - (session.get("tool_cost_usd") or 0.0) + full
            full_seconds = session.get("extraction_full_seconds") or record.get("seconds")
            if full_seconds is not None and "tool_seconds" in session:
                wall = wall - session["tool_seconds"] + full_seconds
        if cost is None and model.startswith("codex:"):
            cost = codex_usd(model, session.get("usage"))
        if cost is None:
            usd = None
        elif usd is not None:
            usd += cost
        seconds += wall
    return usd, seconds


def run_points(path: Path, split: str, current: set[str], size: int) -> list[dict]:
    summary, manifest = read_object(path, "summary.json"), read_object(path, "manifest.json")
    if manifest.get("split") != split:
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
                "complete": len(binders) >= size,
                "dataset": manifest.get("dataset"),
                "score": head["score"],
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
    points = regrades_resolved([point for path in folders for point in run_points(path, split, current, len(dirs))])
    arms: dict[str, dict] = {}
    for point in points:
        arm = arms.setdefault(
            point["key"],
            {key: point[key] for key in ("key", "label", "harness", "kind", "version", "model")} | {"runs": []},
        )
        arm["runs"].append(
            {key: point[key] for key in ("run", "binders", "complete", "dataset", "severity_matched", *METRICS)}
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
    return {
        "split": split,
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

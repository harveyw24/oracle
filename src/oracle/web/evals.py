"""The Evaluations page: headline metrics per agent version and native baseline on the frozen benchmark.

Runs on retired binders are archived, not deleted. Several runs of one arm average into one point, so each version
has one number per metric.
"""

import json
from datetime import datetime
from functools import cache
from hashlib import sha256
from pathlib import Path
from stat import S_ISDIR

from oracle.agents import AGENTS, PRODUCTION, PROMOTED, parse_spec
from oracle.calibrate import extraction_record, f_beta, headline, load_adjudications
from oracle.calibration_grading import answer_key
from oracle.extract import VARIANTS
from oracle.extraction_quality import CACHE as EXTRACT_CACHE
from oracle.llm import codex_usd
from oracle.synth import freeze
from oracle.synth.dataset import Truth, binder_dirs, load_truth, load_world, truth_path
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
    "tokens_per_binder",
    "cache_read_tokens_per_binder",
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


def binder_totals(model: str, manifest: dict, binder: str, split: str, session: dict) -> tuple[float | None, float]:
    """Agent cost and latency count a full extraction even when the session read it from the cache. With no known
    full price the cost is unknown, since a partly cached session paid only part of it."""
    parsed = parse_spec(model, manifest.get("agents", {}).get(model), stored=True)
    backend = parsed[1].partition("@")[0] if parsed else None
    cost, wall = session.get("cost_usd"), session.get("wall_seconds") or 0
    if backend:
        path = extraction_record(split, binder, backend, parsed[0].extraction)
        record = read_object(path.parent, path.name)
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


def session_tokens(session: dict) -> tuple[int, int] | None:
    """(input plus output tokens, cache-read tokens) of what the session itself read and wrote, or None when the session
    recorded no usage. Cache reads are counted apart. An Oracle agent session omits its extraction calls, whose
    tokens are not recorded."""
    usage = session.get("usage")
    if isinstance(usage, dict) and "input_tokens" in usage:
        cached = usage.get("cached_input_tokens") or 0
        return usage["input_tokens"] - cached + (usage.get("output_tokens") or 0), cached
    per_model = session.get("model_usage")
    if isinstance(per_model, dict) and per_model:
        rows = [row for row in per_model.values() if isinstance(row, dict)]
        fresh = sum((row.get("inputTokens") or 0) + (row.get("cacheCreationInputTokens") or 0) for row in rows)
        return fresh + sum(row.get("outputTokens") or 0 for row in rows), sum(
            row.get("cacheReadInputTokens") or 0 for row in rows
        )
    return None


def mean_tokens(sessions: dict[str, dict], binders: list[str]) -> tuple[float | None, float | None]:
    counted = [session_tokens(sessions[b]) for b in binders]
    if not counted or None in counted:
        return None, None
    return round(sum(c[0] for c in counted) / len(counted)), round(sum(c[1] for c in counted) / len(counted))


def sum_totals(rows: list[tuple[float | None, float]]) -> tuple[float | None, float]:
    costs = [cost for cost, _ in rows]
    return (None if None in costs else sum(costs)), sum(wall for _, wall in rows)


def session_totals(arm: Path, model: str, manifest: dict, binders: list[str], split: str) -> tuple[float | None, float]:
    return sum_totals(
        [binder_totals(model, manifest, b, split, read_object(arm, f"{b}.session.json")) for b in binders]
    )


def read_sessions(arm: Path, binders: list[str]) -> tuple[str, dict[str, dict]] | None:
    digest = sha256()
    sessions = {}
    for binder in sorted(binders):
        path = child(arm, f"{binder}.session.json")
        if path is None:
            return None
        try:
            payload = path.read_bytes()
            session = json.loads(payload)
        except OSError, ValueError:
            return None
        if not isinstance(session, dict):
            return None
        digest.update(payload)
        sessions[binder] = session
    return digest.hexdigest(), sessions


def binder_score(truth: Truth, session: dict, judgment: dict, model: str, binder: str, reviewed: dict) -> float | None:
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


def run_cases(
    arm: Path,
    model: str,
    report: dict,
    sessions: dict[str, dict],
    totals: list[tuple[float | None, float]],
    truths: dict[str, Truth],
    reviewed: dict,
) -> list[dict]:
    cases = []
    for binder, (usd, seconds) in zip(report["binders"], totals, strict=True):
        row = report.get("per_binder", {}).get(binder, {})
        judgment = read_object(arm, f"{binder}.judge.json")
        score = (
            binder_score(truths[binder], sessions[binder], judgment, model, binder, reviewed)
            if binder in truths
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


@cache
def current_key(binder_dir: Path, truth_hash: str) -> dict:
    return json.loads(json.dumps(answer_key(load_truth(binder_dir), load_world(binder_dir))))


@cache
def current_documents(binder_dir: Path, signature: tuple) -> dict[str, str]:
    return {
        file.relative_to(binder_dir).as_posix(): sha256(file.read_bytes()).hexdigest()
        for file in sorted((binder_dir / "binder").rglob("*.pdf"))
    }


def document_signature(binder_dir: Path) -> tuple:
    return tuple(
        (f.name, s.st_size, s.st_mtime_ns) for f in sorted((binder_dir / "binder").rglob("*.pdf")) if (s := f.stat())
    )


def graded_on_other_keys(
    manifest: dict, run: Path, dirs: dict[str, Path], hashes: dict[str, str], documents: dict[str, dict[str, str]]
) -> bool:
    """A run graded on documents or expected findings that differ from the current build of a binder that kept its name.

    The answer key a run was graded on is saved with it, so a regenerated truth.json whose derived key and documents
    are unchanged (a fact-model field added, say) still counts. Without a saved key the truth.json hash decides.
    """
    for name, files in manifest.get("binders", {}).items():
        if name not in dirs:
            continue
        recorded = {k: v for k, v in files.items() if k != "truth.json"}
        if recorded and recorded != documents[name]:
            return True
        if files.get("truth.json") in (None, hashes[name]):
            continue
        saved = read_object(run / "answer-keys", f"{name}.json")
        if not saved or saved != current_key(dirs[name], hashes[name]):
            return True
    return False


def finished(arm: Path, binders: list[str]) -> str | None:
    times = [p.stat().st_mtime for b in binders if (p := arm / f"{b}.session.json").exists()]
    return datetime.fromtimestamp(max(times)).isoformat(timespec="minutes") if times else None


def run_points(
    path: Path,
    split: str,
    current: set[str],
    truths: dict[str, Truth],
    reviewed: dict,
    manifest: dict,
    rescore: bool = True,
) -> list[dict]:
    if manifest.get("split") != split:
        return []
    summary = read_object(path, "summary.json")
    points = []
    for model, report in summary.get("models", {}).items():
        head, binders = report.get("headline", {}), report.get("binders", [])
        arm = child(path, model)
        if not binders or head.get("score") is None or arm is None or is_legacy(split, set(binders), current):
            continue
        identity = arm_identity(model, manifest)
        if identity["kind"] == "plugin":
            continue
        saved = read_sessions(arm, binders)
        if saved is None:
            continue
        digest, sessions = saved
        totals = [binder_totals(model, manifest, b, split, sessions[b]) for b in binders]
        usd, seconds = sum_totals(totals)
        tokens, cache_reads = mean_tokens(sessions, binders)
        key, label, harness = arm_key(model, identity)
        found, expected, false_positives = head.get("found"), head.get("expected"), head.get("false_positives") or 0
        points.append(
            {
                "run": path.name,
                "finished": finished(arm, binders),
                "judge": summary.get("judge", manifest.get("judge")),
                "sessions": digest,
                "model": model,
                "key": key,
                "label": label,
                "harness": harness,
                "kind": identity["kind"],
                "version": identity["version"],
                "binders": len(binders),
                "complete": len(binders) >= len(truths),
                "cases": run_cases(arm, model, report, sessions, totals, truths if rescore else {}, reviewed),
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
                "tokens_per_binder": tokens,
                "cache_read_tokens_per_binder": cache_reads,
            }
        )
    return points


JUDGE_RANK = ("opus", "sonnet")
EARLIER_BUILDS = {"80d222d473a1": "v4.1", "163187a4eb56": "v4 spot test", "ddcf0f24a10a": "first v4 build"}
CHARTED_BUILDS = {"80d222d473a1"}
CHART_FOOTNOTE = "measured on an earlier build of dataset v4 (v4.1: same expected issues, six generator fixes since)"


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
    truths = {path.name: load_truth(path) for path in dirs}
    hashes = {path.name: sha256(truth_path(path).read_bytes()).hexdigest() for path in dirs}
    dirs = {path.name: path for path in dirs}
    current = current_binders(data_root) or set()
    folders = []
    for path in root.glob("*"):
        try:
            info = path.stat(follow_symlinks=False)
        except FileNotFoundError:
            continue
        if S_ISDIR(info.st_mode):
            folders.append((info.st_mtime, path))
    reviewed = load_adjudications()
    documents = {name: current_documents(path, document_signature(path)) for name, path in dirs.items()}
    manifests = {path: read_object(path, "manifest.json") for _, path in folders}
    stale = {
        path
        for path, manifest in manifests.items()
        if manifest.get("split") == split and graded_on_other_keys(manifest, path, dirs, hashes, documents)
    }
    points = regrades_resolved(
        [
            point
            for _, path in sorted(folders)
            if path not in stale
            for point in run_points(path, split, current, truths, reviewed, manifests[path])
        ]
    )
    arms = group_arms(points)
    ranked = rank_arms(arms)
    baseline = arms.get(BASELINE)
    earlier = earlier_builds(
        [
            (path, manifests[path], run_points(path, split, current, truths, reviewed, manifests[path], rescore=False))
            for _, path in sorted(folders)
            if path in stale
        ]
    )
    return {
        "split": split,
        "earlier_build_runs": len(stale),
        "binders": len(truths),
        "expected": sum(len(truth.expected) for truth in truths.values()),
        "dataset": freeze.dataset(data_root),
        "baseline": {"key": BASELINE, "label": baseline["label"], "metrics": baseline["metrics"]} if baseline else None,
        "arms": ranked,
        "versions": [version_card(name, arms) for name in AGENTS],
        "earlier_builds": earlier,
    }


def group_arms(points: list[dict]) -> dict[str, dict]:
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
                    "finished",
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
    return arms


def rank_arms(arms: dict[str, dict]) -> list[dict]:
    order = list(AGENTS)
    return sorted(
        arms.values(),
        key=lambda a: (a["kind"] != "agent", order.index(a["version"]) if a["version"] in order else 99, a["label"]),
    )


def earlier_builds(stale: list[tuple[Path, dict, list[dict]]]) -> list[dict]:
    """Runs graded on an earlier build of the dataset, grouped by build and kept apart from the current arms."""
    builds: dict[str, list[dict]] = {}
    for _, manifest, points in stale:
        if points:
            builds.setdefault((manifest.get("dataset") or {}).get("fingerprint") or "unknown", []).extend(points)
    groups = []
    for fingerprint, points in sorted(builds.items(), key=lambda item: (item[0] not in EARLIER_BUILDS, item[0])):
        dataset = (points[0].get("dataset") or {}).get("name")
        alias = EARLIER_BUILDS.get(fingerprint, fingerprint[:12])
        arms = group_arms(regrades_resolved(points))
        if not any(arm["kind"] == "agent" for arm in arms.values()):
            continue
        groups.append(
            {
                "fingerprint": fingerprint,
                "build": alias,
                "label": f"Earlier build of dataset {dataset} ({alias})" if dataset else f"Earlier build ({alias})",
                "charted": fingerprint in CHARTED_BUILDS,
                "footnote": CHART_FOOTNOTE if fingerprint in CHARTED_BUILDS else None,
                "arms": rank_arms(arms),
                "versions": [
                    {"name": name, "metrics": arm["metrics"], "runs": len(arm["runs"])}
                    for name in AGENTS
                    if (arm := max(version_arms(name, arms), key=lambda a: len(a["runs"]), default=None))
                ],
            }
        )
    return groups


def version_arms(name: str, arms: dict) -> list[dict]:
    return [arm for key, arm in arms.items() if arm["version"] == name and key.split("@")[0] == f"{name}:{BASELINE}"]


def version_card(name: str, arms: dict) -> dict:
    version = AGENTS[name]
    measured = max(version_arms(name, arms), key=lambda arm: len(arm["runs"]), default=None)
    return {
        "name": name,
        "title": version.title,
        "parent": version.parent,
        "production": name == PRODUCTION,
        "promoted": name in PROMOTED,
        "headline": version.changes[0],
        "changes": list(version.changes),
        "tools": len(version.tools),
        "workflows": list(version.skills),
        "world_model": version.world_model,
        "verify": version.verify,
        "cite": version.cite,
        "metrics": measured["metrics"] if measured else None,
        "runs": len(measured["runs"]) if measured else 0,
    }

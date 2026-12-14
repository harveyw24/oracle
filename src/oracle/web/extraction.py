"""Extraction quality runs saved by `python -m oracle.diagnose quality`, newest first."""

import json
from pathlib import Path

from oracle.agents import AGENTS, PRODUCTION
from oracle.definitions import CHECKS
from oracle.web.extraction_history import HISTORY
from oracle.web.extraction_walkthrough import FIXTURE

FOLDER = "extraction-quality"


def quality_runs(runs_root: Path) -> list[dict]:
    files = sorted((runs_root / FOLDER).glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"label": path.stem, **json.loads(path.read_text())} for path in files]


HAIKU = "claude:claude-haiku-5-5"
MEASURES = ("classification_accuracy", "field_accuracy")


def comparable(a: dict, b: dict) -> bool:
    keys = ("data", "split", "extraction_model", "binders")
    return all(a.get(key) == b.get(key) for key in keys)


def measurement(run: dict) -> dict:
    impact = run.get("findings_impact")
    return {
        "run": run["label"],
        "data": run["data"],
        "binders": run["binders"],
        "fresh": run["fresh"],
        "docs": run["overall"]["docs"],
        "classification_accuracy": run["overall"]["classification_accuracy"],
        "field_accuracy": run["overall"]["field_accuracy"],
        "null_on_required": run["overall"]["null_on_required"],
        "findings_added": impact["binder_added"] if impact else None,
        "findings_removed": impact["binder_removed"] if impact else None,
        "findings_documents": impact["documents_changing_findings"] if impact else None,
        "usd": run["cost"]["usd"] if run.get("cost") else None,
    }


def story(runs_root: Path) -> dict:
    """The extraction versions in order, each with the saved quality run that measured it (a fresh Haiku run when
    there is one) and its change against the previous measured version read on the same binders."""
    runs = [run for run in quality_runs(runs_root) if run["extraction_model"] == HAIKU]
    users: dict[str, list[str]] = {}
    for agent in AGENTS.values():
        users.setdefault(agent.extraction, []).append(agent.name)
    versions, previous = [], None
    for entry in HISTORY:
        candidates = sorted((r for r in runs if r["variant"] == entry["id"]), key=lambda r: (r["fresh"], r["created"]))
        measured = measurement(candidates[-1]) if candidates else None
        against = previous if measured and previous and comparable(candidates[-1], previous["raw"]) else None
        versions.append(
            {
                **entry,
                "agents": users.get(entry["id"], []),
                "production": AGENTS[PRODUCTION].extraction == entry["id"],
                "measured": measured,
                "change": {m: measured[m] - against["measured"][m] for m in MEASURES} if against else None,
                "change_from": against["id"] if against else None,
            }
        )
        if measured:
            previous = {"id": entry["id"], "measured": measured, "raw": candidates[-1]}
    arms = [
        {**measurement(r), "variant": r["variant"], "model": r["extraction_model"], "cost": r["cost"]}
        for r in quality_runs(runs_root)
        if (r["variant"] == "v4" or r["variant"].startswith("v5")) and r["fresh"]
    ]
    order = ["v4", "v5", "v5-medium", "v5-firstpage", "v5-batch"]
    arms.sort(key=lambda a: (order.index(a["variant"]) if a["variant"] in order else 99, "sonnet" in a["model"]))
    return {"versions": versions, "arms": arms, "walkthrough": walkthrough()}


def walkthrough() -> dict:
    example = json.loads(FIXTURE.read_text())
    check = CHECKS[example["check"]["id"]]
    soon = CHECKS[example["check"]["soon_id"]]
    return {
        **example,
        "check": {**example["check"], "tier": check.tier.name, "title": check.title, "soon_tier": soon.tier.name},
    }

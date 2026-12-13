"""The requirement catalog as served: role slots, study groups and each requirement's payload for a profile.

The requirements themselves are defined in `oracle.definitions`.
"""

from dataclasses import dataclass

from oracle.definitions import (
    CV_MONTHS,
    GCP_MONTHS,
    LAB_DIRECTOR,
    PI,
    REGULATORY_COORDINATOR,
    REQUIREMENTS,
    SUB,
    WARNING_DAYS,
    Requirement,
)
from oracle.documents import Role
from oracle.graph.citations import citation_payload
from oracle.graph.profiles import PROFILES, ProfileId

SLOT_GROUPS = ("Credentials", "Training", "Delegation", "Signatures")
STUDY_GROUPS = ("IRB and protocol", "Consent", "FDA forms", "Delegation log", "Labs", "Equipment")


@dataclass(frozen=True)
class Slot:
    id: str
    label: str
    minimum: int
    maximum: int | None
    on_1572: str
    tasks: str
    generated: bool = True
    note: str = ""


SLOTS = (
    Slot(PI, "Principal Investigator", 1, 1, "Section 1, signs", "Any task, including D and E"),
    Slot(SUB, "Sub-investigator", 0, None, "Section 6", "Any task, including D and E"),
    Slot(Role.COORDINATOR.value, "Study coordinator", 0, None, "No", "Any task except D and E"),
    Slot(Role.NURSE.value, "Research nurse", 0, None, "No", "Any task except D and E"),
    Slot(Role.PHARMACIST.value, "Pharmacist / IP manager", 0, None, "No", "Any task except D and E"),
    Slot(Role.LAB_TECHNICIAN.value, "Lab technician", 0, None, "No", "Any task except D and E"),
    Slot(
        LAB_DIRECTOR,
        "Lab director",
        0,
        None,
        "Lab named in Section 4",
        "No delegated tasks",
        False,
        "Signs the CLIA or CAP certificate. May be external to the site.",
    ),
    Slot(
        REGULATORY_COORDINATOR,
        "Regulatory coordinator",
        0,
        None,
        "No",
        "Any task except D and E",
        False,
        "Maintains the regulatory binder.",
    ),
)


def payload(entry: Requirement, profile: ProfileId) -> dict:
    return {
        "id": entry.id,
        "group": entry.group,
        "applies_to": entry.applies_to if isinstance(entry.applies_to, str) else list(entry.applies_to),
        "statement": entry.statement,
        "condition": entry.condition,
        "evidence": list(entry.evidence),
        "gate": entry.gate,
        "window_text": entry.window.text,
        "window": entry.window.spec,
        "tier": entry.tier.name,
        "checks": list(entry.check_ids),
        "source": citation_payload(entry.id),
        "fm": [f"FM {n}" for n in entry.fm],
        "status": entry.status,
        "applicable": PROFILES[profile].under_ind or not entry.ind_only,
        "ind_only": entry.ind_only,
        "cites": entry.cites,
    }


def catalog(profile: ProfileId) -> dict:
    items = [payload(entry, profile) for entry in REQUIREMENTS]
    live = [i for i in items if i["applicable"]]
    return {
        "profile": profile.value,
        "slots": [
            {
                "id": s.id,
                "label": s.label,
                "minimum": s.minimum,
                "maximum": s.maximum,
                "cardinality": "exactly 1" if s.maximum == 1 else f"{s.minimum}..n",
                "on_1572": s.on_1572,
                "tasks": s.tasks,
                "generated": s.generated,
                "note": s.note,
            }
            for s in SLOTS
        ],
        "slot_groups": list(SLOT_GROUPS),
        "study_groups": list(STUDY_GROUPS),
        "requirements": items,
        "counts": {
            "checked": sum(i["status"] == "checked" for i in live),
            "planned": sum(i["status"] == "planned" for i in live),
            "checks": sum(len(i["checks"]) for i in live),
        },
        "defaults": {"warning_days": WARNING_DAYS, "cv_max_age_months": CV_MONTHS, "gcp_validity_months": GCP_MONTHS},
    }


def assignment(graph: dict) -> dict:
    """Fill the role slots and study-level board with one binder's people and per-requirement status."""
    profile = ProfileId(graph["profile"] or ProfileId.US_IND.value)
    items = catalog(profile)
    nodes = {n["id"]: n for n in graph["nodes"]}
    verdicts: dict[tuple[str, str], list[dict]] = {}
    satisfied: set[tuple[str, str]] = set()
    for edge in graph["edges"]:
        if edge["rel"] not in {"violated_by", "satisfied_for"} or not edge["source"].startswith("req:"):
            continue
        check, target = edge["source"].removeprefix("req:"), edge["target"]
        if edge["rel"] == "satisfied_for":
            satisfied.add((check, target))
        else:
            tier = nodes[edge["source"]]["attrs"]["tier"]
            verdicts.setdefault((check, target), []).append(
                {
                    "check": check,
                    "tier": tier,
                    "message": edge["attrs"].get("message", ""),
                    "subject": nodes[target]["label"],
                }
            )

    def line(item: dict, targets: list[str]) -> dict:
        findings = [f for c in item["checks"] for t in targets for f in verdicts.get((c, t), [])]
        ok = sum(any((c, t) in satisfied for c in item["checks"]) for t in targets)
        if not item["applicable"]:
            verdict = "not_applicable"
        elif item["status"] == "planned":
            verdict = "planned"
        elif findings:
            verdict = "violated"
        elif ok:
            verdict = "satisfied"
        else:
            verdict = "not_applicable"
        return {"id": item["id"], "verdict": verdict, "findings": findings, "satisfied": ok}

    people: dict[str, list[dict]] = {}
    for node in nodes.values():
        if node["class"] == "Person":
            for role in node["attrs"].get("roles") or [node["attrs"].get("role")]:
                people.setdefault(role, []).append(node)
    slots = []
    for slot in items["slots"]:
        members = sorted(people.get(slot["id"], []), key=lambda p: p["label"])
        over = slot["maximum"] is not None and len(members) > slot["maximum"]
        slots.append(
            {
                **slot,
                "state": "empty" if len(members) < slot["minimum"] else "extra" if over else "ok",
                "people": [
                    {
                        "id": p["id"],
                        "name": p["label"],
                        "lines": [
                            line(i, [p["id"]])
                            for i in items["requirements"]
                            if isinstance(i["applies_to"], list)
                            and (slot["id"] in i["applies_to"] or any((c, p["id"]) in verdicts for c in i["checks"]))
                        ],
                    }
                    for p in members
                ],
            }
        )
    study_nodes = [n["id"] for n in nodes.values() if n["class"] in {"Study", "Lab", "Asset", "Irb"}]
    study = [line(i, study_nodes) for i in items["requirements"] if isinstance(i["applies_to"], str)]
    return {"catalog": items["requirements"], "slots": slots, "study": study, "counts": items["counts"]}

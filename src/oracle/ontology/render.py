"""Render the ontology as compact plain text for an agent's system prompt.

Entities, relations, events and the delegation and training requirements come from ontology/oracle.yaml.
Role slots and every other requirement come from the catalog, so the text covers the whole catalog.
"""

import yaml

from oracle.definitions import DELEGATED, INVESTIGATORS, MUST_EXIST, NON_INVESTIGATORS, REQUIREMENTS, Requirement
from oracle.documents import INVESTIGATOR_ROLES
from oracle.findings import CHECKS
from oracle.graph.catalog_requirements import SLOTS
from oracle.ontology import SCHEMA

AUDIENCES = {
    "delegated_staff": "all delegated staff",
    "non_investigators": "non-investigators",
    "study": "study",
}


def schema() -> dict:
    return yaml.safe_load(SCHEMA.read_text())


def audience(applies_to: tuple[str, ...] | str) -> str:
    if isinstance(applies_to, str):
        return applies_to
    if set(applies_to) == set(DELEGATED):
        return "all delegated staff"
    if set(applies_to) == set(INVESTIGATORS):
        return "investigators"
    if set(applies_to) == set(NON_INVESTIGATORS):
        return "non-investigators"
    return ", ".join(applies_to)


def tier(checks: list[str] | tuple[str, ...], planned: str = "planned") -> str:
    return f"P{min(CHECKS[c].tier for c in checks)}" if checks else planned


def entry_line(entry: Requirement) -> str:
    parts = [f"{entry.id} [{audience(entry.applies_to)}] {entry.statement}."]
    if entry.window.text != MUST_EXIST.text:
        parts.append(f"Window: {entry.window.text}.")
    if entry.condition:
        parts.append(f"If: {entry.condition}.")
    parts.append(tier(entry.check_ids) if entry.checks else f"planned {entry.tier.name}")
    return " ".join(parts)


def slice_line(rid: str, value: dict) -> str:
    note = value["annotations"]
    checks = [c.strip() for c in note["checks"].split(",")]
    parts = [f"{rid} [{AUDIENCES[note['applies_to']]}] {value['description']}."]
    if note["window"] != "must exist":
        parts.append(f"Window: {note['window']}.")
    if "condition" in note:
        parts.append(f"If: {note['condition']}.")
    parts.append(tier(checks))
    return " ".join(parts)


def relation_line(name: str, slot: dict) -> str:
    many = "*" if slot.get("multivalued") else ""
    return f"{name}: {slot['domain']} -> {slot['range']}{many}"


def event_line(name: str, cls: dict) -> str:
    fields = ", ".join(a for a in cls["attributes"])
    return f"{name}({fields}, occurred_on): {cls['description']}"


def render() -> str:
    onto = schema()
    classes, slots, enums = onto["classes"], onto["slots"], onto["enums"]
    lines = [
        "WORLD MODEL. Terms used by the checks. A check finding names its rule id.",
        "",
        "Entities: Person(name, roles); RoleSlot; Study(protocol_number, under_ind, site); "
        "ProtocolVersion(version, version_date); Task(code); "
        "DelegationEntry(name, role, tasks, start_date, end_date, pi_authorized_on); "
        "TrainingRecord(name, protocol_version, training_date).",
        "Relations: " + "; ".join(relation_line(n, s) for n, s in slots.items()) + ".",
        "",
        "Role slots (people: count; 1572; tasks):",
    ]
    for slot in SLOTS:
        count = "1" if slot.maximum == 1 else f"{slot.minimum}+"
        lines.append(f"- {slot.id} ({slot.label}): {count}; 1572 {slot.on_1572}; {slot.tasks}")
    lines.append(f"Investigator roles: {', '.join(sorted(r.value for r in INVESTIGATOR_ROLES))}.")
    tasks = enums["TaskCode"]["permissible_values"]
    lines.append("Tasks: " + "; ".join(f"{code} {v['description']}" for code, v in tasks.items()) + ".")
    lines += ["", "Dated events (the dates the rules compare):"]
    lines += [f"- {event_line(n, c)}" for n, c in classes.items() if c.get("is_a") == "Event" and "attributes" in c]
    lines += ["", "Delegation and training requirements and their time windows:"]
    slice_ids = set(enums["RequirementId"]["permissible_values"])
    lines += [f"- {slice_line(r, v)}" for r, v in enums["RequirementId"]["permissible_values"].items()]
    lines += [
        "",
        "Other requirements (P0 regulatory gate, P1 activation gate, P2 fix before first participant, P3 warning):",
    ]
    rest = [entry for entry in REQUIREMENTS if entry.id not in slice_ids]
    for group in dict.fromkeys(entry.group for entry in rest):
        lines.append(f"{group}:")
        lines += [f"- {entry_line(entry)}" for entry in rest if entry.group == group]
    return "\n".join(lines)


def tokens(text: str) -> int:
    return round(len(text) / 4)


if __name__ == "__main__":
    text = render()
    print(text)
    print(f"\n[{len(text)} chars, about {tokens(text)} tokens]")

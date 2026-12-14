"""Render the world model as compact plain text for an agent's system prompt.

Everything comes from code: classes, relations, date rules, duties and sponsor overrides from `graph/concepts.py`,
tiers, requirements and checks from `definitions.py`, role slots from the requirement catalog, and which checks read
which relation from the rules themselves.
"""

from collections import defaultdict
from pathlib import Path

from oracle.definitions import CHECKS, DELEGATED, INVESTIGATORS, MUST_EXIST, NON_INVESTIGATORS, REQUIREMENTS, Tier
from oracle.documents import INVESTIGATOR_TASKS, TASKS
from oracle.graph.catalog_requirements import SLOTS
from oracle.graph.concepts import CLASSES, DUTIES, KIND_CONCEPTS, LABELS, RELATIONS, SPONSOR_OVERRIDES, TEMPORAL
from oracle.graph.ontology import clause_matches
from oracle.graph.requirements import RULES

LEGACY = Path(__file__).with_name("world-model-v2.txt")
META = {"asserted_by", "constrains", "violated_by", "satisfied_for"}
TIERS = {
    Tier.P0: ("Legally barred from activation", ("irb.approval_missing", "form1572.unsigned")),
    Tier.P1: ("The sponsor or IRB would hold activation", ("license.expired", "delegation.task_outside_role")),
    Tier.P2: ("Fix before the first participant", ("training.after_delegation_start", "lab.normal_ranges_missing")),
    Tier.P3: ("Monitor or fix soon, e.g. an expiry during the study", ("license.expiring_soon",)),
}
PARTY_SCOPE = {"Irb": "IRB", "Lab": "Lab", "Fda": "1572"}


def kind_checks() -> dict[str, set[str]]:
    """Record kind to the checks whose rules read it."""
    reads: dict[str, set[str]] = defaultdict(set)
    for rule in RULES:
        for match in clause_matches(rule.clauses):
            reads[match.kind].add(rule.check)
    return reads


def concept_checks() -> dict[str, list[str]]:
    """Class or relation to the checks that read a record projected onto it."""
    found: dict[str, set[str]] = defaultdict(set)
    for kind, checks in kind_checks().items():
        for concept in KIND_CONCEPTS.get(kind, ()):
            found[concept] |= checks
    found["sets_policy"] |= {check for override in SPONSOR_OVERRIDES for check in override.checks}
    return {concept: sorted(checks) for concept, checks in found.items()}


def audience(applies_to: tuple[str, ...] | str) -> str:
    if isinstance(applies_to, str):
        return applies_to
    for name, group in (("delegated staff", DELEGATED), ("investigators", INVESTIGATORS)):
        if set(applies_to) == set(group):
            return name
    if set(applies_to) == set(NON_INVESTIGATORS):
        return "non-investigators"
    return ", ".join(applies_to)


def label(name: str) -> str:
    return LABELS.get(name, name)


def header() -> list[str]:
    return [
        "WORLD MODEL",
        "What the rule engine knows and checks over the facts extracted from this binder, generated from the code "
        "the checks run on.",
        f"- Closed for its {len(CHECKS)} checks, open for everything else. A check finding is likely real unless an "
        "extracted input is wrong.",
        "- Silence is not a clean binder: the checks do not cover every requirement, and a check whose input was "
        "not extracted did not run.",
        "- A wrong fact propagates to every check that reads it. inspect_entity shows those paths; get_facts and "
        "read_document show the source.",
    ]


def tiers() -> list[str]:
    lines = ["", "TIERS (for check findings and for your own issues)"]
    for tier, (meaning, examples) in TIERS.items():
        shown = "; ".join(f"{CHECKS[c].title} ({c})" for c in examples)
        lines.append(f"- {tier.name} {meaning}. E.g. {shown}.")
    return lines


def edges() -> list[str]:
    reads = concept_checks()
    lines = ["", "ENTITIES AND RELATIONS (Source -relation-> Target [attributes] {checks that read it})"]
    lines.append("Classes: " + "; ".join(label(n) for n in CLASSES if n != "Requirement") + ".")
    for name, relation in RELATIONS.items():
        if name in META:
            continue
        by_source: dict[str, list[str]] = defaultdict(list)
        for source, target in relation.pairs:
            by_source[source].append(label(target))
        attrs = f" [{', '.join(relation.attrs)}]" if relation.attrs else ""
        checks = f" {{{', '.join(reads[name])}}}" if reads.get(name) else ""
        for source, targets in by_source.items():
            lines.append(f"- {label(source)} -{name}-> {' | '.join(targets)}{attrs}{checks}")
    lines.append("Each entity is asserted_by the documents that state it.")
    lines.append("Date rules (activation = planned activation date; warning = activation + warning days):")
    lines += [f"- {t.left} {t.op} {t.right} {{{', '.join(t.checks)}}}" for t in TEMPORAL]
    return lines


def roles() -> list[str]:
    lines = ["", "ROLES AND DUTIES"]
    slots = {slot.id: slot for slot in SLOTS}
    for duty in DUTIES:
        if slot := slots.get(duty.role):
            count = "1" if slot.maximum == 1 else f"{slot.minimum}+"
            scope = f"site, {count}; 1572: {slot.on_1572}; tasks: {slot.tasks}"
            applies = [r for r in REQUIREMENTS if not isinstance(r.applies_to, str) and duty.role in r.applies_to]
        else:
            scope = label(duty.party)
            applies = [r for r in REQUIREMENTS if r.applies_to == PARTY_SCOPE.get(duty.party)]
        areas = ", ".join(dict.fromkeys(r.group for r in applies))
        lines.append(f"- {duty.role} ({scope}): {duty.duties}." + (f" Checked under: {areas}." if areas else ""))
    reserved = ", ".join(sorted(INVESTIGATOR_TASKS))
    lines.append(f"Tasks ({reserved} investigator-only): " + "; ".join(f"{c} {t}" for c, t in TASKS.items()) + ".")
    return lines


def precedence() -> list[str]:
    lines = ["", "SPONSOR PRECEDENCE (sponsor rules filed in the binder override these defaults)"]
    for o in SPONSOR_OVERRIDES:
        checks = ", ".join(o.checks)
        lines.append(f"- {o.parameter}: default {o.default}; set by {o.document.value}; {o.conflict} {{{checks}}}")
    return lines


def check_index() -> list[str]:
    lines = ["", "CHECKS BY AREA (get_requirements gives statement, window and condition for any id)"]
    for group in dict.fromkeys(r.group for r in REQUIREMENTS):
        ids = [c for r in REQUIREMENTS if r.group == group for c in r.check_ids]
        lines.append(f"- {group}: {', '.join(ids)}")
    return lines


def check_catalog() -> list[str]:
    lines = ["", "CHECK CATALOG (requirement [who] statement. Window. If. Then each check: id tier title)"]
    for group in dict.fromkeys(r.group for r in REQUIREMENTS):
        lines.append(f"{group}:")
        for r in (r for r in REQUIREMENTS if r.group == group):
            parts = [f"- {r.id} [{audience(r.applies_to)}] {r.statement}."]
            if r.window.text != MUST_EXIST.text:
                parts.append(f"Window: {r.window.text}.")
            if r.condition:
                parts.append(f"If: {r.condition}.")
            parts.append("; ".join(f"{c.id} {c.tier.name} {c.title}" for c in r.checks))
            lines.append(" ".join(parts))
    return lines


def render(*, catalog: bool | None = None) -> str:
    """The world model text. catalog=None is the frozen text agent versions before v6.1 ran with."""
    if catalog is None:
        return LEGACY.read_text().rstrip("\n")
    sections = header() + tiers() + edges() + roles() + precedence() + check_index()
    return "\n".join(sections + (check_catalog() if catalog else []))


def tokens(text: str) -> int:
    return round(len(text) / 4)


if __name__ == "__main__":
    for flag in (False, True):
        text = render(catalog=flag)
        print(text, f"\n[catalog={flag}: {len(text.split())} words, about {tokens(text)} tokens]\n")

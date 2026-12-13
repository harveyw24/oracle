import json
import types
from enum import Enum
from pathlib import Path
from typing import Literal, Union, get_args, get_origin

import pytest

from oracle import documents
from oracle.definitions import REQUIREMENTS
from oracle.documents import TASKS
from oracle.findings import CHECKS
from oracle.graph.catalog_requirements import SLOTS
from oracle.ontology import MODELS, generate_models, models
from oracle.ontology.render import render, schema, tokens

DATA = Path(__file__).parents[1] / "data"
SLICE = {
    "Address": "Address",
    "NamedSite": "NamedSite",
    "DelegationEntry": "DelegationEntry",
    "DelegationLog": "DelegationLog",
    "TrainingRecord": "TrainingEntry",
    "TrainingLog": "TrainingLog",
}


def shape(annotation, names: dict[str, str]):
    """Reduce a field annotation to what the extractor sees, so generated and hand-written models compare."""
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        parts = sorted((shape(a, names) for a in get_args(annotation) if a is not type(None)), key=str)
        return parts[0] if len(parts) == 1 else tuple(parts)
    if origin is list:
        return ("list", shape(get_args(annotation)[0], names))
    if origin is Literal:
        return ("literal", tuple(getattr(v, "value", v) for v in get_args(annotation)))
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return ("enum", tuple(m.value for m in annotation))
    if isinstance(annotation, type) and hasattr(annotation, "model_fields"):
        return ("model", names.get(annotation.__name__, annotation.__name__))
    return annotation


def test_generated_models_are_current():
    assert MODELS.read_text() == generate_models()


@pytest.mark.parametrize("generated_name,existing_name", SLICE.items())
def test_generated_model_matches_documents_field_for_field(generated_name, existing_name):
    generated, existing = getattr(models, generated_name), getattr(documents, existing_name)
    assert list(generated.model_fields) == list(existing.model_fields)
    names = {g: e for g, e in SLICE.items()}
    for field, old in existing.model_fields.items():
        new = generated.model_fields[field]
        assert shape(new.annotation, names) == shape(old.annotation, names), field
        assert new.description == old.description, field
        if field != "doc_type":
            assert new.is_required() == old.is_required(), field
        else:
            assert new.default == getattr(old.default, "value", old.default)


def collections_empty(value):
    if isinstance(value, dict):
        return {k: collections_empty(v) for k, v in value.items()}
    if isinstance(value, list):
        return [collections_empty(v) for v in value]
    return value


def test_generated_models_parse_every_truth_log_like_documents():
    seen = 0
    for split in ("dev", "hard"):
        for truth_file in sorted((DATA / split).glob("*/truth.json")):
            for doc in json.loads(truth_file.read_text())["documents"]:
                facts = doc["facts"]
                kind = {"delegation_log": "DelegationLog", "training_log": "TrainingLog"}.get(facts["doc_type"])
                if kind is None:
                    continue
                old = getattr(documents, SLICE[kind]).model_validate(facts).model_dump(mode="json")
                new = getattr(models, kind).model_validate(facts).model_dump(mode="json")
                assert collections_empty(new) == collections_empty(old)
                seen += 1
    assert seen > 10


def test_defaults_differ_only_for_empty_lists():
    old, new = documents.DelegationEntry(), models.DelegationEntry()
    assert old.tasks == [] and new.tasks is None
    assert {k: v for k, v in old.model_dump().items() if k != "tasks"} == {
        k: v for k, v in new.model_dump().items() if k != "tasks"
    }


def test_enums_and_slots_match_the_code():
    onto = schema()["enums"]
    assert [m.value for m in models.Role] == [m.value for m in documents.Role]
    assert {c: v["description"] for c, v in onto["TaskCode"]["permissible_values"].items()} == TASKS
    slots = {s.id: s for s in SLOTS}
    assert set(onto["RoleSlotId"]["permissible_values"]) == set(slots)
    for sid, value in onto["RoleSlotId"]["permissible_values"].items():
        note, slot = value["annotations"], slots[sid]
        assert value["description"] == slot.label
        assert (int(note["min"]), note["max"]) == (slot.minimum, "n" if slot.maximum is None else str(slot.maximum))
        assert (note["on_1572"], note["tasks"]) == (slot.on_1572, slot.tasks)


def test_slice_requirements_use_real_checks_and_agree_with_the_catalog():
    catalog = {e.id: e for e in REQUIREMENTS}
    for rid, value in schema()["enums"]["RequirementId"]["permissible_values"].items():
        checks = [c.strip() for c in value["annotations"]["checks"].split(",")]
        assert all(c in CHECKS for c in checks), rid
        if rid in catalog:
            assert tuple(checks) == catalog[rid].check_ids, rid
            assert value["description"] == catalog[rid].statement, rid


def test_relations_and_events_point_at_declared_classes():
    onto = schema()
    declared = set(onto["classes"]) | set(onto["enums"])
    for name, slot in onto["slots"].items():
        assert slot["domain"] in declared and slot["range"] in declared, name
    for cls in onto["classes"].values():
        for attr in (a or {} for a in cls.get("attributes", {}).values()):
            assert attr.get("range", "string") in declared | {"string", "integer", "boolean", "date"}


def test_rendered_text_covers_the_catalog_and_stays_small():
    text = render()
    for entry in REQUIREMENTS:
        assert entry.id in text
    for slot in SLOTS:
        assert slot.id in text
    for event in ("DelegationAuthorized", "DutiesStarted", "DutiesEnded", "TrainingCompleted"):
        assert event in text
    assert tokens(text) < 3000

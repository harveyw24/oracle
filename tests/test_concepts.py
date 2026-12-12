from pathlib import Path

from oracle.context import AuditContext
from oracle.graph.concepts import CLASSES, RELATIONS, TEMPORAL, instance, schema
from oracle.graph.profiles import PROFILES, ProfileId
from oracle.synth.dataset import load_truth

DATA = Path(__file__).parents[1] / "data" / "hard"


def graph(binder: str) -> dict:
    truth = load_truth(DATA / binder)
    return instance(truth.documents, AuditContext(as_of=truth.as_of, activation_date=truth.activation_date))


def test_schema_has_a_requirement_per_rule_and_valid_endpoints():
    for profile in (ProfileId.US_IND, ProfileId.US_NON_IND):
        view = schema(profile)
        requirements = [n for n in view["nodes"] if n["group"] == "requirements"]
        assert {n["label"] for n in requirements} == set(PROFILES[profile].checks)
        assert all(n["gate"] in {"activation", "monitor"} for n in requirements)
    assert all(s in CLASSES and t in CLASSES for rel in RELATIONS.values() for s, t in rel.pairs)
    assert {t.id for t in TEMPORAL} >= {"trained_before_start", "authorized_before_start", "approval_valid"}


def test_hard_03_late_authorization_is_a_violated_requirement_on_that_person():
    view = graph("hard-03")
    nodes = {n["id"]: n for n in view["nodes"]}
    late = next(
        e
        for e in view["edges"]
        if e["rel"] == "delegated"
        and e["attrs"].get("authorized_on")
        and e["attrs"]["authorized_on"] > e["attrs"]["start"]
    )
    person = late["source"]
    assert person == "person:tara-sandoval"
    assert nodes[person]["attrs"]["role"] == "sub_investigator"
    assert nodes["req:delegation.authorized_after_start"]["attrs"]["status"] == "violated"
    assert any(
        e["rel"] == "violated_by" and e["source"] == "req:delegation.authorized_after_start" and e["target"] == person
        for e in view["edges"]
    )
    assert nodes["req:cv.missing"]["attrs"]["status"] == "satisfied"


def test_hard_04_has_no_1572_and_takes_its_central_lab_from_the_protocol():
    view = graph("hard-04")
    nodes = {n["id"]: n for n in view["nodes"]}
    assert not any(n["class"] == "doc:form_1572" for n in view["nodes"])
    required = [e for e in view["edges"] if e["rel"] == "requires" and nodes[e["target"]]["class"] == "Lab"]
    assert required
    assert all(nodes[e["source"]]["class"] == "ProtocolVersion" for e in required)
    assert "lab:atlas-clinical-services" in {e["target"] for e in required}

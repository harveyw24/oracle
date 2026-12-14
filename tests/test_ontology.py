from datetime import date

from oracle.context import AuditContext
from oracle.definitions import CHECKS, REQUIREMENTS
from oracle.documents import Role, SponsorRequirements
from oracle.graph.catalog_requirements import SLOTS
from oracle.graph.concepts import CLASSES, DUTIES, RELATIONS, SPONSOR_OVERRIDES
from oracle.graph.profiles import ProfileId
from oracle.ontology.lookup import requirements, statuses
from oracle.ontology.render import LEGACY, META, TIERS, render, tokens


def test_world_model_sections_come_in_order_and_name_every_check():
    for catalog in (False, True):
        text = render(catalog=catalog)
        heads = ["WORLD MODEL", "TIERS", "ENTITIES AND RELATIONS", "ROLES AND DUTIES", "SPONSOR PRECEDENCE", "CHECKS"]
        positions = [text.index(head) for head in heads]
        assert positions == sorted(positions)
        assert all(check in text for check in CHECKS)
        assert ("CHECK CATALOG" in text) == catalog
    assert tokens(render(catalog=False)) < 3500 and tokens(render(catalog=True)) < 7000


def test_world_model_covers_every_party_role_and_relation():
    text = render(catalog=False)
    for name in ("Sponsor", "CRO", "FDA", "IRB", "Lab"):
        assert f"{name} -" in text or f"-> {name}" in text, name
    assert {d.role for d in DUTIES} >= {s.id for s in SLOTS}
    assert all(d.party in CLASSES for d in DUTIES)
    assert all(f"-{name}->" in text for name in RELATIONS if name not in META)


def test_tier_examples_belong_to_their_tier():
    for tier, (_, examples) in TIERS.items():
        assert examples and all(CHECKS[c].tier == tier for c in examples)


def test_sponsor_overrides_name_parameters_the_sponsor_document_sets():
    for override in SPONSOR_OVERRIDES:
        assert set(override.checks) <= set(CHECKS)
        if override.parameter in AuditContext.model_fields:
            assert override.parameter in SponsorRequirements.model_fields


def test_versions_before_v5_keep_their_frozen_text():
    assert render() == LEGACY.read_text().rstrip("\n")


def test_requirements_lookup_reads_ids_types_roles_people_and_pages():
    assert requirements("cv.stale")["requirements"][0]["id"] == "cv.stale"
    assert {r["id"] for r in requirements("medical_license")["requirements"]} >= {"license.missing", "license.expired"}
    nurse = requirements("nurse")
    assert nurse["matched_as"] == "role nurse"
    assert all(r["applies_to"] != "investigators" for r in nurse["requirements"])
    assert requirements("Pat Doe", roles_of=lambda name: [Role.NURSE.value])["total"] == nurse["total"]
    first = requirements("e", 0)
    assert first["next_offset"] == len(first["requirements"]) < first["total"]
    rest = requirements("e", first["next_offset"])
    assert {r["id"] for r in first["requirements"]}.isdisjoint(r["id"] for r in rest["requirements"])
    assert "hint" in requirements("zzzz")


def test_a_check_without_its_input_is_not_evaluated_but_an_absent_problem_record_passes():
    node = {"id": "person:pat-doe", "class": "Person", "attrs": {"roles": [Role.SUB_INVESTIGATOR.value]}}
    trace = {
        "selection": {"profile": ProfileId.US_IND.value},
        "rules": [{"check": c, "evaluated": True, "firings": []} for c in CHECKS],
    }
    rows = {row["check"]: row["status"] for row in statuses(node, trace, [])}
    assert rows["training.gcp_expired"] == "not evaluated: no gcp record for this entity"
    assert rows["delegation.authorized_after_start"].startswith("not evaluated")
    assert rows["identity.staff_name_mismatch"] == "passed"
    applicable = {c for r in REQUIREMENTS if Role.SUB_INVESTIGATOR.value in r.applies_to for c in r.check_ids}
    assert applicable == set(rows)


def test_context_defaults_are_the_rendered_defaults():
    ctx = AuditContext(as_of=date(2026, 1, 1), activation_date=date(2026, 2, 1))
    text = render(catalog=False)
    assert f"default {ctx.cv_max_age_months} months" in text and f"default {ctx.gcp_validity_months} months" in text

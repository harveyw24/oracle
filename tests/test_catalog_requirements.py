from collections import Counter
from pathlib import Path

from oracle.definitions import REQUIREMENTS
from oracle.graph.catalog_requirements import SLOTS, catalog
from oracle.graph.profiles import PROFILES, ProfileId
from oracle.web.concepts_view import dataset_concepts

DATA = Path(__file__).parents[1] / "data"


def lines(binder: str) -> dict:
    return dataset_concepts(DATA, "hard", binder)["assignment"]


def test_every_profile_check_is_in_exactly_one_checked_entry():
    counted = Counter(check for entry in REQUIREMENTS if entry.status == "checked" for check in entry.check_ids)
    for profile in (ProfileId.US_IND, ProfileId.US_NON_IND):
        assert all(counted[check] == 1 for check in PROFILES[profile].checks)
    assert set(counted) == set(PROFILES[ProfileId.US_IND].checks)
    view = catalog(ProfileId.US_IND)
    assert view["counts"]["planned"] > 0 and view["counts"]["checks"] == len(PROFILES[ProfileId.US_IND].checks)
    assert {s["id"] for s in view["slots"]} >= {"lab_director", "regulatory_coordinator"}
    assert [s.id for s in SLOTS if not s.generated] == ["lab_director", "regulatory_coordinator"]


def test_hard_03_assigns_tara_sandoval_and_marks_her_late_authorization():
    view = lines("hard-03")
    slots = {s["id"]: s for s in view["slots"]}
    assert slots["principal_investigator"]["state"] == "ok"
    tara = next(p for p in slots["sub_investigator"]["people"] if p["id"] == "person:tara-sandoval")
    verdicts = {line["id"]: line for line in tara["lines"]}
    late = verdicts["delegation.authorized_after_start"]
    assert late["verdict"] == "violated" and late["findings"][0]["message"]
    checked = [v for k, v in verdicts.items() if not k.startswith("planned.") and k != late["id"]]
    assert {v["verdict"] for v in checked} <= {"satisfied", "not_applicable"}
    assert any(v["verdict"] == "satisfied" for v in checked)
    assert any(v["verdict"] == "planned" for v in verdicts.values())


def test_hard_04_is_non_ind_so_ind_documents_are_not_applicable():
    view = lines("hard-04")
    study = {line["id"]: line["verdict"] for line in view["study"]}
    assert study["form1572.missing"] == study["ib.missing"] == "not_applicable"
    sub = next(s for s in view["slots"] if s["id"] == "sub_investigator")
    lines_ = {line["id"]: line["verdict"] for line in sub["people"][0]["lines"]}
    assert lines_["financial_disclosure.missing"] == "not_applicable"
    assert lines_["form1572.subinvestigator_not_listed"] == "not_applicable"

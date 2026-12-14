from pathlib import Path

from oracle.definitions import BY_ID, REQUIREMENTS
from oracle.graph.profiles import ProfileId
from oracle.web.concepts_view import dataset_concepts
from oracle.web.site_view import GROUP_OF, PILLS, RELATION_HOME, SCOPES, SPINE, site_schema

DATA = Path(__file__).parent.parent / "data"


def test_every_requirement_is_attached_and_labelled():
    homes = {"record": set(PILLS), "entity": set(SPINE), "relation": set(RELATION_HOME), "person": {None, *GROUP_OF}}
    assert set(homes) == set(SCOPES)
    for entry in REQUIREMENTS:
        assert entry.chip.label, entry.id
        places = entry.chip.home if isinstance(entry.chip.home, tuple) else (entry.chip.home,)
        assert set(places) <= homes[entry.chip.scope], entry.id


def test_schema_has_a_chip_for_each_attachment_point():
    board = site_schema(ProfileId.US_IND)
    assert {chip["req"] for chip in board["chips"]} >= {
        "license.expired",
        "irb.approval_expired",
        "lab.certificate_expired",
    }
    assert all(chip["status"] in {"schema", "na"} for chip in board["chips"])


def test_binder_marks_violated_chips_on_their_edges():
    board = dataset_concepts(DATA, "dev", "d11")["board"]
    violated = {chip["req"] for chip in board["chips"] if chip["status"] == "violated"}
    assert violated == {
        "license.expired",
        "delegation.authorized_after_start",
        "training.after_delegation_start",
        "form1572.lab_not_listed",
    }


def test_every_chip_sits_on_the_node_its_scope_names():
    board = site_schema(ProfileId.US_IND)
    nodes = {n["id"]: n for n in board["nodes"]}
    chips = {chip["req"]: chip for chip in board["chips"]}
    assert {chip["scope"] for chip in board["chips"]} == set(SCOPES)
    assert nodes[chips["license.expired"]["home"]]["label"] == "Medical license"
    assert nodes[chips["cv.stale"]["home"]]["label"] == "CV"
    assert nodes[chips["ib.missing"]["home"]]["label"] == "IB edition"
    assert nodes[chips["identity.staff_name_mismatch"]["home"]]["kind"] == "card"
    assert nodes[chips["protocol.signature_missing"]["home"]]["label"] == "Protocol signature page"
    assert nodes[chips["form1572.lab_not_listed"]["home"]]["label"] == "Form FDA 1572"
    assert nodes[chips["training.after_delegation_start"]["home"]]["label"] == "Delegation entry"
    for chip in board["chips"]:
        assert chip["scope"] == "relation" or chip["fallback"] == chip["home"] or chip["scope"] == "record"
        if chip["scope"] == "relation":
            assert nodes[chip["home"]]["key"] in RELATION_HOME.values()


def test_binder_places_pi_requirements_on_records_and_lists_them_all_on_the_card():
    board = dataset_concepts(DATA, "dev", "d11")["board"]
    nodes = {n["id"]: n for n in board["nodes"]}
    pi = next(n for n in board["nodes"] if n["kind"] == "card" and n["sub"] == "Principal Investigator")
    concerning = [c for c in board["chips"] if pi["id"] in c["nodes"]]
    assert {c["scope"] for c in concerning} == {"record", "person", "relation"}
    assert len(concerning) == 23
    assert len({c["id"] for c in concerning}) == 23
    expired = next(c for c in concerning if c["req"] == "license.expired")
    assert nodes[expired["home"]]["label"] == "Medical license"
    assert expired["status"] == "violated"
    assert pi["id"] in expired["concerns"]
    assert all(nodes[c["home"]]["kind"] == "pill" for c in concerning if c["scope"] == "record")


def test_every_check_that_compares_two_things_sits_on_a_schema_edge():
    for profile in (ProfileId.US_IND, ProfileId.US_NON_IND):
        board = site_schema(profile)
        edges = {e["id"]: e for e in board["edges"]}
        etypes = {e["etype"] for e in edges.values()}
        for entry in REQUIREMENTS:
            if entry.chip.scope == "relation":
                assert entry.chip.home in etypes, entry.id
        for chip in board["chips"]:
            if chip["scope"] == "relation":
                assert [edges[e]["etype"] for e in chip["edges"]] == [BY_ID[chip["req"]].chip.home], chip["id"]


def test_d14_shows_the_nurse_trained_before_irb_approval_on_the_training_edge():
    board = dataset_concepts(DATA, "dev", "d14")["board"]
    edges = {e["id"]: e for e in board["edges"]}
    chip = next(c for c in board["chips"] if c["req"] == "training.before_irb_approval" and c["status"] == "violated")
    assert [edges[e]["etype"] for e in chip["edges"]] == ["training>pv"]
    assert "2026-08-29" in chip["findings"][0]["message"]


def test_every_expected_issue_is_a_violated_chip_and_only_the_study_is_a_study_node():
    from oracle.synth.dataset import binder_dirs, load_truth

    for binder in binder_dirs(DATA, "dev"):
        board = dataset_concepts(DATA, "dev", binder.name)["board"]
        violated = {check for chip in board["chips"] if chip["status"] == "violated" for check in chip["checks"]}
        assert {e.check for e in load_truth(binder).expected} <= violated, binder.name
        assert [n["id"] for n in board["nodes"] if n["key"] == "study"] == ["study"], binder.name

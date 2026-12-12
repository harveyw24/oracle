from pathlib import Path

from oracle.graph.catalog_requirements import REQUIREMENTS
from oracle.graph.profiles import ProfileId
from oracle.web.concepts_view import dataset_concepts
from oracle.web.site_view import ATTACH, SHORT, site_schema

DATA = Path(__file__).parent.parent / "data"


def test_every_requirement_is_attached_and_labelled():
    ids = {entry.id for entry in REQUIREMENTS}
    assert ids == set(ATTACH) == set(SHORT)


def test_schema_has_a_chip_for_each_attachment_point():
    board = site_schema(ProfileId.US_IND)
    assert {chip["req"] for chip in board["chips"]} >= {
        "license.expired",
        "irb.approval_expired",
        "lab.certificate_expired",
    }
    assert all(chip["status"] in {"schema", "planned", "na"} for chip in board["chips"])


def test_binder_marks_violated_chips_on_their_edges():
    board = dataset_concepts(DATA, "hard", "hard-03")["board"]
    violated = {chip["req"] for chip in board["chips"] if chip["status"] == "violated"}
    assert violated == {
        "license.expired",
        "delegation.authorized_after_start",
        "training.after_delegation_start",
        "form1572.lab_not_listed",
    }

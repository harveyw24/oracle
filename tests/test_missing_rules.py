import pytest

from oracle.binder import names_conflict, protocol_key, same_site_name
from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import Form1572, IrbLetter
from oracle.graph.profiles import ProfileId
from oracle.graph.trace import build_trace
from oracle.synth.dataset import SPECS, make


def checks_on(documents, truth) -> set[str]:
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    legacy = {f.check for f in audit(documents, context)}
    graph = {f["check"] for f in build_trace(documents, context, ProfileId.US_IND)["findings"]}
    assert legacy == graph
    return legacy


@pytest.mark.parametrize(
    ("known", "claimed", "conflict"),
    [
        ("Jane Doe", "DOE, JANE Q", False),
        ("Jane Doe", "Jane Q. Doe, RN", False),
        ("Jane Doe", "Dr. jane doe", False),
        ("Jane Doe", "J. Doe", False),
        ("Jane Doe", "Jane Dow", True),
        ("Jane Doe", "Janet Doe", True),
        ("Jane Doe", "John Smith", False),
        ("Jane Doe", "Jane Smith", False),
    ],
)
def test_staff_name_conflict_ignores_formatting_and_flags_near_misses(known, claimed, conflict):
    assert names_conflict(known, claimed) is conflict


def test_site_and_protocol_spellings():
    assert same_site_name("Boston Clinical Research Center", "Boston Clinical Research Center, Dept. of Medicine")
    assert not same_site_name("Boston Clinical Research Center", "Denver Clinical Research Center")
    assert protocol_key("HTX-301-04: A Phase 3 Study") == protocol_key("htx-301-04")


def test_clean_binder_stays_quiet_for_signer_variant_and_site_suffix():
    truth, _ = make(SPECS[0])
    form = next(d.facts for d in truth.documents if isinstance(d.facts, Form1572) and d.facts.signature.signed)
    form.signature.signer = f"Dr. {form.investigator_name.replace(', MD', '').upper()}"
    for doc in truth.documents:
        if isinstance(doc.facts, IrbLetter):
            doc.facts.site_name = f"{doc.facts.site_name}, Department of Medicine"
    assert checks_on(truth.documents, truth) == set()


def test_unsigned_form_has_no_signer_to_mismatch():
    truth, _ = make(SPECS[0])
    form = next(d.facts for d in truth.documents if isinstance(d.facts, Form1572) and d.facts.signature.signed)
    form.signature.signed, form.signature.signer, form.signature.signed_date = False, None, None
    assert checks_on(truth.documents, truth) == {"form1572.unsigned"}

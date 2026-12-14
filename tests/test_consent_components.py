from datetime import date

import pytest

from oracle.binder import Binder, normalize_document
from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import ConsentForm, DocType, Document, IrbLetter
from oracle.extract import VARIANTS, fact_schema
from oracle.graph.concepts import instance
from oracle.graph.profiles import ProfileId
from oracle.graph.workflow import verify_binder

VERSION_MISSING = "document.version_missing"
CTX = AuditContext(as_of=date(2026, 10, 1), activation_date=date(2026, 10, 20))


def consent(path, version=None, day=None, component=None, language=None):
    return Document(
        path=path, facts=ConsentForm(version=version, version_date=day, component=component, language=language)
    )


MAIN = consent("04/ICF_v2.0.pdf", "2.0", date(2026, 8, 1), "main", "English")
PERMISSION = consent("04/ICF_v2.0_Parental_Permission.pdf", component="parental_permission", language="English")
ASSENT = consent("04/ICF_v2.0_Assent.pdf", component="assent")
SPANISH = consent("04/ICF_v1.0_ES.pdf", "1.0", component="translation", language="Spanish")


def findings(documents, check):
    rules = [(f.subject, f.message) for f in audit(documents, CTX) if f.check == check]
    graph, _ = verify_binder(documents, CTX, ProfileId.US_IND)
    assert [(f.subject, f.message) for f in graph if f.check == check] == rules
    return rules


def test_a_component_with_no_version_is_not_a_standalone_consent():
    assert findings([MAIN, PERMISSION, ASSENT, SPANISH], VERSION_MISSING) == []


def test_a_main_consent_with_no_version_date_is_still_reported():
    undated = consent("04/ICF.pdf", "2.0", None, "main")
    assert findings([undated, PERMISSION], VERSION_MISSING) == [
        ("document:consent-2.0", "The consent on file lacks a version or a version date")
    ]


def test_a_consent_with_no_component_is_judged_as_before():
    assert findings([consent("04/ICF.pdf", None, None)], VERSION_MISSING) == [
        ("document:consent-unversioned", "The consent on file lacks a version or a version date")
    ]


def test_components_do_not_become_the_consent_in_use():
    binder = Binder([MAIN, consent("04/ICF_v3.0_ES.pdf", "3.0", component="translation"), PERMISSION])
    assert [d.path for d, _ in binder.consents] == ["04/ICF_v2.0.pdf"]
    assert [d.path for d, _ in binder.consent_components] == [
        "04/ICF_v3.0_ES.pdf",
        "04/ICF_v2.0_Parental_Permission.pdf",
    ]


def test_a_component_inherits_the_parent_version_unless_it_prints_its_own():
    binder = Binder([MAIN, PERMISSION, SPANISH])
    assert binder.consent_version(PERMISSION.facts) == "2.0"
    assert binder.consent_version(SPANISH.facts) == "1.0"


def test_a_binder_with_only_a_versioned_translation_is_still_checked_against_the_irb():
    binder = Binder([PERMISSION, SPANISH])
    assert [d.path for d, _ in binder.consents] == ["04/ICF_v1.0_ES.pdf"]


def test_a_consent_in_another_language_is_a_translation():
    spanish = consent("04/x.pdf", "1.0", component="main", language="Spanish")
    assert normalize_document(spanish).facts.component == "translation"
    assert normalize_document(consent("04/x.pdf", "1.0", language="Spanish")).facts.component == "translation"
    assert normalize_document(consent("04/x.pdf", "1.0", language="English")).facts.component is None
    assert normalize_document(consent("04/x.pdf", "1.0", component="assent", language="Spanish")).facts.component == (
        "assent"
    )


def test_the_consent_version_node_lists_its_components():
    graph = instance([MAIN, PERMISSION, ASSENT], CTX)
    node = next(n for n in graph["nodes"] if n["id"] == "consent:2")
    assert node["attrs"]["components"] == [
        "parental_permission (English): 04/ICF_v2.0_Parental_Permission.pdf",
        "assent: 04/ICF_v2.0_Assent.pdf",
    ]


def test_the_irb_check_uses_the_main_consent():
    letter = Document(path="03/irb.pdf", facts=IrbLetter(approved_consent_versions=["2.0"]))
    assert (
        findings(
            [MAIN, letter, consent("04/ICF_v3.0_ES.pdf", "3.0", component="translation")],
            "irb.consent_version_not_approved",
        )
        == []
    )


@pytest.mark.parametrize("name", ["v5", "v5.1", "v5.2", "v5.3"])
def test_earlier_variants_do_not_ask_for_the_component(name):
    properties = fact_schema(DocType.CONSENT_FORM, VARIANTS[name])["properties"]
    assert "component" not in properties and "language" not in properties


def test_v5_4_asks_for_component_and_language_and_changes_nothing_else():
    new, old = VARIANTS["v5.4"], VARIANTS["v5.3"]
    properties = fact_schema(DocType.CONSENT_FORM, new)["properties"]
    assert {"component", "language"} <= set(properties)
    assert {
        t: fact_schema(t, new)
        for t in DocType
        if t != DocType.CONSENT_FORM and t in __import__("oracle.documents").documents.FACT_MODELS
    } == {
        t: fact_schema(t, old)
        for t in DocType
        if t != DocType.CONSENT_FORM and t in __import__("oracle.documents").documents.FACT_MODELS
    }
    assert (new.system, new.prompt, new.batch, new.descriptions) == (
        old.system,
        old.prompt,
        old.batch,
        old.descriptions,
    )


def test_agent_v5_6():
    from dataclasses import replace

    from oracle.agents import AGENTS

    new, old = AGENTS["v5.6"], AGENTS["v5.5"]
    assert (new.base, new.extraction, len(new.changes)) == ("v5.5", "v5.4", 3)
    assert (
        replace(new, name=old.name, base=old.base, title=old.title, extraction=old.extraction, changes=old.changes)
        == old
    )

from datetime import date

from oracle.documents import (
    CurriculumVitae,
    DelegationEntry,
    DelegationLog,
    Document,
    Signature,
    TrainingEntry,
    TrainingLog,
)
from oracle.extraction_quality import Tally, compare_documents, same_value, split_tag


def doc(facts):
    return Document(path="a.pdf", facts=facts)


def outcomes(truth, extracted):
    return {path: [o[0] for o in rows] for path, rows in compare_documents(doc(truth), doc(extracted)).items()}


def test_people_match_ignoring_titles_degrees_and_case():
    assert same_value("person_name", "Dr. Jane Q. Smith, MD", "JANE SMITH")
    assert same_value("person_name", "Smith, Jane", "Jane Smith")
    assert not same_value("person_name", "Jane Smith", "John Smith")


def test_other_text_ignores_case_and_punctuation_but_not_words():
    assert same_value("title", "Study  Protocol.", "study protocol")
    assert not same_value("title", "Sub Investigator", "Sub Investigator, St. Anne's")


def test_scalar_outcomes_are_match_wrong_missing_and_spurious():
    truth = CurriculumVitae(
        person_name="Jane Smith", current_position="PI", signature=Signature(signed=True, signed_date=date(2026, 1, 2))
    )
    got = CurriculumVitae(
        person_name="jane smith",
        current_position=None,
        degrees=["MD"],
        signature=Signature(signed=True, signed_date=date(2026, 1, 3)),
    )
    assert outcomes(truth, got) == {
        "person_name": ["match"],
        "degrees": ["spurious"],
        "current_position": ["missing"],
        "signature.signed": ["match"],
        "signature.signer": [],
        "signature.signed_date": ["wrong"],
    }


def test_lists_of_strings_compare_as_sets():
    truth = CurriculumVitae(degrees=["MD", "PhD"])
    assert outcomes(truth, CurriculumVitae(degrees=["PhD", "MD"]))["degrees"] == ["match"]
    assert outcomes(truth, CurriculumVitae(degrees=["MD"]))["degrees"] == ["wrong"]
    assert outcomes(truth, CurriculumVitae())["degrees"] == ["missing"]


def test_entries_are_matched_by_person_and_an_absent_entry_misses_each_value():
    truth = TrainingLog(
        entries=[
            TrainingEntry(name="Jane Smith", protocol_version="1.0", training_date=date(2026, 1, 1)),
            TrainingEntry(name="Bo Lee", protocol_version="1.0"),
        ]
    )
    got = TrainingLog(
        entries=[TrainingEntry(name="Smith, Jane", protocol_version="2.0", training_date=date(2026, 1, 1))]
    )
    result = outcomes(truth, got)
    assert result["entries[]"] == ["wrong"]
    assert sorted(result["entries[].protocol_version"]) == ["missing", "wrong"]
    assert sorted(result["entries[].training_date"]) == ["match"]


def test_empty_log_entries_do_not_count_as_present():
    assert outcomes(DelegationLog(), DelegationLog(entries=[DelegationEntry(name="Jane Smith")]))["entries[]"] == [
        "spurious"
    ]


def test_tally_row_reports_accuracy_over_values_present_in_truth_with_examples():
    tally = Tally()
    for outcome in ("match", "match", "wrong", "missing", "spurious"):
        tally.add(outcome, "p03", "x.pdf", "t", "e")
    row = tally.row()
    assert (row["truth_present"], row["accuracy"], row["spurious"]) == (4, 0.5, 1)
    assert row["examples"]["wrong"] == [{"binder": "p03", "path": "x.pdf", "truth": "t", "extracted": "e"}]


def test_split_tag_names_where_a_type_is_present():
    assert split_tag({"dev": 3, "holdout": 1}) == "both"
    assert split_tag({"dev": 3, "holdout": 0}) == "dev-only"
    assert split_tag({"dev": 0, "holdout": 2}) == "holdout-only"


def test_findings_impact_attributes_a_retyped_synopsis_to_classification():
    from pathlib import Path

    from oracle.documents import Other, Protocol
    from oracle.extraction_quality import findings_impact
    from oracle.synth.dataset import load_truth

    truth = load_truth(Path("data/v4/dev/p03"))
    synopsis = next(d for d in truth.documents if d.path.endswith("Protocol_Synopsis.pdf"))
    assert isinstance(synopsis.facts, Other)
    extracted = {d.path: d for d in truth.documents}
    extracted[synopsis.path] = synopsis.model_copy(update={"facts": Protocol(doc_type="protocol")})
    impact = findings_impact(truth, extracted, [])
    assert [(r["path"], r["cause"]) for r in impact["documents"]] == [(synopsis.path, "classification")]
    assert impact["documents"][0]["removed"] == []
    assert impact["binder_added"] == impact["documents"][0]["added"]

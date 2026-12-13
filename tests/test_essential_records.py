from oracle.documents import DocType
from oracle.graph.catalog_requirements import REQUIREMENTS
from oracle.graph.essential_records import RECORDS, Coverage, counts
from oracle.web.site_view import SPINE


def test_registry_has_every_appendix_c_row():
    assert len({r.id for r in RECORDS}) == len(RECORDS)
    assert counts() == {"checked": 10, "modeled": 1, "not_generated": 13, "out_of_scope": 31}
    assert sum(r.prestart for r in RECORDS if r.appendix_c) == 32


def test_every_document_type_is_covered_by_a_row():
    covered = {d for r in RECORDS for d in r.doc_types}
    assert covered == {t.value for t in DocType} - {DocType.OTHER.value}


def test_checked_rows_cite_real_checked_requirements():
    by_id = {e.id: e for e in REQUIREMENTS}
    for r in RECORDS:
        assert all(q in by_id for q in r.requirements), r.id
        enforced = [q for q in r.requirements if by_id[q].checks]
        assert bool(enforced) == (r.status is Coverage.CHECKED), r.id
        if r.status in (Coverage.NOT_GENERATED, Coverage.OUT_OF_SCOPE):
            assert not r.doc_types, r.id
        if r.status is Coverage.OUT_OF_SCOPE:
            assert r.note, r.id


def test_nodes_name_board_keys():
    keys = set(SPINE) | {"cv", "license", "fd", "gcp", "training", "delegation", "proflic"}
    assert {n for r in RECORDS for n in r.nodes} <= keys

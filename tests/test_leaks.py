from pathlib import Path

import pymupdf

from oracle.synth.dataset import SPECS
from oracle.synth.leaks import binder_roots, scan, scan_pdf, stray_files
from oracle.synth.v2 import SPECS as V2_SPECS

DATA = Path(__file__).parents[1] / "data"


def test_no_generated_binder_leaks_its_answer_key():
    assert stray_files(DATA) == []
    roots = binder_roots(DATA)
    assert len(roots) == len(SPECS)
    assert scan(roots) == []


def test_no_v2_binder_leaks_its_answer_key():
    assert stray_files(DATA / "v2") == []
    roots = binder_roots(DATA / "v2")
    assert len(roots) == len(V2_SPECS)
    assert scan(roots) == []


def test_scanner_catches_planted_leaks(tmp_path):
    root = tmp_path / "binder"
    (root / "Tab 01").mkdir(parents=True)
    pdf = root / "Tab 01" / "clean_copy.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Delegation log, see cv.missing for the trap.")
    page.insert_text((72, 100), "secret", color=(1, 1, 1))
    page.add_text_annot((72, 140), "staff_turnover")
    note = " ".join(next(s for s in SPECS if s.id == "d07").note.split()[:8])
    page.insert_text((72, 180), note, fontsize=6)
    doc.set_metadata({"subject": "dev-07 seed 117", "keywords": "poc_lab"})
    doc.save(pdf)

    found = "\n".join(scan_pdf(pdf, root))
    leaks = ("path: 'clean'", "'cv.missing'", "'trap'", "hidden text 'secret'", "annotation", "subject", "keywords")
    for leak in leaks:
        assert leak in found, leak
    assert "scenario note text" in found


def test_a_key_beside_the_binder_is_reported(tmp_path):
    case = tmp_path / "dev" / "d01"
    (case / "binder").mkdir(parents=True)
    (case / "truth.json").write_text("{}")
    (tmp_path / "holdout").mkdir()
    assert stray_files(tmp_path) == ["dev/d01/truth.json"]

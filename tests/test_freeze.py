from pathlib import Path

import pytest

from oracle.synth.freeze import MANIFEST, digests, drift, write

DATA = Path(__file__).parents[1] / "data"


def test_frozen_holdout_and_keys_match_the_manifest():
    if not (DATA / MANIFEST).exists():
        pytest.skip("benchmark not frozen yet: run python -m oracle.synth.freeze write")
    assert drift(DATA) == []


def test_manifest_covers_holdout_and_keys_and_catches_drift(tmp_path):
    for relative in ("holdout/h01/binder/a.pdf", "keys/dev/d01/truth.json", "keys/holdout/h01/truth.json", "dev/x.pdf"):
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text(relative)
    write(tmp_path)
    assert sorted(digests(tmp_path)) == [
        "holdout/h01/binder/a.pdf",
        "keys/dev/d01/truth.json",
        "keys/holdout/h01/truth.json",
    ]
    assert drift(tmp_path) == []

    (tmp_path / "keys/dev/d01/truth.json").write_text("edited")
    (tmp_path / "holdout/h01/binder/a.pdf").unlink()
    (tmp_path / "holdout/h01/binder/b.pdf").write_text("new")
    (tmp_path / "dev/x.pdf").write_text("dev binders are not frozen")
    assert drift(tmp_path) == [
        "added holdout/h01/binder/b.pdf",
        "changed keys/dev/d01/truth.json",
        "removed holdout/h01/binder/a.pdf",
    ]

import base64
import gzip
import json
from pathlib import Path

import pytest

from oracle.web.static_export import MAX_FILE_BYTES, MAX_FILES, export_static

DATA = Path("data")


def read(path: Path):
    return json.loads(gzip.decompress(path.read_bytes()))


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "out"
    return out, export_static(DATA, out, only_binders=2, only_runs=3)


def test_site_fits_hosting_limits(site):
    out, stats = site
    assert stats["files"] <= MAX_FILES
    assert stats["largest"] <= MAX_FILE_BYTES
    assert stats["bytes"] < 60 * 2**20
    assert stats["missing"] == []


def test_page_is_relative_and_flagged(site):
    page = (site[0] / "index.html").read_text()
    assert 'href="/' not in page and 'src="/' not in page
    assert 'window.ORACLE_STATIC = "data/manifest.json.gz"' in page
    assert page.index("static_mode.js") < page.index("app.js")


def test_every_manifest_entry_resolves(site):
    out, _ = site
    manifest = read(out / "data" / "manifest.json.gz")
    bundles = {}
    for key, entry in manifest["index"].items():
        at, stored = entry if isinstance(entry, list) else (entry, key)
        name = manifest["bundles"][at]
        bundles.setdefault(name, read(out / "data" / name))
        assert stored in bundles[name], key


def test_binder_and_run_case_urls_exist(site):
    out, _ = site
    index = read(out / "data" / "manifest.json.gz")["index"]
    dataset = read(out / "data" / "manifest.json.gz")["default"]
    binders = [key for key in index if key.startswith(f"{dataset}|/api/binders/") and key.count("/") == 3]
    assert binders
    binder = binders[0].split("/")[-1]
    for suffix in ("", "/truth"):
        assert f"{dataset}|/api/binders/{binder}{suffix}" in index
    assert any("/files/" in key and key.startswith(f"{dataset}|/api/binders/{binder}/") for key in index)
    cases = [
        key for key in index if "/api/runs/" in key and "/binders/" in key and not key.endswith(("graph", "concepts"))
    ]
    assert cases
    for needed in (
        "|/api/runs",
        "|/api/evals?split=dev",
        "|/api/ontology",
        "|/api/agent/runs",
        "|/api/agent/chat/options",
    ):
        assert any(key.endswith(needed) for key in index), needed


def test_pdfs_are_packed_and_chat_is_disabled(site):
    out, _ = site
    manifest = read(out / "data" / "manifest.json.gz")
    index = manifest["index"]
    key = next(key for key in index if "/files/" in key)
    entry = index[key]
    at, stored = entry if isinstance(entry, list) else (entry, key)
    assert base64.b64decode(read(out / "data" / manifest["bundles"][at])[stored]).startswith(b"%PDF")
    options_key = "*|/api/agent/chat/options"
    at = index[options_key]
    options = read(out / "data" / manifest["bundles"][at if isinstance(at, int) else at[0]])[options_key]
    assert not any(model["available"] for model in options["models"])

from pathlib import Path
from types import SimpleNamespace

import pymupdf

from oracle import harness


def binder(tmp_path: Path, pages: list[str]) -> SimpleNamespace:
    pdf = pymupdf.open()
    for text in pages:
        pdf.new_page().insert_text((72, 72), text)
    pdf.save(tmp_path / "log.pdf")
    return SimpleNamespace(deps=SimpleNamespace(root=tmp_path, path=lambda p: tmp_path / p))


def test_read_document_numbers_pdf_pages_and_names_the_next_range(tmp_path, monkeypatch):
    monkeypatch.setattr(harness, "READ_CHARS", 30)
    ctx = binder(tmp_path, ["first entry 01-Mar-2026", "second entry signed", "third entry"])
    assert harness.read_document(ctx, "log.pdf").splitlines()[0] == "[log.pdf pages 1-1 of 3; next: pages=2-3]"
    assert harness.read_document(ctx, "log.pdf", "3").splitlines()[:2] == ["[log.pdf pages 3-3 of 3]", "--- page 3 ---"]


def test_search_documents_gives_pages_and_paginates(tmp_path, monkeypatch):
    monkeypatch.setattr(harness, "MAX_HITS", 2)
    ctx = binder(tmp_path, ["entry one", "entry two", "entry three"])
    first = harness.search_documents(ctx, "entry")
    assert first == {"matches": ["log.pdf p.1: entry one", "log.pdf p.2: entry two"], "total": 3, "next_offset": 2}
    assert harness.search_documents(ctx, "entry", offset=2)["matches"] == ["log.pdf p.3: entry three"]
    assert harness.search_documents(ctx, "entry", path="other")["total"] == 0


def test_versions_before_toolset_2_keep_the_tools_they_ran_with():
    from oracle.agents import AGENTS

    def parameters(name):
        return {
            t["name"]: list(t["parameters"]["properties"])
            for t in harness.tool_definitions(AGENTS[name])
            if t["name"] in ("read_document", "get_requirements")
        }

    assert parameters("v6") == {"get_requirements": ["topic"], "read_document": ["path", "page"]}
    assert parameters("v6.1") == {"get_requirements": ["query", "offset"], "read_document": ["path", "pages"]}

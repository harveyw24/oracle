"""Auditor workspaces: a fresh copy of a binder's PDFs in a temporary folder outside the repository.

Every auditor (our agent harness, the native `claude -p` and Codex baselines, calibrate) starts in one, so the answer
keys under data/keys and anything else in the checkout are never in its working directory.
"""

import os
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def copy_pdfs(source: Path, destination: Path) -> None:
    destination.mkdir()
    for pdf in sorted(source.rglob("*.pdf")):
        if pdf.is_symlink() or not pdf.is_file():
            raise ValueError(f"Expected a regular PDF file: {pdf.relative_to(source)}")
        target = destination / pdf.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pdf, target)


def outside(path: Path, *roots: Path) -> bool:
    resolved = path.resolve()
    return not any(resolved.is_relative_to(root.resolve()) for root in roots)


@contextmanager
def auditor_workspace(source: Path, prefix: str = "oracle-binder-") -> Iterator[Path]:
    """Yield <temp>/binder holding only the PDFs under source. The temp folder's parent is free for run files."""
    with tempfile.TemporaryDirectory(prefix=prefix) as temporary:
        binder = Path(temporary).resolve() / "binder"
        if not outside(binder, REPO, source.parent):
            raise RuntimeError(f"auditor workspace {binder} is inside the repository; set TMPDIR elsewhere")
        copy_pdfs(source, binder)
        yield binder


def clean_env() -> dict[str, str]:
    """Drop the parent Claude Code session's markers so the child starts as an unrelated top-level session."""
    return {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_") and k != "CLAUDECODE"}

"""Extraction quality runs saved by `python -m oracle.diagnose quality`, newest first."""

import json
from pathlib import Path

FOLDER = "extraction-quality"


def quality_runs(runs_root: Path) -> list[dict]:
    files = sorted((runs_root / FOLDER).glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"label": path.stem, **json.loads(path.read_text())} for path in files]

"""Background prose for long synthetic documents, committed under `corpus/<product>.json`.

The prose carries no checkable facts. Every fact a check reads is inserted by the renderer from Document.facts.
It was written once by a local model and screened for dates, versions, labs, equipment and oversight bodies;
generation only reads the committed files.
"""

import json
from functools import cache
from pathlib import Path

ROOT = Path(__file__).parent / "corpus"


@cache
def passages(product: str) -> dict[str, list[str]]:
    path = ROOT / f"{product}.json"
    return json.loads(path.read_text()) if path.exists() else {}

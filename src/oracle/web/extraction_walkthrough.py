"""The saved example behind the Extraction tab's walkthrough: one dev document read from the extraction cache, the facts
that came out and the check that reads one of them. Rebuilt with no model calls:
`uv run python -m oracle.web.extraction_walkthrough --cache <extract cache>`."""

import argparse
import json
from pathlib import Path

from oracle.context import AuditContext
from oracle.core_fields import core_fields
from oracle.documents import DocType
from oracle.extract import VARIANTS, Cached, extract_binder, read_pdf
from oracle.harness import NoCalls
from oracle.synth.dataset import load_truth

FIXTURE = Path(__file__).parent / "extraction_walkthrough.json"
DATA, SPLIT, BINDER, DOCUMENT = (
    Path("data/v4"),
    "dev",
    "p05",
    "Tab 06 - Study Personnel/Licenses/Edwin Davis License.pdf",
)
VARIANT, MODEL = "v4", "claude:claude-haiku-5-5"


def build(cache: Path) -> dict:
    folder = DATA / SPLIT / BINDER
    llm = Cached(NoCalls(MODEL), cache / VARIANTS[VARIANT].cache_namespace)
    extraction = extract_binder(llm, folder / "binder", variant=VARIANT)
    document = next(d for d in extraction.documents if d.path == DOCUMENT)
    facts = document.facts
    truth = load_truth(folder)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    finding = context.lapse(
        facts.expiration_date,
        lapsed="license.expired",
        soon="license.expiring_soon",
        subject="person:edwin_davis",
        what="Medical license",
        evidence=[document.path],
    )
    read_by_checks = core_fields()[DocType.MEDICAL_LICENSE]
    return {
        "dataset": DATA.as_posix(),
        "split": SPLIT,
        "binder": BINDER,
        "path": document.path,
        "variant": VARIANT,
        "model": MODEL,
        "page_text": read_pdf(folder / "binder" / document.path).strip(),
        "doc_type": facts.doc_type.value,
        "fields": [
            {"name": name, "value": value, "read_by_checks": name in read_by_checks}
            for name, value in json.loads(facts.model_dump_json()).items()
            if name != "doc_type"
        ],
        "check": {
            "id": "license.expired",
            "soon_id": "license.expiring_soon",
            "field": "expiration_date",
            "value": facts.expiration_date.isoformat(),
            "as_of": truth.as_of.isoformat(),
            "activation_date": truth.activation_date.isoformat(),
            "warning_days": context.warning_days,
            "days_after_activation": (facts.expiration_date - truth.activation_date).days,
            "finding": finding.message if finding else None,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(".cache/extract"))
    FIXTURE.write_text(json.dumps(build(parser.parse_args().cache), indent=1) + "\n")


if __name__ == "__main__":
    main()

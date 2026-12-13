"""Answer-key leak scan over generated binders: nothing an auditor can read may name the case.

Checks every PDF's document info and XMP metadata, its path inside the binder, its page text (including any
invisible or tiny text), annotations, links and embedded files for defect and trap names, check ids, binder ids,
seeds, benchmark words and phrases from the scenario notes.

    PYTHONPATH=src python -m oracle.synth.leaks [data]
"""

import re
import sys
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

import pymupdf

from oracle.findings import CHECKS
from oracle.synth.dataset import SPECS, SPLITS
from oracle.synth.defects import DEFECTS, TRAPS, WORLD_DEFECTS, WORLD_TRAPS
from oracle.synth.render import SYNTHETIC_NOTICE

METADATA = ("title", "subject", "keywords", "author", "producer", "creator")
WORDS = [
    r"\btraps?\b",
    r"\bclean\b",
    r"\bseed\b",
    r"\bground[ _-]?truth\b",
    r"truth\.json",
    r"\banswer[ _-]?keys?\b",
    r"\bexpected[ _-]findings?\b",
    r"\bbenign\b",
    r"\bholdout\b",
    r"\bbenchmark\b",
    r"\bsynthetic\b",
    r"\bscenario\b",
    r"\b(?:dev|hard|hold)-\d{2}\b",
    r"\b[dfh]\d{2}\b",
]
# Prose may say "clean" (a clean-catch sample), "synthetic", or "benchmark" (generated CV paper titles); only paths
# and metadata may not.
PROSE = (r"\bclean\b", r"\bsynthetic\b", r"\bbenchmark\b", r"\b[dfh]\d{2}\b")
TEXT_WORDS = [w for w in WORDS if w not in PROSE]
SHINGLE = 6


def _names() -> list[str]:
    return sorted({*DEFECTS, *WORLD_DEFECTS, *TRAPS, *WORLD_TRAPS, *CHECKS}, key=len, reverse=True)


@cache
def _patterns(text: bool) -> re.Pattern:
    names = [re.escape(name) for name in _names()]
    return re.compile("|".join([*(TEXT_WORDS if text else WORDS), *names]), re.IGNORECASE)


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


@cache
def _note_shingles() -> frozenset[tuple[str, ...]]:
    found = set()
    for spec in SPECS:
        words = _words(spec.note)
        found |= {tuple(words[i : i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}
    return frozenset(found)


def _hits(where: str, text: str, pattern: re.Pattern) -> list[str]:
    return [f"{where}: {m.group(0)!r}" for m in pattern.finditer(text)]


def scan_pdf(pdf: Path, root: Path) -> list[str]:
    relative = pdf.relative_to(root).as_posix()
    found = _hits(f"{relative} path", relative.replace("_", " "), _patterns(False))
    found += _hits(f"{relative} path", relative, _patterns(False))
    with pymupdf.open(pdf) as doc:
        meta = doc.metadata or {}
        for field in METADATA:
            value = meta.get(field) or ""
            if field == "subject" and value in ("", SYNTHETIC_NOTICE):
                continue
            if field == "producer" and value.startswith("ReportLab PDF Library"):
                continue
            if field == "title" and value == pdf.stem:
                continue
            if value and value not in ("(anonymous)", "(unspecified)"):
                found.append(f"{relative} metadata {field}: {value!r}")
        if xmp := doc.get_xml_metadata():
            found.append(f"{relative} XMP metadata present: {xmp[:80]!r}")
        if doc.embfile_count():
            found.append(f"{relative}: {doc.embfile_count()} embedded file(s)")
        words: list[str] = []
        for number, page in enumerate(doc, 1):
            where = f"{relative} page {number}"
            found += [f"{where}: annotation {a.type[1]}" for a in page.annots()]
            found += [f"{where}: link {link.get('uri') or link.get('file')}" for link in page.get_links()]
            text = page.get_text()
            found += _hits(where, text, _patterns(True))
            words += _words(text)
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        if span["text"].strip() and (span["color"] == 0xFFFFFF or span["size"] < 4):
                            found.append(f"{where}: hidden text {span['text'][:60]!r}")
    shingles = {tuple(words[i : i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}
    found += [f"{relative}: scenario note text {' '.join(s)!r}" for s in sorted(shingles & _note_shingles())[:3]]
    return found


def _scan_one(args: tuple[Path, Path]) -> list[str]:
    return scan_pdf(*args)


def scan(binders: Iterable[Path], workers: int = 8) -> list[str]:
    """Scan data/<split>/<id>/binder folders; returns one message per leak."""
    jobs = [(pdf, root) for root in binders for pdf in sorted(root.rglob("*")) if pdf.is_file()]
    stray = [f"{p.relative_to(r).as_posix()}: not a PDF" for p, r in jobs if p.suffix.lower() != ".pdf"]
    pdfs = [(p, r) for p, r in jobs if p.suffix.lower() == ".pdf"]
    with ProcessPoolExecutor(workers) as pool:
        return stray + [hit for hits in pool.map(_scan_one, pdfs, chunksize=16) for hit in hits]


def binder_roots(data: Path) -> list[Path]:
    """Every binder folder, and a check that nothing but binder/ sits beside it."""
    roots = []
    for split in SPLITS:
        for case in sorted((data / split).iterdir()):
            roots.append(case / "binder")
    return roots


def stray_files(data: Path) -> list[str]:
    """Answer keys or notes left in a split folder, next to the binders."""
    return [
        path.relative_to(data).as_posix()
        for split in SPLITS
        for path in sorted((data / split).rglob("*"))
        if path.is_file() and "binder" not in path.relative_to(data / split).parts[1:2]
    ]


def main() -> None:
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
    problems = [f"stray file: {p}" for p in stray_files(data)] + scan(binder_roots(data))
    print("\n".join(problems) or "no leaks")
    raise SystemExit(1 if problems else 0)


if __name__ == "__main__":
    main()

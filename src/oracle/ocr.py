"""Scanned records: give image-only PDFs an invisible text layer from local OCR so every reader sees the same text."""

import hashlib
import json
import threading
from pathlib import Path

import pymupdf

DPI = 330
_engine = None
_lock = threading.Lock()


def recognize(png: bytes) -> list[list]:
    """Lines as [x0, y0, x1, y1, text] in image pixels."""
    global _engine
    with _lock:
        if _engine is None:
            from rapidocr_onnxruntime import RapidOCR

            _engine = RapidOCR()
        result, _ = _engine(png)
    return [[*box[0], *box[2], text] for box, text, _ in result or []]


def is_image_only(pdf: pymupdf.Document) -> bool:
    return len(pdf) > 0 and not any(page.get_text().strip() for page in pdf)


def read_page(page: pymupdf.Page, cache: Path) -> list[list]:
    pixmap = page.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY)
    png = pixmap.tobytes("png")
    path = cache / f"{hashlib.sha256(png).hexdigest()}.json"
    if path.exists():
        return json.loads(path.read_text())
    lines = recognize(png)
    cache.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(lines))
    return lines


def needs_text_layer(path: Path) -> bool:
    with pymupdf.open(path) as pdf:
        return not pdf.needs_pass and is_image_only(pdf)


def scanned(root: Path) -> list[Path]:
    """The PDFs under root that still have no text layer."""
    return [pdf for pdf in sorted(root.rglob("*.pdf")) if pdf.is_file() and needs_text_layer(pdf)]


def add_text_layer(path: Path, cache: Path) -> bool:
    """Rewrite one PDF in place with OCR text hidden under its page images; False if it already has text."""
    with pymupdf.open(path) as pdf:
        if pdf.needs_pass or not is_image_only(pdf):
            return False
        for page in pdf:
            scale = 72 / DPI
            for x0, y0, _x1, y1, text in read_page(page, cache):
                size = max(4.0, (y1 - y0) * scale * 0.8)
                page.insert_text((x0 * scale, y1 * scale), text, fontsize=size, render_mode=3)
        pdf.save(path.with_suffix(".tmp"), garbage=3, deflate=True)
    path.with_suffix(".tmp").replace(path)
    return True


def add_text_layers(root: Path, cache: Path) -> list[str]:
    return [
        pdf.relative_to(root).as_posix()
        for pdf in sorted(root.rglob("*.pdf"))
        if pdf.is_file() and add_text_layer(pdf, cache)
    ]

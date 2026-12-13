"""Scanned copies: some paper records reach the binder as page images with no text layer."""

import random
from pathlib import Path

import pymupdf

from oracle.documents import (
    Document,
    EquipmentCalibration,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    LabCertificate,
    ProtocolSignaturePage,
)
from oracle.synth.render import SYNTHETIC_NOTICE

PAPER = (Form1572, FinancialDisclosure, ProtocolSignaturePage, LabCertificate, EquipmentCalibration, GcpCertificate)


def scanned(seed: int, docs: list[Document], count: int) -> list[Document]:
    paper = sorted((d for d in docs if isinstance(d.facts, PAPER)), key=lambda d: d.path)
    return random.Random(f"{seed}:scans").sample(paper, k=min(count, len(paper)))


def rasterize(path: Path, dpi: int = 110) -> None:
    """Replace a PDF with grayscale page images, as a flatbed scan would."""
    with pymupdf.open(path) as source:
        scan = pymupdf.open()
        for page in source:
            pixmap = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
            scan.new_page(width=page.rect.width, height=page.rect.height).insert_image(page.rect, pixmap=pixmap)
    scan.set_metadata({"title": path.stem, "subject": SYNTHETIC_NOTICE, "producer": "", "creator": ""})
    scan.save(path, garbage=4, deflate=True, no_new_id=True)
    scan.close()

"""Which protocol tests a laboratory's ranges sheet must cover, and which tests a Certificate of Waiver cannot.

CMS: a Certificate of Waiver is issued to a laboratory that performs only waived tests; nonwaived moderate and high
complexity testing needs a Certificate of Compliance or Accreditation, and the certificate must be for the most
complex category performed (docs/research/verified/clia-certificate-types.md). The table below is a model
simplification: these chemistry and hematology analytes are treated as nonwaived analyzer tests.
"""

from dataclasses import dataclass

from oracle.binder import Binder, same_lab_name
from oracle.documents import LabCertificate, LabNormalRanges

NONWAIVED = frozenset(
    {"wbc", "platelets", "hematocrit", "sodium", "potassium", "creatinine", "alt", "ast", "total bilirubin"}
)
ALIASES = {
    "white blood cell count": "wbc",
    "white blood cells": "wbc",
    "platelet count": "platelets",
    "serum creatinine": "creatinine",
    "alanine aminotransferase": "alt",
    "aspartate aminotransferase": "ast",
    "bilirubin": "total bilirubin",
    "hgb": "hemoglobin",
}


def key(analyte: str) -> str:
    text = " ".join(analyte.lower().split())
    return ALIASES.get(text, text)


@dataclass(frozen=True)
class Gap:
    lab_name: str
    tests: tuple[str, ...]
    path: str


def ranges_gaps(b: Binder) -> list[Gap]:
    """Protocol tests missing from the ranges sheet of the laboratory that runs them."""
    if not b.protocol:
        return []
    protocol = b.protocol[1]
    ranges = b.of(LabNormalRanges)
    gaps, local = [], []
    for _, lab in b.labs:
        docs = [(d, f) for d, f in ranges if same_lab_name(lab.name, f.laboratory_name)]
        if not docs:
            continue
        covered = {key(a) for _, f in docs for a in f.analytes}
        if protocol.central_laboratory and same_lab_name(protocol.central_laboratory, lab.name):
            missing = [t for t in protocol.central_lab_tests if key(t) not in covered]
            if missing:
                gaps.append(Gap(lab.name, tuple(missing), docs[0][0].path))
        else:
            local.append(
                (len(covered & {key(t) for t in protocol.local_lab_tests}), lab.name, docs[0][0].path, covered)
            )
    if local and protocol.local_lab_tests:
        overlap, name, path, covered = max(local, key=lambda row: row[0])
        missing = [t for t in protocol.local_lab_tests if key(t) not in covered]
        if overlap and missing:
            gaps.append(Gap(name, tuple(missing), path))
    return gaps


def waiver_gaps(b: Binder) -> list[Gap]:
    """Laboratories on a Certificate of Waiver whose ranges cover a nonwaived protocol test."""
    if not b.protocol:
        return []
    protocol = b.protocol[1]
    required = {key(t) for t in [*protocol.local_lab_tests, *protocol.central_lab_tests]} & NONWAIVED
    gaps = []
    for _, lab in b.labs:
        waivers = [
            d
            for d, f in b.of(LabCertificate)
            if f.certifier == "CLIA" and f.certificate_type == "waiver" and same_lab_name(lab.name, f.laboratory.name)
        ]
        covered = {
            key(a) for _, f in b.of(LabNormalRanges) if same_lab_name(lab.name, f.laboratory_name) for a in f.analytes
        }
        if waivers and (tests := sorted(required & covered)):
            gaps.append(Gap(lab.name, tuple(tests), waivers[0].path))
    return gaps

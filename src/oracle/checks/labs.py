"""Laboratories named on Form 1572 section 4: certification and normal ranges."""

from collections.abc import Iterator

from oracle.binder import Binder, lab_key, same_address, same_lab_name
from oracle.clia import ranges_gaps, waiver_gaps
from oracle.context import AuditContext
from oracle.documents import LabCertificate, LabNormalRanges
from oracle.findings import Finding


def check(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    yield from protocol_labs(b)
    for gap in ranges_gaps(b):
        yield Finding(
            check="lab.normal_ranges_incomplete",
            subject=f"lab:{lab_key(gap.lab_name)}",
            message=f"Ranges for {gap.lab_name} omit protocol test(s) {', '.join(gap.tests)}",
            evidence=[gap.path, b.protocol[0].path],
        )
    for gap in waiver_gaps(b):
        yield Finding(
            check="lab.certificate_type_insufficient",
            subject=f"lab:{lab_key(gap.lab_name)}",
            message=f"{gap.lab_name} holds a Certificate of Waiver but runs nonwaived test(s) {', '.join(gap.tests)}",
            evidence=[gap.path, b.protocol[0].path],
        )
    yield from unknown_ranges(b)
    certs = [(d, f) for d, f in b.of(LabCertificate) if f.laboratory]
    normals = b.of(LabNormalRanges)
    for form_path, lab in b.labs:
        subject = f"lab:{lab_key(lab.name)}"
        by_name = [(d, f) for d, f in certs if same_lab_name(lab.name, f.laboratory.name)]
        by_address = [(d, f) for d, f in certs if same_address(lab.address, f.laboratory.address)]
        matched = by_name if lab.address is None else [pair for pair in by_name if pair in by_address]
        if matched:
            for doc, cert in matched:
                lapse = ctx.lapse(
                    cert.expiration_date,
                    lapsed="lab.certificate_expired",
                    soon="lab.certificate_expiring_soon",
                    subject=subject,
                    what=f"{cert.certifier or 'Lab'} certificate for {lab.name}",
                    evidence=[doc.path],
                )
                if lapse:
                    yield lapse
        elif by_name or by_address:
            seen = by_name or by_address
            yield Finding(
                check="lab.identity_mismatch",
                subject=subject,
                message=f"Form 1572 lists {lab.name} but the closest certificate names "
                f"{seen[0][1].laboratory.name} at a different {'address' if by_name else 'name'}",
                evidence=[form_path, *(d.path for d, _ in seen)],
            )
        else:
            yield Finding(
                check="lab.certificate_missing",
                subject=subject,
                message=f"No CLIA/CAP certificate for {lab.name}",
                evidence=[form_path],
            )
        if not any(same_lab_name(lab.name, f.laboratory_name) for _, f in normals):
            yield Finding(
                check="lab.normal_ranges_missing",
                subject=subject,
                message=f"No normal ranges for {lab.name}",
                evidence=[form_path],
            )


def unknown_ranges(b: Binder) -> Iterator[Finding]:
    known = [lab.name for _, lab in b.labs] + [f.laboratory.name for _, f in b.of(LabCertificate) if f.laboratory]
    if b.protocol and b.protocol[1].central_laboratory:
        known.append(b.protocol[1].central_laboratory)
    for doc, ranges in b.of(LabNormalRanges):
        name = ranges.laboratory_name
        if name and not any(same_lab_name(name, other) for other in known):
            yield Finding(
                check="lab.normal_ranges_wrong_lab",
                subject=f"lab:{lab_key(name)}",
                message=f"Normal ranges are for {name}, which no other record in the binder names",
                evidence=[doc.path],
            )


def protocol_labs(b: Binder) -> Iterator[Finding]:
    if not (b.under_ind and b.form_1572 and b.protocol and b.protocol[1].central_laboratory):
        return
    central = b.protocol[1].central_laboratory
    if not any(lab.name and same_lab_name(central, lab.name) for lab in b.form_1572[1].laboratories):
        yield Finding(
            check="form1572.lab_not_listed",
            subject=f"lab:{lab_key(central)}",
            message=f"The protocol sends samples to {central}, which is not listed in Form 1572 section 4",
            evidence=[b.protocol[0].path, b.form_1572[0].path],
        )

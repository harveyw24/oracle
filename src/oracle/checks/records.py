"""Start-up record checks: IRB roster, advertisements, agreements, unblinding, system training and the IP label."""

from collections.abc import Iterator

from oracle.binder import Binder, person_key, roster_gaps, system_duties
from oracle.context import AuditContext
from oracle.documents import IpLabel, SystemTrainingLog, UnblindingProcedure
from oracle.findings import Finding

STUDY = "study"


def check(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    yield from _irb_roster(b)
    yield from _advertisements(b)
    yield from _agreements(b)
    yield from _blinding(b)
    yield from _system_training(b, ctx)
    yield from _label(b)


def _irb_roster(b: Binder) -> Iterator[Finding]:
    if b.roster and (gaps := roster_gaps(b.roster[1].members)):
        yield Finding(
            check="irb.composition_invalid",
            subject=STUDY,
            message=f"IRB roster shows {'; '.join(gaps)}",
            evidence=[b.roster[0].path],
        )


def _advertisements(b: Binder) -> Iterator[Finding]:
    if b.advertisements:
        yield Finding(
            check="advertisement.not_irb_approved",
            subject=STUDY,
            message="Advertisement without IRB approval of its current version: "
            + ", ".join(d.path for d, _ in b.advertisements),
            evidence=[d.path for d, _ in b.advertisements],
        )


def _agreements(b: Binder) -> Iterator[Finding]:
    if not b.start_up_file:
        return
    if not b.agreements:
        yield Finding(check="agreement.cta_missing", subject=STUDY, message="No clinical trial agreement found")
        return
    executed = [
        d
        for d, f in b.agreements
        if f.institution_signature
        and f.institution_signature.signed
        and f.counterparty_signature
        and f.counterparty_signature.signed
    ]
    if not executed:
        yield Finding(
            check="agreement.cta_not_executed",
            subject=STUDY,
            message="The clinical trial agreement on file is not signed by both parties",
            evidence=[d.path for d, _ in b.agreements],
        )


def _blinding(b: Binder) -> Iterator[Finding]:
    if b.start_up_file and b.blinded and not b.of(UnblindingProcedure):
        yield Finding(
            check="blinding.emergency_procedure_missing",
            subject=STUDY,
            message="The protocol describes a blinded study but no emergency unblinding procedure is on file",
            evidence=[b.protocol[0].path],
        )


def _system_training(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    if not b.start_up_file:
        return
    logs = b.of(SystemTrainingLog)
    for entry in b.delegated(ctx.activation_date):
        key = person_key(entry.name)
        subject = f"person:{key}"
        for system in system_duties(entry.tasks):
            rows = [
                (d.path, row)
                for d, log in logs
                for row in log.entries
                if row.system == system and row.name and person_key(row.name) == key
            ]
            if not rows:
                yield Finding(
                    check="training.system_missing",
                    subject=subject,
                    message=f"{entry.name} is delegated {system} tasks but has no {system} training record",
                    evidence=[d.path for d, _ in logs],
                )
            elif late := [
                (p, r)
                for p, r in rows
                if r.access_granted_date and r.training_date and r.access_granted_date < r.training_date
            ]:
                path, row = late[0]
                yield Finding(
                    check="training.system_after_access",
                    subject=subject,
                    message=f"{entry.name} had {system} access on {row.access_granted_date}; "
                    f"training is dated {row.training_date}",
                    evidence=[path],
                    blocks_on=row.access_granted_date,
                )


def _label(b: Binder) -> Iterator[Finding]:
    if not b.under_ind:
        return
    bad = [d.path for d, f in b.of(IpLabel) if f.caution_statement is False]
    if bad:
        yield Finding(
            check="ip_label.caution_statement_missing",
            subject=STUDY,
            message="The sample investigational product label omits the federal caution statement",
            evidence=bad,
        )

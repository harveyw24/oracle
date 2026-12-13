"""Start-up record checks: IRB roster, advertisements, agreements, unblinding, system training, the IP label, the
sponsor's delegation task matrix and the IP accountability ledger."""

from collections.abc import Iterator

from oracle.binder import (
    Binder,
    credential_gaps,
    known_people,
    late_deviation_reports,
    ledger_break,
    person_key,
    receipt_gap,
    roster_gaps,
    sponsor_task_roles,
    system_duties,
    tasks_outside_sponsor_matrix,
    undelegated_entries,
)
from oracle.context import AuditContext
from oracle.documents import (
    ActivityLog,
    DelegationTaskMatrix,
    DeviationLog,
    IpAccountabilityLog,
    IpLabel,
    IrbCorrespondenceLog,
    ShipmentRecord,
    SystemTrainingLog,
    UnblindingProcedure,
)
from oracle.findings import Finding
from oracle.sponsor import credential_requirements, deviation_window

STUDY = "study"


def check(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    yield from _irb_roster(b)
    yield from _advertisements(b)
    yield from _agreements(b)
    yield from _blinding(b)
    yield from _system_training(b, ctx)
    yield from _label(b)
    yield from _sponsor_matrix(b, ctx)
    yield from _accountability(b)
    yield from _deviation_reports(b, ctx)
    yield from _task_credentials(b, ctx)
    yield from _activity_logs(b)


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


def _sponsor_matrix(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    matrices = b.of(DelegationTaskMatrix)
    allowed = sponsor_task_roles([matrix for _, matrix in matrices])
    if not allowed or not b.delegation_log:
        return
    for entry in b.delegated(ctx.activation_date):
        if codes := tasks_outside_sponsor_matrix(entry, allowed):
            yield Finding(
                check="delegation.task_not_permitted_by_sponsor",
                subject=f"person:{person_key(entry.name)}",
                message=f"{entry.name} ({entry.role}) is delegated task(s) {', '.join(codes)}, which the sponsor task "
                "matrix gives to other roles",
                evidence=[b.delegation_log[0].path, matrices[0][0].path],
            )


def _accountability(b: Binder) -> Iterator[Finding]:
    shipments = [shipment for _, shipment in b.of(ShipmentRecord)]
    for doc, log in b.of(IpAccountabilityLog):
        if broken := ledger_break(log):
            yield Finding(
                check="ip.accountability_balance_mismatch",
                subject=STUDY,
                message=f"IP accountability record does not reconcile: {broken.on} balance {broken.recorded}, "
                f"expected {broken.expected}",
                evidence=[doc.path],
            )
        if gap := receipt_gap(log, shipments):
            yield Finding(
                check="ip.accountability_receipt_mismatch",
                subject=STUDY,
                message=f"IP accountability record does not reconcile: received {gap[0]} on the record, {gap[1]} on "
                "the shipment receipts",
                evidence=[doc.path],
            )


def _deviation_reports(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    window = deviation_window(b.documents)
    logs = b.of(DeviationLog)
    if not window or not logs:
        return
    correspondence = b.of(IrbCorrespondenceLog)
    for late in late_deviation_reports([log for _, log in logs], [log for _, log in correspondence], window, ctx.as_of):
        yield Finding(
            check="deviation.irb_submission_overdue",
            subject=f"deviation:{late.reference}",
            message=late.message,
            evidence=[logs[0][0].path, (correspondence or logs)[0][0].path],
        )


def _task_credentials(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    if not b.delegation_log:
        return
    for gap in credential_gaps(b.documents, credential_requirements(b.documents), ctx.activation_date):
        yield Finding(
            check="training.task_credential_lapsed",
            subject=f"person:{gap.key}",
            message=gap.message,
            evidence=[b.delegation_log[0].path, gap.path or b.delegation_log[0].path],
        )


def _activity_logs(b: Binder) -> Iterator[Finding]:
    logs = b.of(ActivityLog)
    if not logs or not b.delegation_log:
        return
    matrices = [matrix for _, matrix in b.of(DelegationTaskMatrix)]
    for found in undelegated_entries(logs, b.delegation_log[1], matrices, known_people(b.documents)):
        yield Finding(
            check="delegation.log_entry_not_delegated",
            subject=f"person:{found.key}",
            message=found.message,
            evidence=[found.log_path, b.delegation_log[0].path],
            blocks_on=found.first,
        )

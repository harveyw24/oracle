"""Delegation of authority, GCP training and protocol training for delegated staff."""

from collections.abc import Iterator
from datetime import date

from oracle.binder import Binder, person_key, same_version
from oracle.context import AuditContext, months_before
from oracle.documents import INVESTIGATOR_ROLES, INVESTIGATOR_TASKS, DelegationEntry, GcpCertificate, TrainingLog
from oracle.findings import Finding


def check(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    for subject, known, claimed, path in b.name_conflicts:
        yield Finding(
            check="identity.staff_name_mismatch",
            subject=subject,
            message=f"{known} is on file, but a record names {claimed}",
            evidence=[path],
        )
    if not b.delegation_log:
        yield Finding(check="delegation.log_missing", subject="study", message="No delegation of authority log found")
        return
    log_path = b.delegation_log[0].path
    for entry in b.delegated(ctx.activation_date):
        subject = f"person:{person_key(entry.name)}"
        if not entry.pi_authorized:
            pending = ctx.authorization_pending(entry.start_date)
            yield Finding(
                check="delegation.pi_authorization_pending" if pending else "delegation.pi_authorization_missing",
                subject=subject,
                message=f"Delegation of {entry.name} has no PI authorization"
                + (f" yet ({ctx.as_of - entry.start_date} since start)" if pending else ""),
                evidence=[log_path],
            )
        elif entry.pi_authorized_on and entry.start_date and entry.start_date < entry.pi_authorized_on:
            yield Finding(
                check="delegation.authorized_after_start",
                subject=subject,
                message=f"{entry.name} starts delegated duties on {entry.start_date} but the PI authorized them on "
                f"{entry.pi_authorized_on}",
                evidence=[log_path],
                blocks_on=entry.start_date,
            )
        if entry.role not in INVESTIGATOR_ROLES and (tasks := sorted(INVESTIGATOR_TASKS & set(entry.tasks))):
            yield Finding(
                check="delegation.task_outside_role",
                subject=subject,
                message=f"{entry.name} ({entry.role}) is delegated investigator-only task(s) {', '.join(tasks)}",
                evidence=[log_path],
            )
        yield from _gcp(b, ctx, entry, subject)
        yield from _protocol_training(b, entry, subject, log_path)


def _gcp(b: Binder, ctx: AuditContext, entry: DelegationEntry, subject: str) -> Iterator[Finding]:
    key = person_key(entry.name)
    certs = [(d, f) for d, f in b.of(GcpCertificate) if f.person_name and person_key(f.person_name) == key]
    if not certs:
        yield Finding(check="training.gcp_missing", subject=subject, message=f"No GCP certificate for {entry.name}")
        return

    def expires(cert: GcpCertificate) -> date | None:
        if cert.expiration_date or not (cert.completion_date and ctx.gcp_validity_months):
            return cert.expiration_date
        return months_before(cert.completion_date, -ctx.gcp_validity_months)

    doc, best = max(certs, key=lambda pair: expires(pair[1]) or date.min)
    lapse = ctx.lapse(
        expires(best),
        lapsed="training.gcp_expired",
        soon="training.gcp_expiring_soon",
        subject=subject,
        what=f"GCP training for {entry.name}",
        evidence=[doc.path],
    )
    if lapse:
        yield lapse


def _protocol_training(b: Binder, entry: DelegationEntry, subject: str, log_path: str) -> Iterator[Finding]:
    key = person_key(entry.name)
    records = [
        (d.path, row) for d, log in b.of(TrainingLog) for row in log.entries if row.name and person_key(row.name) == key
    ]
    if not records:
        yield Finding(
            check="training.protocol_missing",
            subject=subject,
            message=f"No protocol training record for {entry.name}",
            evidence=[log_path],
        )
        return
    paths = sorted({path for path, _ in records})
    current = b.current_protocol_version
    if current and not any(same_version(row.protocol_version, current) for _, row in records):
        trained = ", ".join(sorted({row.protocol_version or "unknown" for _, row in records}))
        yield Finding(
            check="training.protocol_version_outdated",
            subject=subject,
            message=f"{entry.name} trained on protocol version {trained}; current is {current}",
            evidence=paths,
        )
    dates = [row.training_date for _, row in records if row.training_date]
    if dates and entry.start_date and min(dates) > entry.start_date:
        yield Finding(
            check="training.after_delegation_start",
            subject=subject,
            message=f"{entry.name} was delegated from {entry.start_date} but first trained {min(dates)}",
            evidence=[log_path, *paths],
            blocks_on=entry.start_date,
        )
    for _, row in records:
        if row.training_date and (approval := b.amendment_approval(row.protocol_version)):
            if row.training_date < approval[1]:
                yield Finding(
                    check="training.before_irb_approval",
                    subject=subject,
                    message=f"{entry.name} trained on protocol version {row.protocol_version} on "
                    f"{row.training_date}; the IRB approved it on {approval[1]}",
                    evidence=[log_path, *paths, approval[0].path],
                    blocks_on=approval[1],
                )
                break

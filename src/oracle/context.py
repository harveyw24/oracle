from datetime import date, timedelta

from pydantic import BaseModel, model_validator

from oracle.definitions import CV_MONTHS, GCP_MONTHS, WARNING_DAYS
from oracle.findings import Finding


class AuditContext(BaseModel):
    as_of: date
    activation_date: date
    warning_days: int = WARNING_DAYS
    cv_max_age_months: int | None = CV_MONTHS
    gcp_validity_months: int | None = GCP_MONTHS
    authorization_grace_days: int = 30

    @model_validator(mode="after")
    def _activation_not_before_audit(self) -> AuditContext:
        if self.activation_date < self.as_of:
            raise ValueError("activation_date must be on or after as_of")
        return self

    def authorization_pending(self, start: date | None) -> bool:
        """An entry started within the grace window still waits for initials; an older one was neglected."""
        return start is not None and 0 <= (self.as_of - start).days <= self.authorization_grace_days

    def lapse(
        self,
        expires: date | None,
        *,
        lapsed: str,
        soon: str,
        subject: str,
        what: str,
        evidence: list[str],
    ) -> Finding | None:
        """A record is valid through its expiration date; it lapses if that is before activation."""
        if expires is None:
            return None
        if expires < self.activation_date:
            when = "has expired" if expires < self.as_of else "expires before planned activation"
            return Finding(
                check=lapsed,
                subject=subject,
                message=f"{what} {when} ({expires})",
                evidence=evidence,
                blocks_on=expires,
            )
        if expires < self.activation_date + timedelta(days=self.warning_days):
            return Finding(
                check=soon,
                subject=subject,
                message=f"{what} expires {expires}, within {self.warning_days} days of activation",
                evidence=evidence,
                blocks_on=expires,
            )
        return None


def months_before(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return day.replace(year=year, month=month + 1, day=min(day.day, 28))

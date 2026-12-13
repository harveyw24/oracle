from datetime import date
from enum import IntEnum

from pydantic import BaseModel


class Tier(IntEnum):
    P0 = 0
    P1 = 1
    P2 = 2
    P3 = 3


TIER_MEANING = {
    Tier.P0: "Regulatory gate: the trial cannot start at this site",
    Tier.P1: "Activation gate: sponsor will not activate the site",
    Tier.P2: "Fix before first participant: material gap or inconsistency",
    Tier.P3: "Warning: expiring soon or hygiene",
}


class CheckSpec(BaseModel):
    id: str
    tier: Tier
    title: str


def _specs(*rows: tuple[str, Tier, str]) -> dict[str, CheckSpec]:
    return {id: CheckSpec(id=id, tier=tier, title=title) for id, tier, title in rows}


CHECKS = _specs(
    ("irb.approval_missing", Tier.P0, "No IRB approval letter for the protocol"),
    ("irb.protocol_version_not_approved", Tier.P0, "IRB approval does not cover the current protocol version"),
    ("irb.consent_version_not_approved", Tier.P0, "Consent form in use is not an IRB-approved version"),
    ("irb.approval_expired", Tier.P0, "IRB approval lapses before planned activation"),
    ("irb.site_mismatch", Tier.P0, "IRB approval is for a different site"),
    ("form1572.missing", Tier.P0, "Form FDA 1572 missing for an IND study"),
    ("form1572.unsigned", Tier.P0, "Form FDA 1572 not signed or not dated"),
    ("form1572.signer_mismatch", Tier.P0, "Form FDA 1572 signed by someone other than the section 1 investigator"),
    ("form1572.protocol_mismatch", Tier.P0, "Form FDA 1572 is for a different protocol"),
    ("protocol.missing", Tier.P1, "Protocol not in binder"),
    ("protocol.signature_missing", Tier.P1, "No PI-signed signature page for the current protocol version"),
    ("pi.identity_mismatch", Tier.P1, "Records disagree on who the principal investigator is"),
    ("form1572.subinvestigator_not_listed", Tier.P1, "Sub-investigator on delegation log not listed on Form 1572"),
    ("form1572.lab_not_listed", Tier.P1, "Laboratory named in the protocol is not listed on Form 1572"),
    ("cv.missing", Tier.P1, "Investigator CV missing"),
    ("license.missing", Tier.P1, "Investigator medical license missing"),
    ("license.expired", Tier.P1, "Medical license expired or expires before activation"),
    ("license.state_mismatch", Tier.P1, "Medical license is not for the site's state"),
    ("financial_disclosure.missing", Tier.P1, "Investigator financial disclosure missing"),
    ("delegation.log_missing", Tier.P1, "Delegation of authority log missing"),
    ("delegation.pi_authorization_missing", Tier.P1, "Delegation log entry lacks PI authorization"),
    ("delegation.authorized_after_start", Tier.P1, "Delegated duties start before the PI authorized them"),
    ("delegation.task_outside_role", Tier.P1, "Investigator-only task delegated to staff who are not investigators"),
    ("training.gcp_missing", Tier.P1, "GCP training certificate missing for delegated staff"),
    ("training.protocol_missing", Tier.P1, "No protocol training record for delegated staff"),
    ("lab.certificate_missing", Tier.P1, "Laboratory certification missing"),
    ("lab.certificate_type_insufficient", Tier.P1, "Laboratory holds a Certificate of Waiver but runs nonwaived tests"),
    ("lab.certificate_expired", Tier.P1, "Laboratory certification expired or expires before activation"),
    ("training.gcp_expired", Tier.P2, "GCP training expired or expires before activation"),
    ("training.protocol_version_outdated", Tier.P2, "Protocol training is on a superseded version"),
    ("training.after_delegation_start", Tier.P2, "Protocol training dated after delegated duties began"),
    ("training.before_irb_approval", Tier.P2, "Training on an amendment dated before the IRB approved it"),
    ("identity.staff_name_mismatch", Tier.P2, "A staff record names someone who nearly matches a delegated person"),
    ("lab.normal_ranges_wrong_lab", Tier.P2, "Normal ranges are for a laboratory no other record names"),
    ("lab.normal_ranges_incomplete", Tier.P2, "Normal ranges omit a test the protocol assigns to the laboratory"),
    ("lab.normal_ranges_missing", Tier.P2, "Laboratory normal ranges missing"),
    ("lab.identity_mismatch", Tier.P2, "Laboratory on Form 1572 does not match its certificate"),
    ("equipment.calibration_missing", Tier.P2, "Required equipment has no calibration record"),
    ("equipment.calibration_overdue", Tier.P2, "Equipment calibration overdue by activation"),
    ("equipment.id_mismatch", Tier.P2, "Calibration record does not match an inventoried asset"),
    ("form1572.irb_mismatch", Tier.P2, "IRB on Form 1572 differs from the approving IRB"),
    ("ib.missing", Tier.P2, "Investigator's Brochure missing"),
    ("delegation.pi_authorization_pending", Tier.P3, "Delegation entry awaits PI authorization, recently started"),
    ("irb.approval_expiring_soon", Tier.P3, "IRB approval expires soon after activation"),
    ("license.expiring_soon", Tier.P3, "Medical license expires soon after activation"),
    ("lab.certificate_expiring_soon", Tier.P3, "Laboratory certification expires soon after activation"),
    ("training.gcp_expiring_soon", Tier.P3, "GCP training expires soon after activation"),
    ("equipment.calibration_due_soon", Tier.P3, "Equipment calibration due soon after activation"),
    ("document.version_missing", Tier.P3, "Versioned document lacks a version or a version date"),
    ("cv.stale", Tier.P3, "CV older than the sponsor's currency window"),
    ("cv.unsigned", Tier.P3, "CV not signed and dated"),
)


class Finding(BaseModel):
    check: str
    subject: str
    message: str
    evidence: list[str] = []
    blocks_on: date | None = None

    @property
    def tier(self) -> Tier:
        return CHECKS[self.check].tier


def rank(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: (f.tier, f.blocks_on or date.min, f.check, f.subject))

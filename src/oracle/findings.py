from datetime import date

from pydantic import BaseModel

from oracle.definitions import CHECKS, Tier

TIER_MEANING = {
    Tier.P0: "Regulatory gate: the trial cannot start at this site",
    Tier.P1: "Activation gate: sponsor will not activate the site",
    Tier.P2: "Fix before first participant: material gap or inconsistency",
    Tier.P3: "Warning: expiring soon or hygiene",
}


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

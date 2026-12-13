"""Defect-overlap lint (W-04): two defects, or a defect and a trap, must not touch the same record.

Each defect and trap declares the record slots it edits as dotted claims. Two claims overlap when they are equal or
one is an ancestor of the other, so `form1572` overlaps `form1572.lab.central_lab`. `{t}` is the item's target.
A leading `?` marks a claim that only reads the record, so two readers never conflict.
Overlaps hide a finding (a lab alias on the lab whose address is wrong) or crash a defect that needs the record
another one removed, and the truth replay only notices after the damage is done.
"""

from itertools import combinations

from oracle.synth.defects import DEFECTS, TRAPS, WORLD_DEFECTS, WORLD_TRAPS
from oracle.synth.truth import defects as held_out

CLAIMS: dict[str, tuple[str, ...]] = {
    "drop_irb_approval": ("irb",),
    "irb_ack_only": ("irb.amendment",),
    "irb_old_protocol": ("irb.amendment",),
    "consent_amendment_not_approved": ("irb.amendment",),
    "irb_conditional_amendment": ("irb.amendment",),
    "training_before_amendment_approval": ("?irb.amendment", "training.{t}"),
    "consent_unapproved": ("consent.current", "irb.amendment"),
    "irb_continuing_review_missing": ("irb.expiry",),
    "irb_expiring": ("irb.expiry",),
    "irb_wrong_site": ("irb.site",),
    "irb_other_site_letter": ("irb.site",),
    "conditional_before_final": ("irb.initial_history",),
    "amendment_pending": (
        "irb.amendment",
        "consent.current",
        "protocol.current",
        "protocol.signature",
        "training",
    ),
    "drop_protocol_sig": ("protocol.signature",),
    "drop_protocol": ("protocol.current", "protocol.history"),
    "drop_version_date": ("version.{t}",),
    "drop_ib": ("ib", "version.ib"),
    "drop_1572": ("form1572",),
    "unsign_1572": ("form1572.signature",),
    "form1572_signed_by_other": ("form1572.signature",),
    "form1572_former_pi": ("form1572.signature", "form1572.pi"),
    "form1572_drop_subi": ("form1572.sub.{t}",),
    "form1572_wrong_irb": ("form1572.irb",),
    "form1572_wrong_protocol": ("form1572.protocol",),
    "form1572_drop_lab": ("form1572.lab.{t}",),
    "unsigned_1572_copy": ("form1572.copies",),
    "misleading_1572_filename": ("form1572.filename",),
    "staff_turnover": ("form1572.sub.newcomer", "newcomer", "training.newcomer", "fd.newcomer"),
    "drop_cv": ("cv.{t}",),
    "unsign_cv": ("cv.{t}",),
    "stale_cv": ("cv.{t}",),
    "drop_license": ("license.{t}",),
    "license_expired": ("license.{t}",),
    "license_expiring": ("license.{t}",),
    "license_expires_on_activation": ("license.{t}",),
    "license_wrong_state": ("license.{t}",),
    "drop_financial_disclosure": ("fd.{t}",),
    "drop_delegation_log": ("doa",),
    "delegation_unauthorized": ("doa.auth.{t}", "doa.start.{t}", "training.{t}"),
    "delegation_authorized_late": ("doa.auth.{t}",),
    "delegation_pending": ("doa.auth.{t}", "doa.start.{t}", "training.{t}"),
    "task_outside_role": ("doa.tasks.{t}",),
    "training_after_delegation": ("doa.auth.{t}", "doa.start.{t}", "training.{t}"),
    "drop_gcp": ("gcp.{t}",),
    "gcp_expired": ("gcp.{t}",),
    "gcp_expiring": ("gcp.{t}",),
    "gcp_implicit_expired": ("gcp.{t}",),
    "gcp_without_expiry": ("gcp.{t}",),
    "drop_protocol_training": ("training.{t}",),
    "training_old_version": ("training.{t}",),
    "trained_on_approval_day": ("training.{t}", "?irb.amendment"),
    "staff_name_mismatch": ("name.{t}", "training.{t}"),
    "staff_name_variants": ("name.{t}",),
    "name_variants": ("name.{t}", "cv.{t}.name", "license.{t}.name"),
    "departed_staff": ("doa.end.{t}", "gcp.{t}", "systrain.{t}"),
    "unlisted_staff_documents": ("archive",),
    "drop_lab_certificates": ("labcert.{t}",),
    "lab_certificate_expired": ("labcert.{t}",),
    "lab_certificate_expiring": ("labcert.{t}",),
    "lab_certificate_other_address": ("labcert.{t}",),
    "lab_alias": ("labcert.{t}", "labranges.{t}"),
    "drop_normal_ranges": ("labranges.{t}",),
    "ranges_wrong_lab": ("labranges.{t}",),
    "superseded_normal_ranges": ("labranges.{t}",),
    "ranges_missing_analyte": ("labranges.{t}",),
    "lab_certificate_type_insufficient": ("labcert.{t}", "labranges.{t}"),
    "sponsor_stricter_cv": ("cv.{t}", "sponsor.cv"),
    "sponsor_stricter_gcp": ("gcp.{t}", "sponsor.gcp"),
    "sponsor_lenient_cv": ("cv.{t}", "sponsor.cv"),
    "omb_expired_1572": ("form1572.edition",),
    "gcp_r2_course": ("gcp.{t}",),
    "pi_change": ("pi", "form1572", "irb.site", "protocol.signature", "fd.pi", "doa.pi"),
    "poc_lab": ("lab.poc",),
    "drop_calibration": ("cal.{t}",),
    "calibration_overdue": ("cal.{t}",),
    "calibration_due_soon": ("cal.{t}",),
    "calibration_wrong_asset": ("cal.{t}",),
    "roster_too_few_members": ("irb.roster",),
    "roster_no_nonscientist": ("irb.roster",),
    "roster_no_unaffiliated": ("irb.roster",),
    "roster_superseded": ("irb.roster",),
    "advertisement_unapproved": ("ad",),
    "advertisement_revised": ("ad",),
    "drop_cta": ("cta",),
    "cta_unsigned": ("cta",),
    "cta_draft_copy": ("cta",),
    "drop_unblinding_procedure": ("unblinding",),
    "drop_system_training": ("systrain.{t}",),
    "system_access_before_training": ("systrain.{t}", "?name.{t}"),
    "label_without_caution": ("label",),
    "gcp_renewed": ("gcp.{t}",),
    "cv_superseded": ("cv.{t}",),
    "calibration_prior": ("cal.{t}",),
    **held_out.CLAIMS,
}


def declared() -> set[str]:
    return set(DEFECTS) | set(WORLD_DEFECTS) | set(TRAPS) | set(WORLD_TRAPS) | set(held_out.CLAIMS)


def _overlap(a: str, b: str) -> bool:
    return a == b or a.startswith(b + ".") or b.startswith(a + ".")


def lint(items: list[tuple[str, str]]) -> list[str]:
    """Return one message for every pair of defects and traps that touch the same record."""
    claims = []
    for name, target in items:
        if name not in CLAIMS:
            return [f"{name} declares no record claims; add it to oracle.synth.lint.CLAIMS"]
        claims.append((name, target, [claim.format(t=target) for claim in CLAIMS[name]]))
    found = []
    for (name_a, target_a, a), (name_b, target_b, b) in combinations(claims, 2):
        shared = sorted(
            {f"{x} / {y}" for x in a for y in b if _overlap(x.lstrip("?"), y.lstrip("?")) and not (x[0] == y[0] == "?")}
        )
        if shared:
            found.append(f"{name_a}:{target_a} and {name_b}:{target_b} touch the same record ({shared[0]})")
    return found

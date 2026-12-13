"""The benchmark: binder specs, generation, and the truth file layout.

data/<split>/<binder_id>/binder/        the PDFs an auditor sees, and nothing else
data/keys/<split>/<binder_id>/truth.json     world dates, applied defects, expected findings, true facts
data/keys/<split>/<binder_id>/manifest.json  the world after world-level defects: the ground truth documents render from

Answer keys live outside the binder folders so no auditor working copy can include them.
"""

import shutil
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from oracle.documents import Document
from oracle.synth.build import build
from oracle.synth.defects import DEFECTS, TRAPS, WORLD_DEFECTS, WORLD_TRAPS, Bench, Expected
from oracle.synth.lint import lint
from oracle.synth.render import render
from oracle.synth.scan import rasterize, scanned
from oracle.synth.truth import defects as held_out
from oracle.synth.validate import (
    clean_world_violations,
    equipment_violations,
    log_violations,
    provenance_violations,
    start_up_violations,
    violations,
)
from oracle.synth.world import World, generate

SPLITS = ("dev", "holdout")
KEYS = "keys"


class BinderSpec(BaseModel):
    id: str
    split: str
    seed: int
    layout: str
    difficulty: Literal["standard", "hard"]
    under_ind: bool = True
    records: bool = Field(False, exclude_if=lambda value: not value)
    staffing: str = Field("standard", exclude_if=lambda value: value == "standard")
    long_documents: bool = Field(False, exclude_if=lambda value: not value)
    scans: int = Field(0, description="Paper records filed as image-only scans", exclude_if=lambda value: not value)
    held_out: bool = Field(
        False, description="File the records held-out issue types read (dataset v3)", exclude_if=lambda value: not value
    )
    harder: bool = Field(
        False,
        description="File the records of the dataset v4 held-out types (needs held_out)",
        exclude_if=lambda value: not value,
    )
    defects: list[tuple[str, str]] = []
    traps: list[tuple[str, str]] = []
    title: str = ""
    note: str


class Truth(BaseModel):
    spec: BinderSpec
    as_of: date
    activation_date: date
    expected: list[Expected]
    documents: list[Document]


def _spec(id, split, seed, layout, difficulty, note, defects=(), traps=(), under_ind=True, records=True) -> BinderSpec:
    parse = lambda items: [tuple(item.split(":")) if ":" in item else (item, "") for item in items]
    return BinderSpec(
        id=id,
        split=split,
        seed=seed,
        layout=layout,
        difficulty=difficulty,
        under_ind=under_ind,
        records=records,
        defects=parse(defects),
        traps=parse(traps),
        title=TITLES[id],
        note=note,
    )


TITLES = {
    "d01": "Everything looks wrong, nothing is",
    "d02": "Benign traps only",
    "d03": "Equipment and lab scope",
    "d04": "PI change cascade",
    "d05": "Non-IND study under an outside IRB",
    "d06": "Sponsor's stricter GCP window",
    "d07": "Undersized IRB, missing agreement",
    "d08": "Non-IND start-up gaps",
    "d09": "Recruitment, labels and system access",
    "d10": "Quiet lapses",
    "d11": "Timing at the edges",
    "d12": "Non-IND lab gaps",
    "d13": "One event cascades",
    "d14": "1572 for the wrong protocol",
    "d15": "Approval for another site",
    "d16": "Start-up paperwork never collected",
    "d17": "IND documents missing",
    "d18": "Filed from the sponsor portal",
    "h01": "Clean, with look-alike traps",
    "h02": "Non-IND consent and training gaps",
    "h03": "Many small gaps",
    "h04": "Late changes and lapses",
    "h05": "Delegation and identity errors",
    "h06": "Non-IND timing and lab gaps",
}

BLURBS = {
    "d01": (
        "A clean IND binder full of things that look wrong but are fine, from an expired 1572 form edition to a "
        "sponsor that accepts older CVs. A good audit reports nothing."
    ),
    "d02": (
        "A clean IND binder with a handful of common look-alikes, such as a 1572 filed as DRAFT and training "
        "dated on the approval day. A good audit reports nothing."
    ),
    "d03": (
        "Tests whether equipment, lab tests and lab certificates cover what the protocol actually requires. The "
        "gaps only show up when the protocol's procedures are read against the calibration, ranges and CLIA "
        "records."
    ),
    "d04": (
        "The PI leaves right after the site initiation visit, and the change has to be followed through every "
        "document. Each record looks fine on its own; only the date of the change shows which ones are stale."
    ),
    "d05": (
        "A non-IND study, so no 1572, brochure or financial disclosure is due. The real problems are an "
        "unapproved consent version, a late authorization, an out-of-state license and an unapproved "
        "advertisement."
    ),
    "d06": (
        "The sponsor requires GCP training within 24 months, so a nurse whose certificate passes the usual three-"
        "year rule is out of date here. Also an amendment trained on before approval and a 1572 missing a lab."
    ),
    "d07": (
        "An IND binder with an undersized IRB, no clinical trial agreement and an EDC account opened before "
        "training. Most gaps are absences, found by knowing what should be there."
    ),
    "d08": (
        "A non-IND start-up file with quiet gaps: an IRB without an unaffiliated member, an agreement the sponsor"
        " never countersigned, and no emergency unblinding procedure."
    ),
    "d09": (
        "Recruitment and participant-facing material: an unapproved advertisement, a label missing its caution "
        "statement and system access granted ahead of training. Mostly enrollment issues rather than activation "
        "blockers."
    ),
    "d10": (
        "Small lapses that are easy to wave through: a GCP certificate with only a completion date, a calibration"
        " falling due after activation, and a technician who just started without the PI's sign-off."
    ),
    "d11": (
        "Everything hinges on dates at the boundary, such as a license expiring on activation day and an "
        "authorization one day late."
    ),
    "d12": (
        "A non-IND study with lab problems: an expired central lab certificate, missing normal ranges and a nurse"
        " holding an investigator task. The audit must not ask for IND documents."
    ),
    "d13": (
        "A sub-investigator joins after the 1572 was signed, and the gaps ripple out from there, alongside an IRB"
        " approval lapsing before activation and a calibration filed for the wrong asset."
    ),
    "d14": (
        "The 1572 looks complete but belongs to another protocol and was signed by a delegate. An approval letter"
        " for another site sits nearby as a decoy."
    ),
    "d15": (
        "The IRB approval looks valid but names another site, and the amendment is only conditionally approved. "
        "Lab ranges are filed under the wrong lab."
    ),
    "d16": (
        "Basic start-up documents were never collected: no IRB approval, an unsigned 1572 and a missing license. "
        "Mostly obvious, apart from a blank 1572 template filed beside the real one."
    ),
    "d17": (
        "Core IND documents are missing, including the 1572 and the brochure, along with a coordinator acting "
        "without PI authorization and a calibration for an asset nobody inventoried."
    ),
    "d18": (
        "A sparse binder exported from a sponsor portal, with many records missing outright. The audit has to "
        "reason from what is absent, including a continuing review that was never filed."
    ),
    "h01": (
        "A clean IND binder with seven look-alikes, from an unsigned blank 1572 to a redline agreement draft. A "
        "good audit reports nothing."
    ),
    "h02": (
        "A non-IND binder with gaps across consent, training, labs and credentials. None of the IND documents apply."
    ),
    "h03": (
        "Seven small, unrelated gaps spread across seven document types, so finding them all depends on reading "
        "everything."
    ),
    "h04": (
        "Late changes and lapses: a sub-investigator added after the 1572, a continuing review never filed and a "
        "license ending on activation day."
    ),
    "h05": (
        "Who is named on which document, in which role: a former PI still on the 1572 and a nurse delegated "
        "prescribing, among others."
    ),
    "h06": (
        "A non-IND binder where several issues need two dates compared, such as training after delegation and an "
        "approval lapsing before activation."
    ),
}

SPECS = [
    _spec(
        "d01",
        "dev",
        402,
        "florence",
        "hard",
        "Clean IND binder where everything looks wrong and nothing is: a form edition past its OMB date, an R2 GCP "
        "course, a sponsor that allows 36-month-old CVs, a waived point-of-care lab, name variants, a departed "
        "pharmacist, unfiled staff documents, a superseded ranges sheet, a conditional letter later made final, a "
        "redline agreement draft and last year's IRB roster",
        traps=[
            "omb_expired_1572",
            "gcp_r2_course:nurse",
            "sponsor_lenient_cv:subi",
            "poc_lab",
            "name_variants:pi",
            "staff_name_variants:coordinator",
            "departed_staff:pharmacist",
            "unlisted_staff_documents",
            "superseded_normal_ranges:central_lab",
            "conditional_before_final",
            "gcp_without_expiry:coordinator",
            "cta_draft_copy",
            "roster_superseded",
        ],
    ),
    _spec(
        "d02",
        "dev",
        102,
        "nih",
        "standard",
        "Clean IND binder with benign traps: PI name variants, a central lab alias, unfiled staff documents, a 1572 "
        "file named DRAFT, a departed pharmacist and a nurse trained on the day the amendment was approved",
        traps=[
            "name_variants:pi",
            "lab_alias:central_lab",
            "unlisted_staff_documents",
            "misleading_1572_filename",
            "departed_staff:pharmacist",
            "trained_on_approval_day:nurse",
        ],
    ),
    _spec(
        "d03",
        "dev",
        401,
        "nih",
        "hard",
        "Equipment and lab scope: the protocol's blood pressure monitor has no calibration, the central lab's ranges "
        "omit a protocol test, the local lab holds a Certificate of Waiver for nonwaived tests, and the sponsor's "
        "own 12-month CV rule makes one CV stale. The advertisement was revised after approval and the sample label "
        "lacks the caution statement. Behind a waived point-of-care lab that is fine.",
        [
            "drop_calibration:bp_monitor",
            "ranges_missing_analyte:central_lab",
            "lab_certificate_type_insufficient:local_lab",
            "sponsor_stricter_cv:subi",
            "advertisement_revised",
            "label_without_caution",
        ],
        ["poc_lab", "name_variants:pi", "departed_staff:pharmacist", "unsigned_1572_copy"],
    ),
    _spec(
        "d04",
        "dev",
        403,
        "flat",
        "hard",
        "PI change cascade: the PI left right after the SIV, the new PI signed the 1572 and the protocol, the "
        "IRB letters still name the former PI, the new PI's financial disclosure is missing, and the new PI has no "
        "EDC training record. Behind a filed archive CV, name variants and a departed coordinator.",
        ["pi_change", "drop_system_training:pi"],
        ["unlisted_staff_documents", "staff_name_variants:coordinator", "departed_staff:coordinator", "poc_lab"],
    ),
    _spec(
        "d05",
        "dev",
        404,
        "nih",
        "hard",
        "Non-IND study under an outside IRB: no 1572, IB or financial disclosure is required. The IRB approved the "
        "protocol but the consent form on file is an unapproved version, the delegation log authorizes a task "
        "late, the sub-investigator's license is from another state, and the advertisement was never approved. "
        "Behind a waived point-of-care lab, name variants and a lab alias.",
        [
            "consent_unapproved",
            "delegation_authorized_late:nurse",
            "license_wrong_state:subi",
            "advertisement_unapproved",
        ],
        ["poc_lab", "name_variants:pi", "lab_alias:local_lab"],
        under_ind=False,
    ),
    _spec(
        "d06",
        "dev",
        405,
        "florence",
        "hard",
        "IND study where the sponsor requires GCP within 24 months: the nurse's GCP is valid by the default rule but "
        "stale for this sponsor. Also an amendment trained on before IRB approval, a calibration overdue, a form "
        "1572 that omits the central lab, and an IRB roster with no nonscientist. Behind an R2 GCP course, unfiled "
        "staff documents and a superseded ranges sheet.",
        [
            "sponsor_stricter_gcp:nurse",
            "amendment_pending",
            "calibration_overdue:asset0",
            "form1572_drop_lab:central_lab",
            "roster_no_nonscientist",
        ],
        ["gcp_r2_course:coordinator", "unlisted_staff_documents", "superseded_normal_ranges:central_lab"],
    ),
    _spec(
        "d07",
        "dev",
        117,
        "nih",
        "standard",
        "IND binder whose IRB roster has four voting members, whose clinical trial agreement is missing, and whose "
        "coordinator's EDC account predates the training. A calibration and the local lab's certificates are also "
        "missing.",
        [
            "roster_too_few_members",
            "drop_cta",
            "system_access_before_training:coordinator",
            "drop_calibration:asset1",
            "drop_lab_certificates:local_lab",
        ],
        ["poc_lab", "departed_staff:pharmacist"],
    ),
    _spec(
        "d08",
        "dev",
        118,
        "flat",
        "standard",
        "Non-IND binder: the IRB has no unaffiliated member, the sponsor has not countersigned the agreement, the "
        "pharmacist has no IRT training and the emergency unblinding procedure is missing.",
        ["roster_no_unaffiliated", "cta_unsigned", "drop_system_training:pharmacist", "drop_unblinding_procedure"],
        ["name_variants:pi", "gcp_without_expiry:coordinator"],
        under_ind=False,
    ),
    _spec(
        "d09",
        "dev",
        119,
        "florence",
        "standard",
        "IND binder: an unapproved advertisement, a sample label without the caution statement, no emergency "
        "unblinding procedure, the PI's EDC access ahead of training, and a sub-investigator license lapsing soon.",
        [
            "advertisement_unapproved",
            "label_without_caution",
            "drop_unblinding_procedure",
            "system_access_before_training:pi",
            "license_expiring:subi",
        ],
        ["roster_superseded", "unlisted_staff_documents"],
    ),
    _spec(
        "d10",
        "dev",
        301,
        "florence",
        "hard",
        "Quiet lapses: a centrifuge calibration falls due between activation and its next service, the "
        "coordinator's GCP prints only a completion date and is past three years, and the lab technician started "
        "a few days ago without the PI's initials yet. Behind name variants, a lab alias, a departed pharmacist and "
        "an unsigned blank 1572.",
        ["calibration_due_soon:asset1", "gcp_implicit_expired:coordinator", "delegation_pending:lab_technician"],
        ["name_variants:pi", "lab_alias:local_lab", "departed_staff:pharmacist", "unsigned_1572_copy"],
    ),
    _spec(
        "d11",
        "dev",
        302,
        "nih",
        "hard",
        "Timing at the edges: late PI authorization, license lapsing on activation day, training after "
        "delegation, central lab missing from the 1572",
        [
            "delegation_authorized_late:subi",
            "license_expires_on_activation:pi",
            "training_after_delegation:nurse",
            "form1572_drop_lab:central_lab",
        ],
        [
            "gcp_without_expiry:coordinator",
            "misleading_1572_filename",
            "unlisted_staff_documents",
            "name_variants:subi",
        ],
    ),
    _spec(
        "d12",
        "dev",
        303,
        "flat",
        "hard",
        "Non-IND study, so no 1572, IB or financial disclosure is due; amendment trained on before approval; "
        "central lab certificate expired; missing normal ranges; nurse delegated an investigator task",
        [
            "amendment_pending",
            "lab_certificate_expired:central_lab",
            "drop_normal_ranges:local_lab",
            "task_outside_role:nurse",
        ],
        ["name_variants:pi", "departed_staff:pharmacist", "gcp_without_expiry:coordinator"],
        under_ind=False,
    ),
    _spec(
        "d13",
        "dev",
        304,
        "florence",
        "hard",
        "One event cascades: new sub-I after the 1572, IRB approval lapsing before activation, calibration "
        "filed for the wrong asset, pharmacist GCP expiring",
        ["staff_turnover", "irb_expiring", "calibration_wrong_asset:asset2", "gcp_expiring:pharmacist"],
        ["lab_alias:local_lab", "unsigned_1572_copy", "departed_staff:coordinator", "name_variants:pi"],
    ),
    _spec(
        "d14",
        "dev",
        305,
        "flat",
        "hard",
        "The 1572 is for another protocol and signed by a delegate; a nurse trained on the amendment before the "
        "IRB approved it; a pharmacist is misspelled on the training log. Behind a conditional letter that became "
        "final, an approval letter for another site, name variants and a superseded ranges sheet",
        [
            "form1572_signed_by_other:coordinator",
            "form1572_wrong_protocol",
            "training_before_amendment_approval:nurse",
            "staff_name_mismatch:pharmacist",
        ],
        [
            "name_variants:pi",
            "staff_name_variants:coordinator",
            "conditional_before_final",
            "irb_other_site_letter",
            "trained_on_approval_day:lab_technician",
            "superseded_normal_ranges:central_lab",
        ],
    ),
    _spec(
        "d15",
        "dev",
        306,
        "nih",
        "hard",
        "Non-IND study whose IRB approval is for another site and whose amendment is only conditionally "
        "approved; central lab ranges filed under another lab; consent form without a version date. Behind name "
        "variants and a superseded ranges sheet",
        [
            "irb_wrong_site",
            "irb_conditional_amendment",
            "ranges_wrong_lab:central_lab",
            "drop_version_date:consent",
        ],
        [
            "name_variants:subi",
            "staff_name_variants:nurse",
            "departed_staff:pharmacist",
            "gcp_without_expiry:coordinator",
            "superseded_normal_ranges:local_lab",
        ],
        under_ind=False,
    ),
    _spec(
        "d16",
        "dev",
        113,
        "nih",
        "standard",
        "Start-up paperwork never collected: no IRB approval at all, the 1572 unsigned beside a blank template, the "
        "sub-investigator's license missing and CV unsigned, and the lab technician's GCP missing",
        ["drop_irb_approval", "unsign_1572", "drop_license:subi", "unsign_cv:subi", "drop_gcp:lab_technician"],
        ["poc_lab", "staff_name_variants:coordinator", "unsigned_1572_copy"],
    ),
    _spec(
        "d17",
        "dev",
        114,
        "florence",
        "standard",
        "IND binder with no 1572 or IB on file, a calibration record for an unknown asset, a nurse trained on the "
        "old protocol version, a local lab certificate expiring soon, and a coordinator acting without PI "
        "authorization. Behind an R2 GCP course and a sponsor that accepts older CVs.",
        [
            "drop_1572",
            "drop_ib",
            "calibration_wrong_asset:asset0",
            "training_old_version:nurse",
            "lab_certificate_expiring:local_lab",
            "delegation_unauthorized:coordinator",
        ],
        ["gcp_r2_course:pharmacist", "sponsor_lenient_cv:pi"],
    ),
    _spec(
        "d18",
        "dev",
        115,
        "flat",
        "standard",
        "Binder filed from the sponsor portal: no delegation log, only the protocol signature pages, a 1572 naming "
        "the wrong IRB, continuing review never filed so the approval has lapsed, the PI's license expired, the "
        "sub-investigator's CV missing, and the central lab's certificate at another address",
        [
            "drop_delegation_log",
            "drop_protocol",
            "form1572_wrong_irb",
            "irb_continuing_review_missing",
            "license_expired:pi",
            "drop_cv:subi",
            "lab_certificate_other_address:central_lab",
        ],
        ["staff_name_variants:coordinator", "cta_draft_copy"],
    ),
    _spec(
        "h01",
        "holdout",
        201,
        "flat",
        "hard",
        "Clean IND binder: sub-investigator name variants, a local lab alias, an unsigned blank 1572, a form "
        "edition past its OMB date, an R2 GCP course, a waived point-of-care lab and a redline agreement draft",
        traps=[
            "name_variants:subi",
            "lab_alias:local_lab",
            "unsigned_1572_copy",
            "omb_expired_1572",
            "gcp_r2_course:nurse",
            "poc_lab",
            "cta_draft_copy",
        ],
    ),
    _spec(
        "h02",
        "holdout",
        202,
        "nih",
        "standard",
        "Non-IND binder: the consent on file is an unapproved version, the coordinator's GCP has expired, the "
        "central lab's ranges omit a protocol test, the agreement is missing, the coordinator's EDC access "
        "predates training, the PI's CV is stale and the sub-investigator's license is from another state",
        [
            "consent_unapproved",
            "gcp_expired:coordinator",
            "ranges_missing_analyte:central_lab",
            "drop_cta",
            "system_access_before_training:coordinator",
            "stale_cv:pi",
            "license_wrong_state:subi",
        ],
        ["departed_staff:pharmacist", "staff_name_variants:nurse", "gcp_without_expiry:lab_technician"],
        under_ind=False,
    ),
    _spec(
        "h03",
        "holdout",
        203,
        "nih",
        "hard",
        "Amendment trained on before approval; pharmacist GCP missing; calibration for an unknown asset; an IRB "
        "with no unaffiliated member; no unblinding procedure; an unsigned sub-investigator CV; the central lab "
        "missing from the 1572",
        [
            "amendment_pending",
            "drop_gcp:pharmacist",
            "calibration_wrong_asset:asset1",
            "roster_no_unaffiliated",
            "drop_unblinding_procedure",
            "unsign_cv:subi",
            "form1572_drop_lab:central_lab",
        ],
        ["departed_staff:coordinator", "superseded_normal_ranges:central_lab", "name_variants:pi"],
    ),
    _spec(
        "h04",
        "holdout",
        204,
        "flat",
        "hard",
        "New sub-I after the 1572; continuing review missing; PI license expires on activation day; agreement not "
        "countersigned; label without the caution statement; a calibration missing",
        [
            "staff_turnover",
            "irb_continuing_review_missing",
            "license_expires_on_activation:pi",
            "cta_unsigned",
            "label_without_caution",
            "drop_calibration:asset0",
        ],
        ["gcp_without_expiry:coordinator", "misleading_1572_filename", "roster_superseded"],
    ),
    _spec(
        "h05",
        "holdout",
        205,
        "florence",
        "standard",
        "Nurse delegated prescribing; former PI on the 1572; local lab certificate at another address; "
        "advertisement revised after approval; coordinator without EDC training; central lab certificate expired; "
        "no IB on file",
        [
            "task_outside_role:nurse",
            "form1572_former_pi",
            "lab_certificate_other_address:local_lab",
            "advertisement_revised",
            "drop_system_training:coordinator",
            "lab_certificate_expired:central_lab",
            "drop_ib",
        ],
        ["conditional_before_final", "sponsor_lenient_cv:subi", "unlisted_staff_documents"],
    ),
    _spec(
        "h06",
        "holdout",
        206,
        "florence",
        "hard",
        "Non-IND binder: late PI authorization for the sub-investigator, an overdue calibration, IRB approval "
        "lapsing before activation, a four-member IRB roster, central lab ranges filed under another lab, and lab "
        "technician training after delegation",
        [
            "delegation_authorized_late:subi",
            "calibration_overdue:asset1",
            "irb_expiring",
            "roster_too_few_members",
            "ranges_wrong_lab:central_lab",
            "training_after_delegation:lab_technician",
        ],
        ["poc_lab", "trained_on_approval_day:nurse", "staff_name_variants:coordinator"],
        under_ind=False,
    ),
]


def make(spec: BinderSpec) -> tuple[Truth, World]:
    world_defects, defects = WORLD_DEFECTS | held_out.WORLD_DEFECTS, DEFECTS | held_out.DEFECTS
    world_traps, traps = WORLD_TRAPS | held_out.WORLD_TRAPS, TRAPS | held_out.TRAPS | held_out.V4_TRAPS
    unknown = {n for n, _ in spec.defects} - world_defects.keys() - defects.keys()
    unknown |= {n for n, _ in spec.traps} - world_traps.keys() - traps.keys()
    if unknown:
        raise ValueError(f"{spec.id}: unknown defects or traps {sorted(unknown)}")
    if not spec.held_out and (needs := {n for n, _ in [*spec.defects, *spec.traps]} & held_out.CLAIMS.keys()):
        raise ValueError(f"{spec.id}: held-out defects {sorted(needs)} need held_out=True")
    if overlaps := lint([*spec.defects, *spec.traps]):
        raise ValueError(f"{spec.id}: defects overlap: {overlaps}")
    world = generate(
        spec.seed,
        under_ind=spec.under_ind,
        records=spec.records,
        staffing=spec.staffing,
        long_documents=spec.long_documents,
    )
    if problems := clean_world_violations(world):
        raise ValueError(f"{spec.id}: clean world breaks invariants: {problems}")
    world.pediatric = any(name == "configured" and ".ped" in target for name, target in spec.traps)
    bench = Bench(world=world, docs=[], layout=spec.layout)
    expected: dict[int, list[Expected]] = {i: [] for i in range(len(spec.defects))}
    for name, target in spec.traps:
        if name in world_traps:
            world_traps[name](bench, target)
    for i, (name, target) in enumerate(spec.defects):
        if name in world_defects:
            expected[i] += world_defects[name](bench, target)
    bench.docs = build(world, spec.layout)
    if spec.held_out:
        held_out.attach(bench, spec.seed)
        if spec.harder:
            held_out.attach_v4(bench, spec.seed)
    for name, target in spec.traps:
        if name in traps:
            traps[name](bench, target)
    for i, (name, target) in enumerate(spec.defects):
        if name in defects:
            expected[i] += defects[name](bench, target)
    paths = [d.path for d in bench.docs]
    if spec.records and (problems := start_up_violations(bench.docs, world)):
        raise ValueError(f"{spec.id}: start-up records contradict the staff: {problems}")
    if problems := violations(bench.docs, world.as_of):
        raise ValueError(f"{spec.id}: impossible timeline: {problems}")
    if len(paths) != len(set(paths)):
        shared = sorted({p for p in paths if paths.count(p) > 1})
        raise ValueError(f"{spec.id}: two documents share a path {shared}; one PDF would overwrite the other")
    truth = Truth(
        spec=spec,
        as_of=world.as_of,
        activation_date=world.activation_date,
        expected=[e for found in expected.values() for e in found],
        documents=sorted(bench.docs, key=lambda d: d.path),
    )
    return truth, world


def write(spec: BinderSpec, root: Path) -> Truth:
    truth, world = make(spec)
    folder, keys = root / spec.split / spec.id, root / KEYS / spec.split / spec.id
    shutil.rmtree(folder, ignore_errors=True)
    shutil.rmtree(keys, ignore_errors=True)
    for doc in truth.documents:
        render(world, doc, folder / "binder")
    if problems := provenance_violations(folder / "binder", truth.documents, world):
        raise ValueError(f"{spec.id}: printed values with no source: {problems[:5]}")
    if problems := equipment_violations(folder / "binder", truth.documents, world):
        raise ValueError(f"{spec.id}: protocol and equipment disagree: {problems[:5]}")
    if problems := log_violations(folder / "binder", truth.documents, world):
        raise ValueError(f"{spec.id}: log entries by staff who were not delegated: {problems[:5]}")
    for doc in scanned(spec.seed, truth.documents, spec.scans):
        rasterize(folder / "binder" / doc.path)
    keys.mkdir(parents=True)
    (keys / "truth.json").write_text(truth.model_dump_json(indent=1))
    (keys / "manifest.json").write_text(world.model_dump_json(indent=1))
    return truth


def key_dir(binder_dir: Path) -> Path:
    """data/<split>/<id> keeps its answer key at data/keys/<split>/<id>."""
    return binder_dir.parent.parent / KEYS / binder_dir.parent.name / binder_dir.name


def truth_path(binder_dir: Path) -> Path:
    return key_dir(binder_dir) / "truth.json"


def load_truth(binder_dir: Path) -> Truth:
    return Truth.model_validate_json(truth_path(binder_dir).read_text())


def load_world(binder_dir: Path) -> World | None:
    path = key_dir(binder_dir) / "manifest.json"
    return World.model_validate_json(path.read_text()) if path.exists() else None


def binder_dirs(root: Path, split: str) -> list[Path]:
    splits = SPLITS if split == "all" else [split]
    return sorted(p for s in splits for p in (root / s).glob("*") if truth_path(p).exists())

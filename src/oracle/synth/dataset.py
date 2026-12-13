"""The benchmark: binder specs, generation, and the truth file layout.

data/<split>/<binder_id>/binder/   the PDFs an auditor sees
data/<split>/<binder_id>/truth.json  world dates, applied defects, expected findings, true facts
data/<split>/<binder_id>/manifest.json  the world after world-level defects: the ground truth documents render from
"""

import shutil
from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field

from oracle.documents import Document
from oracle.synth.build import build
from oracle.synth.defects import DEFECTS, TRAPS, WORLD_DEFECTS, WORLD_TRAPS, Bench, Expected
from oracle.synth.lint import lint
from oracle.synth.render import render
from oracle.synth.validate import (
    clean_world_violations,
    equipment_violations,
    log_violations,
    provenance_violations,
    start_up_violations,
    violations,
)
from oracle.synth.world import World, generate


class BinderSpec(BaseModel):
    id: str
    split: str
    seed: int
    layout: str
    under_ind: bool = True
    records: bool = Field(False, exclude_if=lambda value: not value)
    defects: list[tuple[str, str]] = []
    traps: list[tuple[str, str]] = []
    note: str


class Truth(BaseModel):
    spec: BinderSpec
    as_of: date
    activation_date: date
    expected: list[Expected]
    documents: list[Document]


def _spec(id, split, seed, layout, note, defects=(), traps=(), under_ind=True, records=False) -> BinderSpec:
    parse = lambda items: [tuple(item.split(":")) if ":" in item else (item, "") for item in items]
    return BinderSpec(
        id=id,
        split=split,
        seed=seed,
        layout=layout,
        under_ind=under_ind,
        records=records,
        defects=parse(defects),
        traps=parse(traps),
        note=note,
    )


SPECS = [
    _spec(
        "dev-01",
        "dev",
        101,
        "florence",
        "Clean IND binder with an unsigned blank 1572 template beside the signed form",
        traps=["unsigned_1572_copy", "gcp_without_expiry:nurse"],
    ),
    _spec(
        "dev-02",
        "dev",
        102,
        "nih",
        "Clean binder full of benign traps",
        traps=[
            "name_variants:pi",
            "lab_alias:central_lab",
            "unlisted_staff_documents",
            "misleading_1572_filename",
            "departed_staff:pharmacist",
        ],
    ),
    _spec(
        "dev-03",
        "dev",
        103,
        "flat",
        "Amendment filed with only an IRB submission receipt; sub-I CV missing",
        ["irb_ack_only", "drop_cv:subi"],
    ),
    _spec(
        "dev-04",
        "dev",
        104,
        "florence",
        "Cascade: amendment 2 trained on before IRB approval; sub-I license lapsing",
        ["amendment_pending", "license_expiring:subi"],
    ),
    _spec(
        "dev-05",
        "dev",
        105,
        "nih",
        "Cascade: sub-I joined after the 1572 was signed; calibration due soon; local lab certificate elsewhere",
        ["staff_turnover", "calibration_due_soon:asset0", "lab_certificate_other_address:local_lab"],
    ),
    _spec(
        "dev-06",
        "dev",
        106,
        "flat",
        "Implicit expiries: continuing review missing, GCP without printed expiry, local CLIA",
        ["irb_continuing_review_missing", "gcp_implicit_expired:coordinator", "lab_certificate_expiring:local_lab"],
    ),
    _spec(
        "dev-07",
        "dev",
        107,
        "florence",
        "Protocol-named central lab absent from 1572; buried equipment without calibration",
        ["form1572_drop_lab:central_lab", "drop_calibration:asset1", "drop_normal_ranges:local_lab"],
    ),
    _spec(
        "dev-08",
        "dev",
        108,
        "nih",
        "Amendment approval omits the revised consent; old-version training; current signature page missing",
        ["consent_amendment_not_approved", "training_old_version:nurse", "drop_protocol_sig"],
    ),
    _spec(
        "dev-09",
        "dev",
        109,
        "flat",
        "Unsigned 1572 next to a blank template; late PI authorization; sub-I disclosure missing",
        ["unsign_1572", "delegation_authorized_late:subi", "drop_financial_disclosure:subi"],
        ["unsigned_1572_copy"],
    ),
    _spec(
        "dev-10",
        "dev",
        110,
        "florence",
        "Cascade: credentials collected at start-up lapse before activation",
        ["license_expired:pi", "lab_certificate_expired:local_lab", "calibration_overdue:asset0", "gcp_expiring:nurse"],
    ),
    _spec(
        "dev-11",
        "dev",
        111,
        "nih",
        "Non-IND study: no 1572, IB or financial disclosure required",
        ["stale_cv:pi", "drop_calibration:asset2"],
        ["departed_staff:pharmacist"],
        under_ind=False,
    ),
    _spec(
        "dev-12",
        "dev",
        112,
        "flat",
        "Consent, license state, training, IRB-on-1572 and authorization issues",
        [
            "consent_unapproved",
            "license_wrong_state:subi",
            "training_after_delegation:lab_technician",
            "form1572_wrong_irb",
            "delegation_unauthorized:nurse",
        ],
    ),
    _spec(
        "dev-13",
        "dev",
        113,
        "nih",
        "No IRB approval at all; sub-I license missing and CV unsigned; lab technician GCP missing",
        ["drop_irb_approval", "drop_license:subi", "unsign_cv:subi", "drop_gcp:lab_technician"],
    ),
    _spec(
        "dev-14",
        "dev",
        114,
        "florence",
        "No 1572 or IB for an IND study; calibration record for an unknown asset",
        ["drop_1572", "drop_ib", "calibration_wrong_asset:asset0"],
    ),
    _spec(
        "dev-15",
        "dev",
        115,
        "flat",
        "Former PI on 1572; no delegation log; IRB approval expiring soon; local lab certificates missing",
        ["form1572_former_pi", "drop_delegation_log", "irb_expiring", "drop_lab_certificates:local_lab"],
    ),
    _spec(
        "f01",
        "dev",
        401,
        "nih",
        "Equipment and lab scope: the protocol's blood pressure monitor has no calibration, the central lab's ranges "
        "omit a protocol test, the local lab holds a Certificate of Waiver for nonwaived tests, and the sponsor's "
        "own 12-month CV rule makes one CV stale. Behind a waived point-of-care lab that is fine.",
        [
            "drop_calibration:bp_monitor",
            "ranges_missing_analyte:central_lab",
            "lab_certificate_type_insufficient:local_lab",
            "sponsor_stricter_cv:subi",
            "advertisement_revised",
            "label_without_caution",
        ],
        ["poc_lab", "name_variants:pi", "departed_staff:pharmacist", "unsigned_1572_copy"],
        records=True,
    ),
    _spec(
        "f02",
        "dev",
        402,
        "florence",
        "Clean IND binder where everything looks wrong and nothing is: a form edition past its OMB date, an R2 GCP "
        "course, a sponsor that allows 36-month-old CVs, a waived point-of-care lab, name variants, a departed "
        "pharmacist, unfiled staff documents and a superseded ranges sheet",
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
        records=True,
    ),
    _spec(
        "f03",
        "dev",
        403,
        "flat",
        "PI change cascade: the PI left right after the SIV, the new PI signed the 1572 and the protocol, the "
        "IRB letters still name the former PI, and the new PI's financial disclosure is missing. Behind a filed "
        "archive CV, name variants and a departed coordinator.",
        ["pi_change", "drop_system_training:pi"],
        ["unlisted_staff_documents", "staff_name_variants:coordinator", "departed_staff:coordinator", "poc_lab"],
        records=True,
    ),
    _spec(
        "f04",
        "dev",
        404,
        "nih",
        "Non-IND study under an outside IRB: no 1572, IB or financial disclosure is required. The IRB approved the "
        "protocol but the consent form on file is an unapproved version, the delegation log authorizes a task "
        "late, and the sub-investigator's license is from another state. Behind a waived point-of-care lab, name "
        "variants and an unsigned blank copy.",
        [
            "consent_unapproved",
            "delegation_authorized_late:nurse",
            "license_wrong_state:subi",
            "advertisement_unapproved",
        ],
        ["poc_lab", "name_variants:pi", "lab_alias:local_lab"],
        under_ind=False,
        records=True,
    ),
    _spec(
        "f05",
        "dev",
        405,
        "florence",
        "IND study where the sponsor requires GCP within 24 months: the nurse's GCP is valid by the default rule but "
        "stale for this sponsor. Also an amendment trained on before IRB approval, a calibration overdue, and a "
        "form 1572 that omits the central lab. Behind an R2 GCP course, a departed pharmacist and a superseded "
        "ranges sheet.",
        [
            "sponsor_stricter_gcp:nurse",
            "amendment_pending",
            "calibration_overdue:asset0",
            "form1572_drop_lab:central_lab",
            "roster_no_nonscientist",
        ],
        ["gcp_r2_course:coordinator", "unlisted_staff_documents", "superseded_normal_ranges:central_lab"],
        records=True,
    ),
    _spec(
        "dev-16",
        "dev",
        116,
        "florence",
        "Clean IND binder with the full start-up file: roster, agreements, budget, insurance, pharmacy manual, "
        "shipments, unblinding procedure, system manuals and training, and monitoring reports. A redline draft of "
        "the executed agreement sits beside it.",
        traps=["cta_draft_copy", "name_variants:pi"],
        records=True,
    ),
    _spec(
        "dev-17",
        "dev",
        117,
        "nih",
        "IND binder whose IRB roster has four voting members, whose clinical trial agreement is missing, and whose "
        "coordinator's EDC account predates the training. A calibration is also missing.",
        ["roster_too_few_members", "drop_cta", "system_access_before_training:coordinator", "drop_calibration:asset1"],
        ["poc_lab", "departed_staff:pharmacist"],
        records=True,
    ),
    _spec(
        "dev-18",
        "dev",
        118,
        "flat",
        "Non-IND binder: the IRB has no unaffiliated member, the sponsor has not countersigned the agreement, the "
        "pharmacist has no IRT training and the emergency unblinding procedure is missing.",
        ["roster_no_unaffiliated", "cta_unsigned", "drop_system_training:pharmacist", "drop_unblinding_procedure"],
        ["name_variants:pi", "gcp_without_expiry:coordinator"],
        under_ind=False,
        records=True,
    ),
    _spec(
        "dev-19",
        "dev",
        119,
        "florence",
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
        records=True,
    ),
    _spec(
        "hold-01",
        "holdout",
        201,
        "flat",
        "A: clean binder with traps",
        traps=["name_variants:subi", "lab_alias:local_lab", "unsigned_1572_copy"],
    ),
    _spec("hold-02", "holdout", 202, "nih", "A: clean binder"),
    _spec(
        "hold-03",
        "holdout",
        203,
        "nih",
        "B: amendment trained on before approval; pharmacist GCP missing; calibration for an unknown asset",
        ["amendment_pending", "drop_gcp:pharmacist", "calibration_wrong_asset:asset1"],
    ),
    _spec(
        "hold-04",
        "holdout",
        204,
        "flat",
        "B: new sub-I after 1572; continuing review missing; PI license expires on activation day",
        ["staff_turnover", "irb_continuing_review_missing", "license_expires_on_activation:pi"],
    ),
    _spec(
        "hold-05",
        "holdout",
        205,
        "florence",
        "C (unseen in dev): nurse delegated prescribing; former PI on 1572; lab certificate at another address",
        ["task_outside_role:nurse", "form1572_former_pi", "lab_certificate_other_address:local_lab"],
    ),
    _spec("hard-01", "hard", 301, "florence", "Hard: clean base world for hard-02"),
    _spec(
        "hard-02",
        "hard",
        301,
        "florence",
        "Hard: hard-01 with the two defects Haiku 5.5 missed in every trial, behind benign traps",
        ["calibration_due_soon:asset1", "gcp_implicit_expired:coordinator"],
        ["name_variants:pi", "lab_alias:local_lab", "departed_staff:pharmacist", "unsigned_1572_copy"],
    ),
    _spec(
        "hard-03",
        "hard",
        302,
        "nih",
        "Hard: timing at the edges; late PI authorization, license lapsing on activation day, training after "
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
        "hard-04",
        "hard",
        303,
        "flat",
        "Hard: non-IND study, so no 1572, IB or financial disclosure is due; amendment trained on before approval; "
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
        "hard-05",
        "hard",
        304,
        "florence",
        "Hard: one event cascades; new sub-I after the 1572, IRB approval lapsing before activation, calibration "
        "filed for the wrong asset, pharmacist GCP expiring",
        ["staff_turnover", "irb_expiring", "calibration_wrong_asset:asset2", "gcp_expiring:pharmacist"],
        ["lab_alias:local_lab", "unsigned_1572_copy", "departed_staff:coordinator", "name_variants:pi"],
    ),
    _spec(
        "hard-06",
        "hard",
        305,
        "flat",
        "Hard: the 1572 is for another protocol and signed by a delegate; a nurse trained on the amendment before the "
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
        "hard-07",
        "hard",
        306,
        "nih",
        "Hard: non-IND study whose IRB approval is for another site and whose amendment is only conditionally "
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
]


def make(spec: BinderSpec) -> tuple[Truth, World]:
    unknown = {n for n, _ in spec.defects} - WORLD_DEFECTS.keys() - DEFECTS.keys()
    unknown |= {n for n, _ in spec.traps} - WORLD_TRAPS.keys() - TRAPS.keys()
    if unknown:
        raise ValueError(f"{spec.id}: unknown defects or traps {sorted(unknown)}")
    if overlaps := lint([*spec.defects, *spec.traps]):
        raise ValueError(f"{spec.id}: defects overlap: {overlaps}")
    world = generate(spec.seed, under_ind=spec.under_ind, records=spec.records)
    if problems := clean_world_violations(world):
        raise ValueError(f"{spec.id}: clean world breaks invariants: {problems}")
    bench = Bench(world=world, docs=[], layout=spec.layout)
    expected: dict[int, list[Expected]] = {i: [] for i in range(len(spec.defects))}
    for name, target in spec.traps:
        if name in WORLD_TRAPS:
            WORLD_TRAPS[name](bench, target)
    for i, (name, target) in enumerate(spec.defects):
        if name in WORLD_DEFECTS:
            expected[i] += WORLD_DEFECTS[name](bench, target)
    bench.docs = build(world, spec.layout)
    for name, target in spec.traps:
        if name in TRAPS:
            TRAPS[name](bench, target)
    for i, (name, target) in enumerate(spec.defects):
        if name in DEFECTS:
            expected[i] += DEFECTS[name](bench, target)
    paths = [d.path for d in bench.docs]
    if spec.records and (problems := start_up_violations(bench.docs, world)):
        raise ValueError(f"{spec.id}: start-up records contradict the staff: {problems}")
    if problems := violations(bench.docs, world.as_of):
        raise ValueError(f"{spec.id}: impossible timeline: {problems}")
    if len(paths) != len(set(paths)):
        raise ValueError(f"{spec.id}: two documents share a path; one PDF would overwrite the other")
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
    folder = root / spec.split / spec.id
    shutil.rmtree(folder, ignore_errors=True)
    for doc in truth.documents:
        render(world, doc, folder / "binder")
    if problems := provenance_violations(folder / "binder", truth.documents, world):
        raise ValueError(f"{spec.id}: printed values with no source: {problems[:5]}")
    if problems := equipment_violations(folder / "binder", truth.documents, world):
        raise ValueError(f"{spec.id}: protocol and equipment disagree: {problems[:5]}")
    if problems := log_violations(folder / "binder", truth.documents, world):
        raise ValueError(f"{spec.id}: log entries by staff who were not delegated: {problems[:5]}")
    (folder / "truth.json").write_text(truth.model_dump_json(indent=1))
    (folder / "manifest.json").write_text(world.model_dump_json(indent=1))
    return truth


def load_truth(binder_dir: Path) -> Truth:
    return Truth.model_validate_json((binder_dir / "truth.json").read_text())


def binder_dirs(root: Path, split: str) -> list[Path]:
    splits = ["dev", "holdout", "hard"] if split == "all" else [split]
    return sorted(p for s in splits for p in (root / s).glob("*") if (p / "truth.json").exists())

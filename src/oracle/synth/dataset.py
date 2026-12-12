"""The benchmark: binder specs, generation, and the truth file layout.

data/<split>/<binder_id>/binder/   the PDFs an auditor sees
data/<split>/<binder_id>/truth.json  world dates, applied defects, expected findings, true facts
"""

import shutil
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from oracle.documents import Document
from oracle.synth.build import build
from oracle.synth.defects import DEFECTS, TRAPS, Bench, Expected
from oracle.synth.render import render
from oracle.synth.world import generate


class BinderSpec(BaseModel):
    id: str
    split: str
    seed: int
    layout: str
    under_ind: bool = True
    defects: list[tuple[str, str]] = []
    traps: list[tuple[str, str]] = []
    note: str


class Truth(BaseModel):
    spec: BinderSpec
    as_of: date
    activation_date: date
    expected: list[Expected]
    documents: list[Document]


def _spec(id, split, seed, layout, note, defects=(), traps=(), under_ind=True) -> BinderSpec:
    parse = lambda items: [tuple(item.split(":")) if ":" in item else (item, "") for item in items]
    return BinderSpec(
        id=id,
        split=split,
        seed=seed,
        layout=layout,
        under_ind=under_ind,
        defects=parse(defects),
        traps=parse(traps),
        note=note,
    )


SPECS = [
    _spec("dev-01", "dev", 101, "florence", "Clean IND binder"),
    _spec(
        "dev-02",
        "dev",
        102,
        "nih",
        "Clean binder full of benign traps",
        traps=[
            "superseded_protocol",
            "name_variants:pi",
            "lab_alias:central_lab",
            "unlisted_staff_documents",
            "misleading_1572_filename",
            "gcp_without_expiry:nurse",
        ],
    ),
    _spec("dev-03", "dev", 103, "flat", "IRB approval covers the superseded protocol", ["irb_old_protocol"]),
    _spec(
        "dev-04",
        "dev",
        104,
        "florence",
        "Unsigned 1572 with a 'signed' filename; central lab CLIA lapsed",
        ["unsign_1572", "lab_certificate_expired:central_lab"],
    ),
    _spec(
        "dev-05",
        "dev",
        105,
        "nih",
        "Missing records: 1572, PI CV, sub-I financial disclosure",
        ["drop_1572", "drop_cv:pi", "drop_financial_disclosure:subi"],
    ),
    _spec(
        "dev-06",
        "dev",
        106,
        "flat",
        "Expirations: PI license, local CLIA, calibration",
        ["license_expired:pi", "lab_certificate_expiring:local_lab", "calibration_overdue:asset0"],
    ),
    _spec(
        "dev-07",
        "dev",
        107,
        "florence",
        "Delegation and training gaps",
        ["training_after_delegation:coordinator", "form1572_drop_subi:subi", "drop_gcp:nurse"],
    ),
    _spec(
        "dev-08",
        "dev",
        108,
        "nih",
        "Laboratory identity and normal ranges",
        ["lab_certificate_other_address:local_lab", "drop_normal_ranges:central_lab"],
        ["name_variants:subi"],
    ),
    _spec(
        "dev-09",
        "dev",
        109,
        "flat",
        "IRB submission receipt mistaken for approval",
        ["irb_ack_only", "drop_ib", "stale_cv:subi"],
    ),
    _spec(
        "dev-10",
        "dev",
        110,
        "florence",
        "Many defects across tiers",
        [
            "form1572_former_pi",
            "drop_protocol_sig",
            "gcp_expired:pharmacist",
            "license_expiring:subi",
            "calibration_wrong_asset:asset1",
            "delegation_unauthorized:lab_technician",
            "unsign_cv:subi",
        ],
    ),
    _spec(
        "dev-11",
        "dev",
        111,
        "nih",
        "Non-IND study: no 1572, IB or financial disclosure required",
        ["stale_cv:pi", "drop_calibration:asset2"],
        ["departed_staff:pharmacist", "superseded_protocol"],
        under_ind=False,
    ),
    _spec(
        "dev-12",
        "dev",
        112,
        "flat",
        "Consent, license state, training and IRB-on-1572 issues",
        [
            "consent_unapproved",
            "license_wrong_state:subi",
            "drop_protocol_training:lab_technician",
            "calibration_due_soon:asset0",
            "form1572_wrong_irb",
        ],
    ),
    _spec(
        "hold-01",
        "holdout",
        201,
        "flat",
        "Clean binder with traps",
        traps=["name_variants:subi", "lab_alias:local_lab", "departed_staff:nurse"],
    ),
    _spec(
        "hold-02",
        "holdout",
        202,
        "florence",
        "Lapsed IRB approval and training",
        ["irb_expired", "gcp_expired:coordinator", "stale_cv:subi", "drop_normal_ranges:local_lab"],
    ),
    _spec(
        "hold-03",
        "holdout",
        203,
        "nih",
        "Wrong PI on 1572, old signature page, missing central lab cert",
        ["form1572_former_pi", "protocol_sig_old_version", "drop_lab_certificates:central_lab", "gcp_expiring:nurse"],
    ),
    _spec(
        "hold-04",
        "holdout",
        204,
        "flat",
        "Boundary dates and version drift",
        [
            "license_expires_on_activation:pi",
            "training_old_version:subi",
            "calibration_due_soon:asset1",
            "irb_expiring",
        ],
        ["misleading_1572_filename"],
    ),
    _spec(
        "hold-05",
        "holdout",
        205,
        "florence",
        "No delegation log and no IRB approval",
        [
            "drop_delegation_log",
            "drop_irb_approval",
            "drop_financial_disclosure:subi",
            "license_expiring:pi",
            "drop_license:subi",
        ],
    ),
]


def make(spec: BinderSpec) -> tuple[Truth, World]:  # noqa: F821
    world = generate(spec.seed, under_ind=spec.under_ind)
    bench = Bench(world=world, docs=build(world, spec.layout))
    for name, target in spec.traps:
        TRAPS[name](bench, target)
    expected = [e for name, target in spec.defects for e in DEFECTS[name](bench, target)]
    paths = [d.path for d in bench.docs]
    if len(paths) != len(set(paths)):
        raise ValueError(f"{spec.id}: two documents share a path; one PDF would overwrite the other")
    truth = Truth(
        spec=spec,
        as_of=world.as_of,
        activation_date=world.activation_date,
        expected=expected,
        documents=sorted(bench.docs, key=lambda d: d.path),
    )
    return truth, world


def write(spec: BinderSpec, root: Path) -> Truth:
    truth, world = make(spec)
    folder = root / spec.split / spec.id
    shutil.rmtree(folder, ignore_errors=True)
    for doc in truth.documents:
        render(world, doc, folder / "binder")
    (folder / "truth.json").write_text(truth.model_dump_json(indent=1))
    return truth


def load_truth(binder_dir: Path) -> Truth:
    return Truth.model_validate_json((binder_dir / "truth.json").read_text())


def binder_dirs(root: Path, split: str) -> list[Path]:
    splits = ["dev", "holdout"] if split == "all" else [split]
    return sorted(p for s in splits for p in (root / s).glob("*") if (p / "truth.json").exists())

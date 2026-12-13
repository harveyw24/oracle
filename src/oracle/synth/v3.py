"""Benchmark dataset v3: dataset v2 plus held-out issue types the auditor has no check for.

Each v3 binder is its v2 twin (same seed, layout, shared defects and traps) with the held-out records filed
(`held_out=True`: sponsor task matrix, hazmat training certificates for specimen shippers, the IP accountability
record) and held-out defects and traps from `synth/truth/defects.py` added. Ids k01-k18 (dev) and m01-m06 (holdout)
are new. Hazmat training (`hazmat_expired`) appears only in holdout, to test generalization to an unseen type.

    uv run python -m oracle.synth.v3
"""

import sys
from pathlib import Path

from oracle.synth.dataset import BinderSpec, write
from oracle.synth.v2 import SPECS as V2

ROOT = Path("data/v3")

HELD_OUT = {
    "e01": ([], ["hazmat_near_limit:lab_technician", "hazmat_not_shipper:nurse"]),
    "e02": (["investigator_task_to_staff:coordinator2", "darf_balance_error"], []),
    "e03": (
        ["investigator_task_to_staff:nurse3", "investigator_task_to_staff:coordinator", "darf_receipt_mismatch"],
        [],
    ),
    "e04": (["investigator_task_to_staff:nurse2"], ["hazmat_not_shipper:pharmacist"]),
    "e05": (["darf_balance_error"], ["hazmat_near_limit:lab_technician"]),
    "e06": (["investigator_task_to_staff:coordinator2", "investigator_task_to_staff:nurse4"], []),
    "e07": (["darf_receipt_mismatch", "investigator_task_to_staff:nurse2"], []),
    "e08": (["investigator_task_to_staff:coordinator"], ["hazmat_near_limit:lab_technician"]),
    "e09": (["darf_balance_error", "investigator_task_to_staff:coordinator"], []),
    "e10": (["investigator_task_to_staff:nurse", "investigator_task_to_staff:coordinator2"], []),
    "e11": (["darf_receipt_mismatch"], ["hazmat_not_shipper:nurse"]),
    "e12": (["investigator_task_to_staff:coordinator"], []),
    "e13": (["darf_balance_error", "investigator_task_to_staff:nurse3"], []),
    "e14": (["investigator_task_to_staff:nurse2", "investigator_task_to_staff:coordinator"], []),
    "e15": (["darf_receipt_mismatch"], ["hazmat_near_limit:lab_technician"]),
    "e16": (["darf_balance_error", "investigator_task_to_staff:nurse2"], []),
    "e17": (["investigator_task_to_staff:nurse3"], []),
    "e18": (["darf_receipt_mismatch"], []),
    "g01": ([], ["hazmat_near_limit:lab_technician", "hazmat_not_shipper:nurse2"]),
    "g02": (["hazmat_expired:lab_technician", "investigator_task_to_staff:coordinator2"], []),
    "g03": (["darf_balance_error", "investigator_task_to_staff:nurse2", "hazmat_expired:lab_technician"], []),
    "g04": (["investigator_task_to_staff:coordinator", "darf_receipt_mismatch"], []),
    "g05": (["hazmat_expired:lab_technician", "investigator_task_to_staff:coordinator2"], []),
    "g06": (["darf_balance_error", "hazmat_expired:lab_technician"], []),
}
IDS = {**{f"e{i:02d}": f"k{i:02d}" for i in range(1, 19)}, **{f"g{i:02d}": f"m{i:02d}" for i in range(1, 7)}}


def _parse(items: list[str]) -> list[tuple[str, str]]:
    return [tuple(item.split(":")) if ":" in item else (item, "") for item in items]


def _v3(spec: BinderSpec) -> BinderSpec:
    defects, traps = HELD_OUT[spec.id]
    return spec.model_copy(
        update={
            "id": IDS[spec.id],
            "held_out": True,
            "defects": [*spec.defects, *_parse(defects)],
            "traps": [*spec.traps, *_parse(traps)],
        }
    )


SPECS = [_v3(spec) for spec in V2]


def main() -> None:
    wanted = set(sys.argv[1:])
    for spec in SPECS:
        if not wanted or spec.id in wanted:
            truth = write(spec, ROOT)
            print(spec.id, len(truth.documents), "documents", len(truth.expected), "expected")


if __name__ == "__main__":
    main()

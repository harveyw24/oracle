"""Benchmark dataset v4: v3 binders made harder for a native agent that reads every page.

Each v4 binder is built on a v3 twin's shared defects and traps (`k01`→`p01`, `m01`→`q01`) in a new world with
an extra-large team, long documents, and the records of four more held-out issue types (`harder=True`): a sponsor site
management plan that buries the rules, an IP handling log, shipment temperature monitor reports, a protocol deviation
log beside the IRB correspondence log, and central laboratory processing certifications. The auditor has no check
for any of them. Ids p01-p18 (dev) and q01-q06 (holdout) are new.

    uv run python -m oracle.synth.v4
"""

import sys
from pathlib import Path

from oracle.synth.dataset import BinderSpec, make, write
from oracle.synth.v3 import SPECS as V3

ROOT = Path("data/v4")
SEED_OFFSET = 2000

ALWAYS_TRAPS = [
    "handling_by_nurse_verified",
    "deviation_minor_unreported:minor",
    "certification_not_delegated:coordinator",
]
CLEAN = {"k01", "m01"}


def _items(items: list[str]) -> list[tuple[str, str]]:
    return [tuple(item.split(":")) if ":" in item else (item, "") for item in items]


def _new(index: int, clean: bool, twin: BinderSpec) -> tuple[list[str], list[str]]:
    """Held-out defects and traps for the binder at position `index` (0-based) of the 24. Targets avoid every person
    the twin's defects and traps already act on, so no two defects share a person."""
    used = {t for _, t in [*twin.defects, *twin.traps] if t}
    no_log = any(name == "drop_delegation_log" for name, _ in twin.defects)

    def pick(*candidates: str) -> str:
        roles = {c.rstrip("0123456789") for c in candidates}
        pool = [*candidates, *roles, *(f"{r}{n}" for r in roles for n in range(2, 5 if r == "lab_technician" else 8))]
        target = next(c for c in pool if c not in used)
        used.add(target)
        return target

    traps = [
        *ALWAYS_TRAPS,
        "deviation_at_limit:9",
        "deviation_at_limit:8",
        f"certification_near_limit:{pick('nurse2', 'nurse6')}",
    ]
    excursion = index % 2 == 0 and not clean
    if not excursion:
        traps.append("logger_excursion_resolved:0" if index % 4 == 1 else "logger_at_limit:0")
    if clean:
        return [], traps
    defects = []
    if excursion:
        defects.append("logger_excursion:0")
    if not no_log:
        first = pick(["nurse3", "coordinator2", "nurse4"][index % 3])
        defects.append(f"handling_undelegated:{first}")
        if index % 2 == 0:
            defects.append(f"handling_undelegated:{pick('coordinator3', 'coordinator4')}")
        if index % 3 == 0:
            defects.append(f"certification_lapsed:{pick('nurse6', 'nurse7')}")
        elif index % 3 == 1:
            defects.append(f"certification_missing:{pick('lab_technician2', 'lab_technician3')}")
        else:
            defects.append(f"certification_lapsed:{pick('lab_technician2', 'lab_technician3')}")
        defects.append(f"certification_lapsed:{pick('nurse5', 'nurse7', 'nurse4')}")
        if index % 3 != 1:
            defects.append(f"certification_missing:{pick('nurse1', 'nurse8')}")
    defects.append(f"deviation_report_late:{index % 3}")
    defects.append(f"deviation_report_late:{3 + index % 3}")
    defects.append(f"deviation_unreported:{6 + index % 2}")
    return defects, traps


KINDS = ("opioid", "benzodiazepine", "antibody", "small_molecule")
DEA_DEFECTS = ("dea_schedule_missing", "dea_expires_before_activation", "dea_other_location")


def _configuration(index: int, clean: bool, twin: BinderSpec) -> tuple[list[str], list[str]]:
    """The trial's configuration (product, population, languages) and the defects that break what it requires.
    Look-alike binders carry the same configuration with every record in place, or a configuration that needs none."""
    pi_change = any(name == "pi_change" for name, _ in twin.defects)
    kind = "opioid" if pi_change else KINDS[index % 4]
    pediatric, spanish = index % 3 == 1, index % 2 == 0
    population = ("ped53" if index % 2 == 0 else "ped52") if pediatric else "adult"
    short_form = spanish and index % 6 == 2
    language = ("esshort" if short_form else "es") if spanish else "en"
    traps = [f"configured:{kind}.{population}.{language}", f"deviation_found_late:{(index + 1) % 3}"]
    if clean:
        return [], traps
    defects = []
    if pi_change:
        defects.append("dea_former_pi")
    elif kind == "opioid":
        defects.append(DEA_DEFECTS[index // 4 % 3])
    elif kind == "benzodiazepine" and index % 8 == 5:
        defects.append("dea_expires_before_activation")
    if pediatric and index % 6 != 4:
        defects.append("assent_missing")
    if population == "ped53" and index != 10:
        defects.append("permission_one_parent")
    if short_form:
        if index != 8:
            defects.append("short_form_no_summary")
    elif spanish and index % 8 != 6:
        defects.append("translation_missing" if index % 4 == 0 else "translation_outdated")
    return defects, traps


def _v4(spec: BinderSpec, index: int) -> BinderSpec:
    """The twin's seed plus an offset, moved on until the world is valid (large teams can share a name or initials)."""
    defects, traps = _new(index, spec.id in CLEAN, spec)
    config_defects, config_traps = _configuration(index, spec.id in CLEAN, spec)
    defects, traps = [*defects, *config_defects], [*traps, *config_traps]
    update = {
        "id": ("p" if spec.split == "dev" else "q") + spec.id[1:],
        "staffing": "xlarge",
        "harder": True,
        "defects": [*spec.defects, *_items(defects)],
        "traps": [*spec.traps, *_items(traps)],
    }
    for seed in range(spec.seed + SEED_OFFSET, spec.seed + SEED_OFFSET + 50):
        candidate = spec.model_copy(update={**update, "seed": seed})
        try:
            make(candidate)
        except ValueError, AssertionError, IndexError, StopIteration:
            continue
        return candidate
    raise ValueError(f"no valid seed for {spec.id}")


SPECS = [_v4(spec, i) for i, spec in enumerate(V3)]


def main() -> None:
    wanted = set(sys.argv[1:])
    for spec in SPECS:
        if not wanted or spec.id in wanted:
            truth = write(spec, ROOT)
            print(spec.id, len(truth.documents), "documents", len(truth.expected), "expected")


if __name__ == "__main__":
    main()

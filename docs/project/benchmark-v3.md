# Benchmark dataset v3

Built 2026-12-13 on branch `dataset-v2` (from `harder-binders` b6ec71d). Agent v4 found every planted issue on v2
(weighted recall 1.0 on e09 and e14) because each issue type is defined by an auditor check that v4 runs. v3 adds
**held-out issue types**: the generator declares and verifies them under `src/oracle/synth/truth/`, and the auditor
has no check, definition or rule for them (AGENTS.md, "Two worlds").

```
data/v3/<split>/<id>/binder/          the PDFs an auditor sees
data/v3/keys/<split>/<id>/truth.json  spec, dates, expected findings (held-out ones carry title and tier)
data/v3/keys/<split>/<id>/manifest.json  the world, including the held-out records (`held_out`)
data/v3/freeze.json                   sha256 of every v3 holdout file and key (dataset "v3")
```

Ids are new: dev `k01`-`k18`, holdout `m01`-`m06`. Each v3 binder is its v2 twin (`e01`→`k01`, `g01`→`m01`: same
seed, layout, shared defects and traps) with the held-out records filed and held-out defects and traps added. Specs:
`src/oracle/synth/v3.py`. Regenerate with `uv run python -m oracle.synth.v3` (deterministic; v1 and v2 regenerate
byte-identical). Replay with `uv run oracle eval --data data/v3 --split dev` (also `--system graph`, `--split
holdout`); `tests/test_held_out.py` checks every v3 key.

## Held-out issue types

Sources and what was read: `docs/research/verified/held-out-issue-types.md`.

| Check (generator only) | Tier | What the binder shows | Source | Defects | Traps | Splits |
| --- | --- | --- | --- | --- | --- | --- |
| `delegation.sponsor_matrix_task` | P1 | Sponsor task matrix says eligibility (B), history and physical (C), lab/ECG review (F) are investigator-only; the delegation log gives B to a coordinator or C to a nurse | NCI DCP CP-CTNet Delegation of Tasks Log master task list [F] | `investigator_task_to_staff:<target>` | coordinators holding consent (A) are allowed by the matrix | dev 17 in 13 binders; holdout 4 in 4 |
| `ip.accountability_discrepancy` | P2 | The DARF's balance column is not reduced after a removal, or its receipt quantity disagrees with the IP shipment receipt | 21 CFR 312.62(a) [F]; CTMB auditing guidelines 2025 [F, earlier] | `darf_balance_error`, `darf_receipt_mismatch` | every DARF has one or two damaged-kit returns that do reduce the balance | dev 10; holdout 3 |
| `shipping.hazmat_training_lapsed` | P2 | A specimen shipper (task O) whose DOT hazmat certificate is more than three years before activation | 49 CFR 172.704(c)(2), (d) [F] | `hazmat_expired:<target>` | `hazmat_near_limit` (2.9 years, ground course), `hazmat_not_shipper` (old certificate, no shipping task) | **holdout only** (4); dev has the traps |

The matrix, the hazmat certificates and the DARF are filed in every v3 binder, clean ones included, so their
presence is no tell. They render as `Other` documents with no typed facts: the auditor's fact model
(`documents.py`) is unchanged. Hazmat is held out of dev to test generalization to an issue type the auditor has
never seen in tuning.

Truth replay: auditor rules (`checks.audit`, or the graph engine) reproduce the shared types and
`synth.truth.verify.held_out_findings` the held-out ones from the manifest; together 0 missing and 0 unexpected on
all 24 binders. Grading reads held-out titles and tiers from the key (`Expected.title`, `Expected.tier`) through
`check_tier` and `check_title`; the answer key's issue text and reference paths come from the verifier.

## Stats

| | dev | holdout |
| --- | --- | --- |
| binders | 18 | 6 |
| clean | 1 (k01) | 1 (m01) |
| binders with a held-out finding | 17 of 17 with defects | 5 of 5 |
| PDFs | 1751 | 595 |
| pages | 2467 | 856 |
| expected findings | 192 (P0 16, P1 91, P2 65, P3 20) | 64 (P0 4, P1 29, P2 26, P3 5) |
| held-out findings | 27 (14%; 57.5 of 409 tier weight) | 11 (17%) |
| per defect binder | 9-14 | 11-16 |

## Binders (held-out additions only; shared defects and traps are those of the v2 twin in benchmark-v2.md)

| id | v2 twin | study | layout | PDFs | pages | expected | held-out | held-out defects | held-out traps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| k01 | e01 | IND | florence | 110 | 153 | 0 | 0 | none | `hazmat_near_limit:lab_technician`, `hazmat_not_shipper:nurse` |
| k02 | e02 | non-IND | tmf | 95 | 135 | 10 | 2 | `investigator_task_to_staff:coordinator2`, `darf_balance_error` | |
| k03 | e03 | IND | nih | 103 | 146 | 14 | 3 | `investigator_task_to_staff:nurse3`, `investigator_task_to_staff:coordinator`, `darf_receipt_mismatch` | |
| k04 | e04 | IND | flat | 111 | 151 | 9 | 1 | `investigator_task_to_staff:nurse2` | `hazmat_not_shipper:pharmacist` |
| k05 | e05 | IND | nih | 105 | 148 | 12 | 1 | `darf_balance_error` | `hazmat_near_limit:lab_technician` |
| k06 | e06 | IND | tmf | 105 | 162 | 12 | 2 | `investigator_task_to_staff:coordinator2`, `investigator_task_to_staff:nurse4` | |
| k07 | e07 | IND | florence | 101 | 138 | 11 | 2 | `darf_receipt_mismatch`, `investigator_task_to_staff:nurse2` | |
| k08 | e08 | non-IND | nih | 89 | 124 | 11 | 1 | `investigator_task_to_staff:coordinator` | `hazmat_near_limit:lab_technician` |
| k09 | e09 | IND | tmf | 103 | 147 | 10 | 2 | `darf_balance_error`, `investigator_task_to_staff:coordinator` | |
| k10 | e10 | IND | florence | 99 | 137 | 9 | 2 | `investigator_task_to_staff:nurse`, `investigator_task_to_staff:coordinator2` | |
| k11 | e11 | IND | nih | 102 | 140 | 9 | 1 | `darf_receipt_mismatch` | `hazmat_not_shipper:nurse` |
| k12 | e12 | non-IND | flat | 75 | 128 | 11 | 1 | `investigator_task_to_staff:coordinator` | |
| k13 | e13 | IND | florence | 103 | 141 | 12 | 2 | `darf_balance_error`, `investigator_task_to_staff:nurse3` | |
| k14 | e14 | IND | tmf | 94 | 134 | 13 | 2 | `investigator_task_to_staff:nurse2`, `investigator_task_to_staff:coordinator` | |
| k15 | e15 | non-IND | nih | 92 | 130 | 12 | 1 | `darf_receipt_mismatch` | `hazmat_near_limit:lab_technician` |
| k16 | e16 | IND | flat | 78 | 113 | 14 | 2 | `darf_balance_error`, `investigator_task_to_staff:nurse2` | |
| k17 | e17 | IND | florence | 103 | 143 | 14 | 1 | `investigator_task_to_staff:nurse3` | |
| k18 | e18 | IND | tmf | 83 | 97 | 9 | 1 | `darf_receipt_mismatch` | |
| m01 | g01 | IND | nih | 110 | 150 | 0 | 0 | none | `hazmat_near_limit:lab_technician`, `hazmat_not_shipper:nurse2` |
| m02 | g02 | non-IND | flat | 94 | 134 | 11 | 2 | `hazmat_expired:lab_technician`, `investigator_task_to_staff:coordinator2` | |
| m03 | g03 | IND | tmf | 101 | 161 | 16 | 3 | `darf_balance_error`, `investigator_task_to_staff:nurse2`, `hazmat_expired:lab_technician` | |
| m04 | g04 | IND | florence | 103 | 146 | 13 | 2 | `investigator_task_to_staff:coordinator`, `darf_receipt_mismatch` | |
| m05 | g05 | IND | nih | 107 | 147 | 13 | 2 | `hazmat_expired:lab_technician`, `investigator_task_to_staff:coordinator2` | |
| m06 | g06 | non-IND | tmf | 80 | 118 | 11 | 2 | `darf_balance_error`, `hazmat_expired:lab_technician` | |

## Spot checks

Dev only, Sonnet 5.5 judge, @medium auditors ([results.md](results.md#dataset-v3-spot-checks-2026-12-13)).

| Arm | Binders | Score | Weighted recall | Found | Held-out found | FP | $ (auditor + judge) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| agent v4 (Haiku 5.5) | k09, k14 | 0.777 | 0.806 | 19/23 | 0/4 | 9 | 0.21 |
| agent v4 (Haiku 5.5) | k03 | 0.654 | 0.641 | 10/14 | 0/3 | 4 | 0.21 |
| native Haiku 5.5 | k09, k14 | 0.586 | 0.778 | 17/23 | 4/4 | 23 | 0.94 |
| native Haiku 5.5 | k03 | 0.652 | 0.846 | 12/14 | 2/3 | 8 | 0.44 |

Agent v4 catches the shared types and none of the held-out ones; native Haiku, reading pages, finds most held-out
ones. On v2 the same agent scored 0.914 with weighted recall 1.0 on e09 and e14.

## Freeze

`PYTHONPATH=src uv run python -m oracle.synth.freeze write data/v3 v3` writes `data/v3/freeze.json`; `... freeze
check data/v3` verifies it. The freeze commit is separate from the generator commits. Holdout baselines were not run.

## Known gaps

- **No device study.** 21 CFR 812.43(c) supports an investigator-agreement type, but the protocol, consent, IB and
  label corpus is drug-specific; a device binder needs its own corpus first.
- **Delegation-gap severity by duration** (CTMB 30-day rule) is not built: it would put a second tier on the row
  that already fires the shared `delegation.authorized_after_start`.
- **312.62(a) is an IND rule.** Three DARF defects sit in non-IND binders (k02, k15, m06); there the basis is the
  sponsor's accountability requirement (CTMB) and GCP product accountability, not 312.62.
- **Held-out records are text-layer PDFs.** None is among the five scans per binder.
- **The held-out share of tier weight is 14% on dev**, so an auditor perfect on shared types and blind to held-out
  ones tops out near weighted recall 0.86.

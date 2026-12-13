# Benchmark dataset v4

Built 2026-12-13 on branch `harder-binders`. v3 left native Haiku at score 0.652 (weighted recall 0.92, 10 false
positives per binder) because every issue it planted could be found by reading the right page. v4 is v3 made harder
for a native reader: a larger team and more documents, four more held-out issue types whose rules are buried in a
sponsor plan and whose violations are joins across two or three records, and more look-alikes. **The target (native
Haiku below 0.5 on dev) was not reached**: see "Spot checks".

```
data/v4/<split>/<id>/binder/          the PDFs an auditor sees
data/v4/keys/<split>/<id>/truth.json  spec, dates, expected findings (held-out ones carry title and tier)
data/v4/keys/<split>/<id>/manifest.json  the world, including the held-out records (`held_out`)
data/v4/freeze.json                   sha256 of every v4 holdout file and key (dataset "v4")
```

Ids are new: dev `p01`-`p18`, holdout `q01`-`q06`. Each v4 binder takes its v3 twin's shared defects, traps and held-out
types (`k01`→`p01`, `m01`→`q01`; the seed is the twin's plus 2000, moved on until the world is valid) and builds them in
a larger world (`staffing="xlarge"`) with the v4 records (`harder=True`, `synth/v4.py`). Regenerate with
`uv run python -m oracle.synth.v4`; deterministic (regenerated twice, identical bytes; v1, v2 and v3 regenerate with
no change). Replay: `uv run oracle eval --system oracle --split dev --data data/v4` (and `holdout`); `tests/test_v4.py`
checks every key.

## Difficulty levers

- **Larger binders.** `xlarge` staffing adds a sub-investigator, one or two coordinators, three or four nurses, a
  pharmacist and one or two technicians to the v2 "large" team (about 25-30 people, six late joiners with their own
  delegation and training dates). Binders have 122-159 PDFs and 170-222 pages (v3: 75-111 PDFs, 97-162 pages).
- **A long sponsor document that carries the rules.** Every v4 binder files a nine-section Sponsor Site Management
  Plan. Four of its rules (sections 5, 6 and 7) are the requirements behind the new types; nothing else in the binder
  states them.
- **Joins across three or more records.** A handling entry (log) is checked against the delegation log and plan; a
  deviation (log) against the IRB correspondence log and the plan's window; a certificate against the delegation log,
  the plan's validity and the activation date; a temperature monitor report against the plan's range and the shipment
  receipt that ticks "within range".
- **Subtle margins.** Late reports are 1-2 days over the window; certificates lapse 1-20 days before activation (still
  valid on the audit date); excursions are 0.2-0.4 °C over 8 °C with the logger alarm threshold (9 °C) not triggered.
- **More look-alikes.** Every binder has the v3 traps plus: nurses and coordinators in the verified-by column,
  minor deviations with no IRB submission, a certificate for a non-processor, certificates 1-3 weeks short of
  expiring, major deviations reported on the last allowed day, and an excursion with a filed sponsor disposition or a
  reading of exactly 8.0 °C.
- **Held-out share.** 46% of dev findings (142 of 307) are of types the auditor has no check for.

## Held-out issue types (new in v4)

Sources and what was read: `docs/research/verified/held-out-issue-types.md` ("Dataset v4 held-out issue types").
Verifiers: `synth/truth/verify.py`; records `synth/truth/records.py`; pages `synth/truth/render.py`; defects and
traps `synth/truth/defects.py`. None is in `definitions.py`, `graph/` or `checks/`.

| Check (generator only) | Tier | What the binder shows | Source | Defects | Traps | Dev / holdout |
| --- | --- | --- | --- | --- | --- | --- |
| `ip.handling_undelegated` | P1 | IP Handling Log entries performed by a nurse or coordinator; plan section 5: only the IP task (M) performs; delegation log gives M to pharmacists | 21 CFR 312.61 [F]; ICH E6(R2) 4.1.5, 4.6.2 [F] | `handling_undelegated:<target>` | `handling_by_nurse_verified` | 24 / 7 |
| `ip.shipment_excursion_unresolved` | P1 | Shipment Temperature Monitor Report above the plan's 8 °C while the receipt says within range and no disposition is filed | ICH E6(R2) 4.6.4 [F]; 21 CFR 312.62(a) [F] | `logger_excursion:<n>` | `logger_excursion_resolved`, `logger_at_limit` | 8 / 2 |
| `deviation.irb_report_late` | P1 | Major deviation reported to the IRB after the plan's 5/7/10-day window, or never; read from the deviation log and the IRB correspondence log | 21 CFR 312.66 [F]; ICH E6(R2) 4.5.2-4.5.4 [F] | `deviation_report_late:<n>`, `deviation_unreported:<n>` | `deviation_at_limit`, `deviation_minor_unreported` | 51 / 15 |
| `training.sponsor_certification_lapsed` | P2 | Staff delegated specimen processing (K) whose central-lab certification is older than the plan's 12 or 18 months at activation, or missing | ICH E6(R2) 4.1.5, 4.2.4 [F] | `certification_lapsed:<target>`, `certification_missing:<target>` | `certification_near_limit`, `certification_not_delegated` | 32 / 10 |

The v3 held-out types are kept (`delegation.sponsor_matrix_task` 17 dev / 4 holdout, `ip.accountability_discrepancy`
10 / 3, `shipping.hazmat_training_lapsed` holdout only, 4). The regulatory text gives no number of days or degrees: the
window, range and validity are the sponsor's parameters printed in the plan, and the research note says so.

The v4 traps are registered in `truth.defects.V4_TRAPS`, not `TRAPS`, so `tests/web/test_catalog_traps.py` (which
requires a web label for every held-out trap) stays green without editing `web/catalog.py`. Add labels there and move
them into `TRAPS` if the dashboard should show them.

Other generator changes: `validate.log_violations` skips the three new log records (they have their own rule); the
blank "Protocol Deviation Log" noise page is replaced by the filled one in v4 binders; `held_out_page` renders the
deviation log only when it has rows, so v3 is byte-identical.

## Stats

| | dev | holdout |
| --- | --- | --- |
| binders | 18 | 6 |
| clean | 1 (p01) | 1 (q01) |
| PDFs | 2553 | 826 |
| pages | 3421 | 1123 |
| expected findings | 307 (P0 16, P1 174, P2 97, P3 20) | 98 (P0 4, P1 53, P2 36, P3 5) |
| held-out findings | 142 (46%) | 45 (46%) |
| per defect binder | 12-22 | 17-24 |

## Binders

All twin shared defects and traps are those of the v3 twin (benchmark-v3.md, benchmark-v2.md); layouts and study type
carry over. p18 (twin k18) has no delegation log, so the handling and certification types are left out there.

| id | layout | study | PDFs | pages | expected | held-out | new in v4 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| p01 | florence | IND | 149 | 193 | 0 | 0 | 0 |

| p02 | tmf | non-IND | 131 | 179 | 16 | 8 | 6 |

| p03 | nih | IND | 143 | 190 | 22 | 11 | 8 |

| p04 | flat | IND | 153 | 201 | 15 | 7 | 6 |

| p05 | nih | IND | 144 | 196 | 20 | 9 | 8 |

| p06 | tmf | IND | 159 | 222 | 18 | 8 | 6 |

| p07 | florence | IND | 145 | 193 | 19 | 10 | 8 |

| p08 | nih | non-IND | 130 | 178 | 17 | 7 | 6 |

| p09 | tmf | IND | 146 | 195 | 18 | 10 | 8 |

| p10 | florence | IND | 140 | 188 | 15 | 8 | 6 |

| p11 | nih | IND | 140 | 186 | 17 | 9 | 8 |

| p12 | flat | non-IND | 122 | 183 | 17 | 7 | 6 |

| p13 | florence | IND | 142 | 190 | 20 | 10 | 8 |

| p14 | tmf | IND | 145 | 194 | 19 | 8 | 6 |

| p15 | nih | non-IND | 137 | 186 | 20 | 9 | 8 |

| p16 | flat | IND | 142 | 191 | 20 | 8 | 6 |

| p17 | florence | IND | 141 | 186 | 22 | 9 | 8 |

| p18 | tmf | IND | 144 | 170 | 12 | 4 | 3 |

| q01 | nih | IND | 143 | 190 | 0 | 0 | 0 |

| q02 | flat | non-IND | 126 | 175 | 17 | 8 | 6 |

| q03 | tmf | IND | 139 | 203 | 24 | 11 | 8 |

| q04 | florence | IND | 148 | 197 | 19 | 8 | 6 |

| q05 | nih | IND | 139 | 182 | 21 | 10 | 8 |

| q06 | tmf | non-IND | 131 | 176 | 17 | 8 | 6 |


## Spot checks

Native Haiku 5.5 (`claude:claude-haiku-5-5@medium`), dev binders p03, p14, p16 only, Sonnet 5.5 judge. No holdout was run.

| Round | Dataset state | Score | Weighted recall | Found | FP | $ (auditor + judge) | Run |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | first build (fewer held-out defects per binder, 6 deviations, certificates 1.5 months past) | 0.593 | 0.766 | 42/56 | 24 | 1.53 + 0.24 | `runs/v4-spot-haiku` |
| 2 | this dataset (more deviations and defects, subtler margins) | 0.667 | 0.874 | 50/61 | 23 | 1.50 + 0.25 | `runs/v4-spot-haiku-r2` |

(v3 holdout, native Haiku: 0.652, weighted recall 0.92, 10 FP per binder.) Both rounds miss the 0.5 target.

What the checks show:

- Haiku found every held-out finding it was asked about in round 2 (deviations 9/9, certificates 6/6, handling 4/4,
  excursion 1/1, matrix 5/5). The plan states the rule in a few lines; a model that reads the plan and the logs applies
  it. In round 1 it missed handling 3/4, deviations 2/5.
- Round 2 raised the score because it added held-out defects the native reader finds. More such findings lifts recall.
- What Haiku missed in both rounds is the shared, document-presence kind: IP label caution statement (0/2 both
  rounds), normal ranges incomplete, CTA missing, emergency unblinding procedure, protocol and system training
  records, name mismatch. These are single-binder omissions that need knowing what should exist.
- Precision stayed near 0.6 (23-24 false positives over 3 binders, about 8 per binder). A miss costs 4x a false
  positive, so the score will not fall below 0.5 without recall near 0.6.

Spend: $3.52 of the $4 cap (two rounds).

## Next levers (not done; no budget left for a third round)

- Take the rule out of a few explicit lines. Put the requirement inside protocol appendices or a long sponsor
  document of 30+ pages and state it once, in passing, so a skimming reader does not meet it.
- Prefer omission-type held-out issues (what should be in the binder, from a study property stated elsewhere) over
  value-comparison ones; Haiku catches comparisons but misses omissions.
- Raise volume where Haiku cuts corners: more people per binder with per-person records (cap of 20 issues in the
  prompt also bounds its recall once a binder has 20+ expected findings; p03 and p17 have 22).
- Cap on prediction count: the brief asks for at most 20 issues, so binders with more than 20 expected findings
  cap native recall by construction (p03, p07, p13, p17, q03, q05 are near or over it).

## Freeze

`PYTHONPATH=src uv run python -m oracle.synth.freeze write data/v4 v4` wrote `data/v4/freeze.json` (874 files);
`... freeze check data/v4` verifies it. The freeze commit is separate from the generator commit. Holdout baselines
were not run.

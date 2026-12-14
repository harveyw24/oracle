# Benchmark dataset v4

Built 2026-12-13 on branch `harder-binders`, rebuilt the same day. The first build left native Haiku at 0.593 and
0.667 on dev p03, p14 and p16: every new rule was stated plainly in a Sponsor Site Management Plan, so Haiku found all
20 held-out items it was asked about. The rebuild takes the rules out of the plan, adds held-out requirements that
follow from what the trial is (product, ages, languages) rather than from any statement in the binder, adds chains
(a change of PI or a consent revision makes another record wrong), and adds look-alikes that punish calendar
arithmetic. **Native Haiku fell to 0.563 on the round-2 spot check (from 0.667), not below the 0.5 target.**

```
data/v4/<split>/<id>/binder/          the PDFs an auditor sees
data/v4/keys/<split>/<id>/truth.json  spec, dates, expected findings (held-out ones carry title and tier)
data/v4/keys/<split>/<id>/manifest.json  the world, including the held-out records (`held_out`)
data/v4/freeze.json                   sha256 of every v4 holdout file and key (dataset "v4", 887 files)
```

Ids: dev `p01`-`p18`, holdout `q01`-`q06`. Each v4 binder takes its v3 twin's shared defects, traps and held-out
types (`k01`→`p01`, `m01`→`q01`) in an `xlarge` world (seed = twin + 2000, moved on until the world is valid) with the
v4 records (`harder=True`) and a trial configuration (`configured:<product>.<population>.<language>` in
`synth/v4.py`). Regenerate with `uv run python -m oracle.synth.v4`; deterministic, and v1, v2 and v3 regenerate with
no change. Replay: `uv run oracle eval --system oracle --split dev --data data/v4` (and `holdout`): 335 and 106
declared findings, 0 missing, 0 unexpected. `tests/test_v4.py` checks every key.

## v4.1 (2026-12-13): generator inconsistencies fixed

An auditor run on dev reported findings that no key declares. All three were accidents of the generator, not
defects; no expected finding changed (335 and 106 declared, 0 missing, 0 unexpected on both systems).

- **Form stamps before the IRB letter.** Held-out forms (assent, Spanish consent, short-form summary) were stamped
  8-40 days after the consent version's own date, not after the IRB letter that approves it (p05, p11, p17, and
  the Spanish forms of p01, p07, q01). They are now stamped after the first IRB letter that approves that consent
  version; when none approves it (current consent unapproved: p05, p15, q03) after the IRB's latest letter.
- **Initial submission after the initial approval.** IRB-S0001 was dated 200-300 days before activation, independent
  of the approval letter (p08, p17, and others). It is now 14-45 days before the first IRB letter.
- **Adult wording in pediatric binders.** The study title, synopsis, inclusion criteria, welcome letter, recruitment
  flyer and the corpus passages (protocol, consent) said adults and 18 or older. `World.pediatric` (set from the
  `configured` trap, absent from adult manifests) turns them into children and adolescents aged 8 to 17;
  sentences about older patients are dropped. Applies to p02, p05, p08, p11, p14, p17, q02, q05.

Changed: PDFs of every binder with a Spanish form or an IRB log, and every pediatric binder (166 files); manifests of
all 24 binders; `truth.json` of the 8 pediatric binders, the protocol `title` fact only. `freeze.json` was rewritten
(887 files) because holdout PDFs and keys changed; no holdout result was read.

## v4.2 (2026-12-14): six more generator inconsistencies fixed

A second auditor run on dev (agent v5.4) reported findings no key declares. Review found no undeclared defect: six
were accidents of the generator (fixed below) and two were deliberate look-alikes (the affiliate-site IRB letter in
p07 and p14, and `hazmat_near_limit` in p01, p05, p08, p15 and q01). No expected finding changed (335 and 106
declared, 0 missing, 0 unexpected on both systems). All changes are in `synth/truth/` and apply to v4 only; `data/`,
`data/v2` and `data/v3` are untouched.

- **Plan sentence with no record.** The Sponsor Site Management Plan said each delegate's reading of the plan is
  recorded on the training log; no log has such entries. The sentence is removed (all 24 binders).
- **Kits staged during quarantine.** The IP handling log sampled "Kits staged for the first enrollment visit" while the
  receipt and pharmacy manual hold the kits in quarantine until the activation notice. The activity is now "Kits
  shelved in the quarantine area" (all 24).
- **Deviations before the study existed.** All 20 deviations in every binder predate the SIV, and the major texts
  described IP relabelling, specimen shipping, screening and consent discussions. Seven major texts now describe
  start-up events (a wrong shipping address, an uncontrolled requisition template, equipment staged for visits, an
  unfiled interpreter record, a database account before its training record). Dates are unchanged (all 24).
- **Synopsis duration.** The synopsis said 52 or 12 weeks; the protocol and consent say 24 weeks plus a 4-week
  follow-up. The synopsis keeps dose and schedule and drops the duration (antibody, benzodiazepine and small-molecule
  binders: 12 dev, 5 holdout).
- **Storage condition.** The pharmacy manual said 15-25 C in 15 binders (9 dev, 6 holdout) while the plan, the monitor
  and the verifier use 2-8 C. Every v4 manual now says "2-8 C, refrigerated". The required equipment is unchanged.
- **Unstamped parental permission.** The permission signature page now prints "IRB approved <date>" with the same
  stamp rule as the assent form (p02, p05, p08, p11, p14, p17, q02, q05).

Left as is: the sponsor activation line "complete for the activation review before IP is shipped" is shared with
v1-v3 and IP shipping before the activation notice is by design.

Changed: PDFs of the plan, handling log, deviation log, IRB log and, where affected, the synopsis, manual and permission
form; manifests and `truth.json` of the v4 binders (`expected` identical in all 24; the documents list also gained the
auditor-side `SponsorRequirements` fields added in agent v5.4, which shows in `truth.json` of binders that have the
sponsor requirements). Holdout PDFs changed, so `freeze.json` was rewritten (887 files); no holdout auditor result was
read.

## What changed in the rebuild

- **Rules out of the plan.** The Sponsor Site Management Plan no longer says who may perform IP handling, that an
  excursion needs a disposition, or that K-delegated staff need a current certificate. Its parameters appear once, in
  passing: the certificate's reissue interval inside "2. Roles", the deviation window inside a sentence of
  "3. Communication", the storage range inside "4. Monitoring". Sections 5-7 are short and rule-free.
- **Monitor report shows no range.** The shipment temperature monitor report drops "Specified range" and "Time outside
  range"; it shows the highest reading, the logger alarm limits (1-9 °C) and "Alarm not triggered". The 2-8 °C
  condition is in the plan and the label.
- **Working days, not calendar days.** The deviation window is in working days. Late reports are 1-2 working days
  over. The two at-limit traps in every binder land on the last working day, which is several calendar days past the
  window's number, so calendar arithmetic reports them falsely.
- **Occurrence versus awareness.** The deviation log has "Date occurred" and "Date aware". The window runs from
  awareness. One trap per binder (`deviation_found_late`) occurred well before the site knew of it and was reported in
  time from awareness.
- **One more per-person omission.** Binders with a delegation log and index % 3 != 1 drop one more nurse's central-lab
  certificate (`certification_missing`).
- **Trial configurations and their requirements** (below), each with look-alike binders where it does not apply.

## Held-out types new in the rebuild

Sources: `docs/research/verified/held-out-issue-types.md` ("Dataset v4 rebuild"), which quotes 21 CFR 50.20, 50.55,
1301.11, 1301.13, 1301.52, 312.69, 1308.12 and 1308.14 (read on Cornell LII 2026-12-13) and cross-cites
`2026-site-binder-requirements.md` (eCFR snapshot 2026-12-01; B2, B5, B7). Verifier: `configuration` in
`synth/truth/verify.py`; defects and the `configured` trap in `synth/truth/defects.py`; pages in `synth/truth/render.py`.
None is in `definitions.py`, `graph/` or `checks/`. The trigger is shown only by the Protocol Synopsis (product,
ages, languages) and the IRB's Subpart D letter; nothing in the binder states the requirement.

| Check (generator only) | Tier | Trigger | Defects (chain marked) | Look-alikes | Source | Dev / holdout |
| --- | --- | --- | --- | --- | --- | --- |
| `dea.registration_inadequate` | P1 | product is oxycodone ER (C-II) or an alprazolam combination (C-IV) | `dea_schedule_missing` (2N listed, 2 not), `dea_expires_before_activation` (valid on the audit date), `dea_other_location` (PI's private practice), `dea_former_pi` (chain: change of PI in p04) | alprazolam with schedules 3 3N 4 5; antibody and small-molecule studies with no certificate | 21 CFR 1301.11(a), 1301.13(a), (e)(1)(iv), 1301.12, 1301.52(b), 312.69, 1308.12(b)(1), 1308.14(c) | 7 / 2 |
| `consent.assent_missing` | P1 | ages 8 to 17 | `assent_missing` | pediatric binders with the assent form (p05, p11, q05); adults | 21 CFR 50.55(a), (g) | 3 / 1 |
| `consent.parental_permission_incomplete` | P1 | IRB Subpart D letter files the study under 50.53 | `permission_one_parent` | 50.52 with one parent line (p02, p08, p14, q02); 50.53 with two lines (p11) | 21 CFR 50.55(e), (f) | 2 / 1 |
| `consent.translation_missing` | P2 | "able to read and understand English or Spanish" | `translation_missing`, `translation_outdated` (chain: Spanish form is the version the consent amendment replaced), `short_form_no_summary` (short form without the IRB-approved written summary) | English-only; current Spanish form (p07, q05); Spanish short form with its summary (p09) | 21 CFR 50.20, 50.27(a), (b)(2) | 6 / 1 |

Considered and not planted: IBC approval for gene transfer (NIH Guidelines text could not be opened, so unverified);
CLIA personnel grandfathering after 2024-12-28 (final nursing pathway unverified); Diversity Action Plans and the
single-IRB / Parts 50 and 56 harmonization (draft or proposed, not in force).

The four first-build v4 types (`ip.handling_undelegated`, `ip.shipment_excursion_unresolved`,
`deviation.irb_report_late`, `training.sponsor_certification_lapsed`) and the v3 types
(`delegation.sponsor_matrix_task`, `ip.accountability_discrepancy`, `shipping.hazmat_training_lapsed`) are kept.

## Stats

| | dev | holdout |
| --- | --- | --- |
| binders | 18 | 6 |
| clean | 1 (p01) | 1 (q01) |
| PDFs | 2592 | 839 |
| pages | 3487 | 1144 |
| expected findings | 335 | 106 |
| held-out findings | 170 (51%) | 53 (50%) |
| configuration findings | 18 | 5 |

Held-out findings by type, dev / holdout: deviation late 51 / 15, certification 42 / 13, handling 24 / 7, matrix
17 / 4, accountability 10 / 3, excursion 8 / 2, DEA 7 / 2, translation 6 / 1, assent 3 / 1, permission 2 / 1, hazmat
0 / 4.

## Binders

Configuration is `product.population.language` (`ped52`/`ped53`: children under 21 CFR 50.52 or 50.53; `esshort`:
Spanish by short form). "v4 log types" counts the first-build v4 held-out findings (handling, excursion, deviation,
certification).

| id | layout | study | configuration | PDFs | pages | expected | held-out | v4 log types | configuration findings |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| p01 | florence | IND | opioid.adult.es | 152 | 197 | 0 | 0 | 0 | - |
| p02 | tmf | non-IND | benzodiazepine.ped52.en | 133 | 185 | 17 | 9 | 6 | `consent.assent_missing` |
| p03 | nih | IND | antibody.adult.esshort | 144 | 193 | 24 | 13 | 9 | `consent.translation_missing` |
| p04 | flat | IND | opioid.adult.en | 154 | 204 | 17 | 9 | 7 | `dea.registration_inadequate` |
| p05 | nih | IND | opioid.ped53.es | 149 | 202 | 23 | 12 | 8 | `dea.registration_inadequate`, `consent.parental_permission_incomplete`, `consent.translation_missing` |
| p06 | tmf | IND | benzodiazepine.adult.en | 160 | 224 | 20 | 10 | 7 | `dea.registration_inadequate` |
| p07 | florence | IND | antibody.adult.es | 146 | 195 | 20 | 11 | 9 | - |
| p08 | nih | non-IND | small_molecule.ped52.en | 133 | 182 | 18 | 8 | 6 | `consent.assent_missing` |
| p09 | tmf | IND | opioid.adult.esshort | 149 | 199 | 20 | 12 | 9 | `dea.registration_inadequate` |
| p10 | florence | IND | benzodiazepine.adult.en | 141 | 190 | 16 | 9 | 7 | - |
| p11 | nih | IND | antibody.ped53.es | 145 | 193 | 18 | 10 | 8 | `consent.translation_missing` |
| p12 | flat | non-IND | small_molecule.adult.en | 122 | 185 | 18 | 8 | 7 | - |
| p13 | florence | IND | opioid.adult.es | 143 | 192 | 23 | 13 | 9 | `dea.registration_inadequate`, `consent.translation_missing` |
| p14 | tmf | IND | benzodiazepine.ped52.en | 149 | 199 | 21 | 10 | 6 | `dea.registration_inadequate`, `consent.assent_missing` |
| p15 | nih | non-IND | antibody.adult.esshort | 138 | 189 | 22 | 11 | 9 | `consent.translation_missing` |
| p16 | flat | IND | small_molecule.adult.en | 142 | 192 | 21 | 9 | 7 | - |
| p17 | florence | IND | opioid.ped53.es | 146 | 193 | 25 | 12 | 8 | `dea.registration_inadequate`, `consent.parental_permission_incomplete`, `consent.translation_missing` |
| p18 | tmf | IND | benzodiazepine.adult.en | 146 | 173 | 12 | 4 | 3 | - |
| q01 | nih | IND | antibody.adult.es | 145 | 192 | 0 | 0 | 0 | - |
| q02 | flat | non-IND | small_molecule.ped52.en | 129 | 179 | 18 | 9 | 6 | `consent.assent_missing` |
| q03 | tmf | IND | opioid.adult.esshort | 141 | 207 | 27 | 14 | 9 | `dea.registration_inadequate`, `consent.translation_missing` |
| q04 | florence | IND | benzodiazepine.adult.en | 149 | 199 | 21 | 10 | 7 | `dea.registration_inadequate` |
| q05 | nih | IND | antibody.ped53.es | 144 | 189 | 22 | 11 | 8 | `consent.parental_permission_incomplete` |
| q06 | tmf | non-IND | small_molecule.adult.en | 131 | 178 | 18 | 9 | 7 | - |

## Spot checks

Dev only, binders p03 (antibody, adult, Spanish short form), p05 (oxycodone, children under 50.53, Spanish) and p14
(alprazolam combination, children under 50.52, English). No holdout was run. Sonnet 5.5 judge.

| Round | Dataset state | Arm | Score | Recall | Found | FP | $ auditor | Run |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | rules out of the plan; configurations with DEA, assent, translation | native Haiku | 0.594 | 0.652 | 43/66 | 20 | 1.52 | `runs/v4b-spot-haiku` |
| 1 | same | agent v4.2 | 0.596 | 0.561 | 37/66 | 6 | 0.63 | `runs/v4b-spot-agent` |
| 2 | + working-day window, occurrence/awareness trap, no range on the monitor report, permission and short-form types, one more missing certificate | native Haiku | **0.563** | 0.632 | 43/68 | 22 | 1.44 | `runs/v4b-spot-haiku-r2` |
| 2 | same (this frozen dataset) | agent v4.2 | **0.618** | 0.588 | 40/68 | 9 | 0.10 | `runs/v4b-spot-agent-r2` |

Agent dollars are paid session cost; round 2 read extraction from the round-1 cache (unchanged pages), so add about
$0.15 a binder for a cold extraction. Round 1 native Haiku's log shows a second, duplicated p03 session ($0.74 against
the $0.51 kept), so real round-1 spend may be about $0.5 higher than the summary. Total: about $4.2 auditor plus four
Sonnet judge passes (about $0.25 each), about $5.2 of the $6 cap; a third round would have passed it.

What the checks show (round 2):

- Native Haiku found 24/35 held-out and 19/33 shared findings. It still finds the log comparisons in the binders where
  it reads the logs (deviations 6/9, certificates 5/7, handling 4/5, excursions 2/2), but missed assent (0/1), the
  50.53 permission (0/1) and one DEA defect; it found both translation findings. p14 got a short session (15
  predictions, 8/21 found); p03 hit the 20-issue cap with 20/24 found and 5 FP.
- Agent v4.2 found every shared finding (33/33) and 7/35 held-out (matrix 4/4, accountability 2/2, one translation).
  It has no check for the other held-out types, so its recall is bounded by the held-out share (51%).
- Haiku's false positives rose from 20 to 22; the working-day and awareness traps did not produce the large FP jump
  hoped for.

## Next levers (not done)

- Haiku's score is held up by the log-comparison types (deviations alone are 51 dev findings). Lower their share or
  make their evidence need a third record (for example the deviation's awareness date only in the IRB report).
- More configuration findings per binder: today 0-3. Each is a requirement implied by the trial, which Haiku misses
  about half the time and the agent always misses.
- The 20-issue cap in the brief binds on every binder with more than 20 expected findings (p03, p05, p13-p17,
  q03-q05: 21-27).

## Freeze

`PYTHONPATH=src uv run python -m oracle.synth.freeze write data/v4 v4` wrote `data/v4/freeze.json` (887 files);
`... freeze check data/v4` verifies it after a fresh regeneration. Holdout baselines were not run.

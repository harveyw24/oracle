# Evaluation results

## V1 starting point

| Run | Cohort | Outcome |
|---|---|---|
| Deterministic regeneration | 12 v1 dev binders | 487 generated files, including truth JSON, matched the checked-in dev files byte for byte. |
| Deterministic truth replay | 12 v1 dev binders | 31 declared findings, zero missing or unexpected findings. Reproduce with `uv run oracle eval --system oracle --split dev`. |
| Binder audit, `ollama:qwen3.5:9b` | dev-04, 37 PDFs | Both labels found at the expected tier: unsigned Form 1572 and laboratory certificate lapsing before activation. Three extra signature findings on the protocol signature page and two CVs. [Local JSON](../../runs/prototype-dev-04.json) |
| Uninformed Haiku, Opus judge | dev-04 | Both labels matched. One was given the wrong severity. The judge labeled 14 predictions false positives. [Local summary](../../runs/calibration-pilot/summary.json) |

The initial model runs were single-binder pilots. Exact truth replay measures implementation agreement with labels. Review the case and sources to establish domain correctness.

## Full local calibration on v1 dev

Both Ollama auditors received the full PDF text, relative paths, and the two dates for each of the 12 v1 dev binders. The prompt supplied no check catalog or labels. The compact response schema capped reports at 16 findings with up to two document paths each. No hosted model calls were made. The 31 v1 labels include five hard blockers and eleven critical issues. The v1 case quality issues remain open.

| Auditor | Binders | Reviewed issue recall | Correct issue and severity | Hard blockers found | Hard blockers with correct severity | Audit time |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3.5 9B | 12/12 | 5/31 (16%) | 2/31 | 2/5 | 0/5 | 169 s |
| Qwen3 8B | 12/12 | 6/31 (19%) | 2/31 | 1/5 | 1/5 | 182 s |

Reviewed matches credit the same subject and defect in the actual auditor text. The Gemma 4 12B judge completed all 24 grades and credited 14 and 16 matches respectively. It invented a protocol approval mismatch in a Qwen3.5 prediction on dev-03 and assigned the CLIA finding to the unsigned Form 1572 label on dev-04. The aggregate recall figures above come from reviewing every expected label against both reports. On the saved Haiku pilot, Gemma matched the same two findings as Opus. Its final output format classified all 14 other predictions as valid unlabelled findings where Opus classified all 14 as false positives. Treat automated unmatched labels as provisional. [Raw judge scorecard](../../runs/calibration-v1-dev-local-compact/summary.json) · [Local judge cross-check](../../runs/calibration-v1-dev-local-compact/haiku-pilot-keyed-crosscheck.json)

Qwen3.5 used no blocker labels and repeated 69 descriptions verbatim within binders. Qwen3 made 74 blocker claims, of which one matched a labeled hard blocker. It repeatedly treated dates after activation as dates before it. Qwen3.5 reached the 16-finding cap on 10 binders, and Qwen3 reached it on all 12. These outcomes support keeping eligibility and date checks, severity, and ranking in code. The local run measures performance of the whole-binder text protocol, with obvious output saturation and reasoning errors. The scoped frontier calibration for dataset difficulty remains pending.

See the [input manifest](../../runs/calibration-v1-dev-local-compact/manifest.json), [Ollama model digests](../../runs/calibration-v1-dev-local-compact/models.json), [reviewed matches](../../runs/calibration-v1-dev-local-compact/reviewed-label-matches.json), and [reviewed breakdown](../../runs/calibration-v1-dev-local-compact/reviewed-summary.json).

## Contextual directory smoke

GPT-5.6 Terra started in a fresh read-only Codex session and used the provided PDF reader in the `dev-04` directory. It reported both labeled issues at the expected severity and in expected order, with the reference file for each. Two additional warnings concerned dates more than 90 days after activation. The originating assistant checked the matches against the actual auditor text and the scorer verified both quotes. The headless Codex account rejected GPT-6.2 Sol and GPT-6.1 Sol as outside the accessible catalog. [Ranked answer key](../../runs/calibration-directory-reviewed-smoke/answer-keys/dev-04.json) · [Reviewed scorecard](../../runs/calibration-directory-reviewed-smoke/summary.json)

## Contextual directory, Terra on five more dev binders

GPT-5.6 Terra audited dev-01, dev-05, dev-07, dev-10 and dev-12 in fresh read-only Codex sessions over PDF-only binder copies, under the same protocol as the dev-04 smoke. Claude Opus 5.5 graded against the ranked answer keys. GPT-6.2 Sol is not available to the local Codex account, and a grader from a different model family also avoids self-preference. The originating session checked every claimed match against the auditor text. All 16 matches name the same subject and defect.

| Binders | Issue recall | Severity agreement on matches | Class 1 found | Predictions judged false | False positives on clean dev-01 | Mean audit time |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 16/18 (89%) | 8/16 | 2/2 | 11 | 5 | 97 s |
| With dev-04 smoke | 18/20 (90%) | 10/18 | 3/3 | 13 | 5 | |

- **Misses.** Both misses are absent documents among many present ones: the PI's CV in dev-05 and the protocol signature page in dev-10.
- **Severity.** Terra placed 2 critical issues as blockers and 2 as important, and 1 important issue as a blocker. Our v1 tiers have known disagreements with the research. Treat these as a tier-policy question before counting them against the auditor.
- **False positives.** Most of the false positives are renewal reminders beyond the 90-day window and missing nurse or pharmacist licenses, which the binders never file. Sponsors often do expect those licenses, so this is a policy question for domain review rather than a clear auditor error. Dev-01's "no activation letter" blocker is a false positive, because the sponsor issues that letter after the audit.

**Decision.** At 90% recall from one frontier session per binder, the v1 dev cases are well above the 75% difficulty target. Make them harder before tuning the pipeline. Absent documents are the only class Terra missed. Sample size is small, at 20 labels with one run per binder.

[Answer keys](../../runs/calibration-terra-dev-batch2/answer-keys/) · [Scorecard](../../runs/calibration-terra-dev-batch2/summary.json) · [Manifest](../../runs/calibration-terra-dev-batch2/manifest.json)

## Haiku 4.5 on v1 and v2 dev

Terra may be out of credits, so Claude Haiku 4.5 audited both datasets in fresh read-only directory sessions. Claude Sonnet 5.5 graded the results. Counts below are issue recall after the originating session reviewed the matches. Sonnet credited the right number of issues per binder but swapped which prediction matched which label in four binders, so per-family and severity numbers from its scorecard are unreliable.

| Dataset | Binders | Issues found | Cost | Mean audit time |
|---|---:|---:|---:|---:|
| v1 dev-01, 03, 04, 05, 07, 10, 12 | 7 | 13/21 (62%) | $1.56 | |
| v2 dev-01, 03 to 10 | 9 | 17/29 (59%) | $2.55 | 90 s |

Haiku finds much less than Terra did on v1 (90%), so Haiku is a weak difficulty yardstick. On v2 it found every IRB version-chain issue (7/7) and the roots of both cascades. It missed every buried requirement (central lab absent from the 1572, scale with no calibration), the GCP certificate with no printed expiry, both late PI authorizations, a missing CV and normal ranges among 60 documents, and most warnings.

Haiku also caught a generator bug. In dev-03 the v2.0 consent carried an IRB approval stamp dated the day the amendment was only acknowledged. The timeline validator now rejects a consent stamp that matches no IRB approval of that version, and `irb_ack_only` and `drop_irb_approval` clear the stamps.

**Decision.** The IRB version-chain family is still easy, because the receipt says "This is not an approval" in bold. A frontier model is needed to decide whether v2 meets the 75% target overall.

Run directories: `runs/calibration-v1-haiku` (main worktree), `runs/calibration-v2-haiku` and `runs/calibration-v2-haiku-batch` (harder-binders worktree).

## Sonnet 5.5 on five v2 dev binders

Claude Sonnet 5.5 audited dev-03, dev-05, dev-06, dev-07 and dev-09 in fresh directory sessions. It cost $4.99, about $1 and 2 minutes per binder. The originating session reviewed every match against the auditor text. Sonnet found **18 of 18** labelled issues, including the buried central lab, the scale with no calibration, the GCP certificate with no printed expiry, both late PI authorizations and the unsigned 1572 next to its blank template. The Sonnet grader mis-assigned two of the matches (the late authorizations), but the issues are present inside other predictions.

v2 is therefore well above the 75% target for a frontier model. Detection is no longer the hard part. Sonnet returned 13 to 17 findings per binder. The grader marked 23 as false positives and 37 as valid but unlabelled. Many of the valid extras are realism artifacts in the generator:

- Corpus prose contradicts itself: 2:1 randomization in the synopsis but 1:1 in section 4, web versus voice response, endpoints that differ between sections.
- The summary of changes describes edits that do not appear in the amended text.
- ICF v2.0 is identical to v1.0 and omits randomization and placebo.
- IRB letters approve a recruitment flyer and screening script that are never filed.
- The SIV report's attendee list leaves out the last two staff members, who appear on the training log.
- The delegation task codes have no code for protocol procedures (ECG, weight, pregnancy test).
- CVs list roles from other professions, a contact email under another name, and site positions that predate the person's license.
- The 1572 prints form edition 11/26, which is later than its signature date.

**Decision.** Fix these artifacts before adding difficulty, because each one is a true finding that the labels do not include. Then make the hard signal live in priority and severity, not detection. Run budget caps before larger calibrations.

Run directory: `runs/calibration-v2-sonnet` (harder-binders worktree).

## Experiment record

For each experiment record the hypothesis, baseline and candidate run IDs, reproduction commands, dataset and binder IDs, model and scorer settings, outcome counts and denominators, any new blocker error, a brief evidence check, and the next decision. Follow the [runbook](eval-runbook.md) for the step-by-step loop.

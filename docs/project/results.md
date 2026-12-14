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

## Headline scoring smoke test (dataset v3 steps 1–4)

Date: 2026-12-12. Binders dev-05 (staff-turnover cascade) and dev-12 (consent, license state, training, 1572 IRB, authorization), regenerated after the artifact fixes. Auditors Codex `gpt-5.6-luna` and `gpt-5.6-terra`, judge Codex `gpt-5.6-sol`. Run dir `runs/calibration-v3-codex` (not committed). The `gpt-6.x` Codex slugs are not available on this account.

| Auditor | Weighted recall | Main-issue recall | Top-1 root | Precision | Recall | F1 | False positives |
|---|---|---|---|---|---|---|---|
| luna | 0.897 | 0.857 | 1/2 | 0.714 | 0.909 | 0.800 | 4 |
| terra | 0.821 | 0.857 | 1/2 | 0.636 | 0.727 | 0.678 | 4 |

Rescoring the earlier sessions under the same metrics: Sonnet 5.5 on five v2 binders scores 1.0 weighted recall and 5/5 top-1 root, precision 0.41 with 37 findings the judge called valid but unlabelled (mostly the artifacts since fixed). Haiku 4.5 on eight binders scores 0.687 weighted recall, 3/7 top-1 root, precision 0.52.

**What missed.** Terra missed the late PI authorization in both binders and the calibration warning in dev-05. Luna missed the late authorization in dev-05. Both models put "sponsor activation authorization not on file" first in dev-12 as a blocker. That is a false positive: the audit is before activation, so no activation notice exists yet. It cost both the top-1 root there. Luna also claimed the PI's license and GCP certificate were absent; both are filed.

**Dataset gaps.** One valid-unlabelled finding (Terra, dev-05: no license verification for non-physician clinical staff) versus 37 for Sonnet on pre-fix binders. The artifact fixes held.

**Decision.** Scoring works end to end. The Codex models do not saturate the headline: top-1 root is 1/2 and the late-authorization family is still missed. Sonnet 5.5 did saturate recall and top-1 on v2, so the next difficulty work should target the top-1 root (competing blockers with different lead times, pending items that look like blockers) rather than detection.

## Codex dev sweep, five-number scoring (2026-12-12)

Runs `runs/calibration-v3-dev-terra` and `runs/calibration-v3-dev-luna`, judge `codex:gpt-5.6-sol`. The Codex usage limit stopped both runs partway.

| Auditor | Binders graded | Score | Top blocker first | F1 | Found | False positives |
|---|---|---|---|---|---|---|
| terra | 12 | 0.748 | 4/11 | 0.602 | 26/39 | 19 |
| luna | 2 | 0.897 | 1/2 | 0.800 | 10/11 | 4 |

Terra dev-02 and dev-04 were rejected by the workspace guard. dev-02 ran `find ..`. dev-04 is a guard false positive on `sed 's/ /__SP__/g'`. Terra also has 12 findings the judge called valid but unlabelled, which need adjudication before its false-positive count is trusted.

## Haiku 5.5 dev sweep, Opus judge (2026-12-12)

Run `runs/calibration-v3-dev-haiku-opus`, auditor `claude:claude-haiku-5-5`, judge `claude:claude-opus-5-5`, all 15 dev binders. Auditor cost $4.10 ($0.22 to $0.31 a binder). Judge calls are not metered.

| Auditor | Binders | Score | Top blocker first | F1 | Found | False positives |
|---|---|---|---|---|---|---|
| haiku 5.5 | 15 | 0.995 | 10/13 | 0.298 | 46/47 | 206 |

Haiku returned 15 to 23 findings per binder. The only miss was one dev-11 issue. Top-1 misses were dev-07, dev-11 and dev-12. In dev-07 the first finding was a real generator artifact (a license issued before the MD). The judge labelled 32 unmatched findings valid but unlabelled: license before degree (10), enrollment change missing from the Summary of Changes (8), CV chronology, and consent route or risks against the protocol or IB. All 912 Haiku tool calls stayed inside the temporary binder copy, with no permission denials.

**Decision.** Recall alone no longer separates auditors. Fix the generator artifacts first, because they create unlabelled true findings and can take the first slot. Then build step 5 around top blocker first.

**Correction (2026-12-12).** The grader keyed its decisions by list position, but answer keys are stored in priority order with a separate `index`. Where the two orders differ, a match could be recorded against the wrong expected finding, which skews the score and top blocker first. Found count and false positives are unaffected. This applies to every run above, including both Codex sweeps and the Haiku sweep. Fixed in the grader prompt. Those binders have since been regenerated, so the old sessions are not regraded.

## Baseline eval v2 and the hard pair (2026-12-12)

The eval now uses a chat-style baseline prompt (`calibrate.TASK`): the coordinator's question, the two dates, at most 10 ranked issues, and no audit checklist. The grader only matches findings to the key. Unmatched findings count as false positives unless `--review-extras` is passed. The default judge is `claude:claude-sonnet-5-5`. Each summary reports auditor and grading cost and seconds per binder.

Smoke on dev-07 with Haiku 5.5: $0.20 auditor, $0.02 grading, 141 s. Before this change grading cost about ten times the auditor.

`hard-01` is a clean world (seed 301). `hard-02` is the same world with defects and benign traps. Haiku 5.5 trials on hard-02:

| Trial | Defects planted | Haiku found | Missed | First finding |
|---|---|---|---|---|
| r1 | late PI sign-off, lab not on 1572, calibration due soon, training after delegation, PI license expires on activation | 4/5 | calibration due soon | departed-pharmacist trap |
| r2 | calibration due soon, GCP expired (completion date only), IRB expiring, lab address mismatch, calibration for unknown asset, old protocol training | 4/6 | calibration due soon, GCP expired | departed-pharmacist trap |
| r3 | calibration due soon, GCP expired, stale CV, task outside role, license wrong state, unapproved consent amendment | 4/6 | calibration due soon, GCP expired | unapproved consent (correct) |
| final | calibration due soon, GCP expired | 1/2 | calibration due soon | departed-pharmacist trap |

Haiku never found the centrifuge calibration that lapses between activation and the next due date (4 of 4 trials). It missed the coordinator's GCP, which prints only a completion date, in 2 of 3 trials. It ranked the departed pharmacist's ended delegation first in 3 of 4 trials. That is a trap: the pharmacist left, and the binder keeps the record. Hard-01, the clean world, drew 10 false positives in r1, before the phone-number fix. The most common were consent text that omits protocol procedures, a short Investigator's Brochure, and typed signatures.

Spend for this section: about $1.40 in Haiku sessions and under $0.20 in grading.

## Ontology plugin smoke (2026-12-12)

Run `runs/plugin-smoke` in the subagent worktree. It used hard-02 as of `a0fecb5`, the five-defect r1 variant, with Haiku 5.5 and the same prompt in both conditions.

| Condition | Score | Top blocker first | F1 | Found | False positives | Auditor $ | Seconds |
|---|---|---|---|---|---|---|---|
| baseline | 0.917 | 1/1 | 0.436 | 4/5 | 7 | 0.21 | 147 |
| +oracle | 0.583 | 0/1 | 0.400 | 3/5 | 7 | 0.21 | 242 |

The plugin's `audit_binder` tool ran once. It extracts with local `qwen3.5:9b`, which takes about 2.5 minutes, then applies the graph verifier. It returned 2 of the 5 expected findings and some extraction noise. Haiku appeared to rely on the tool output and read less of the binder.

This was graded before the grader index fix, so the score and top blocker first may be wrong. Found and false positives are correct. One binder says nothing about the plugin's value. Total spend was $0.67 in auditor sessions and $0.06 in grading.

An earlier plugin run returned no tool findings. The extractor had put the study title into `protocol_number`, so profile selection reported several protocol numbers. `graph/profiles.py` now normalizes the protocol number.

## Plugin with same-model extraction and graph trace (2026-12-12)

Run `runs/graph-trace-smoke`: hard-02 in its final two-defect form, `claude:claude-haiku-5-5+oracle`, with the tool also extracting with Haiku. The score was 0.667, top blocker first 0/1, F1 0.20, found 1/2 and 7 false positives. The session cost $0.27, extraction $0.08 for 122 calls over 61 PDFs, and grading $0.02. It took 168 s.

The trace compares the extracted graph with the truth graph:

- 14 of 105 truth records were not reproduced. 3 were missing and 11 wrong. There were no extraction errors and every document type was right.
- `equipment.calibration_due_soon` (CFG-722) is an **extraction loss**. The rule fires on truth, but the protocol's required equipment came back as `[bp_monitor]`, so nothing fired. The same misread produced a spurious `equipment.calibration_missing` for a BP monitor.
- `training.gcp_expired` (Julie Hawkins) was found.
- Neither expected finding is a rule gap.
- Haiku's own reading added 7 false positives.

## Stage diagnosis on dev and hard (2026-12-12)

`uv run python -m oracle.diagnose` runs the graph verifier on the generator's truth documents with the binder's true profile. `--extract MODEL` also extracts each binder with that model and attributes every difference to ingestion. Results from `--extract` are cached in `.cache/extract`.

**Verification, given correct documents.** At first the rules found 54 of the 66 expected findings in dev and hard-01 to hard-05. They now find 66 of 66 with no extras:

- Three checks had no graph rule: `delegation.authorized_after_start`, `delegation.task_outside_role` and `form1572.lab_not_listed`.
- The IRB approval period came from the latest letter, usually an amendment, which has no expiry. It now comes from initial and continuing reviews.
- A study without an IND had no labs, because labs came only from the 1572. Labs now come from the protocol's central lab and the filed certificates.
- The catalog expected a lab address mismatch that no document of a non-IND binder could show.

Auto profile selection still returns nothing for both non-IND binders (dev-11, hard-04). No IND number is not taken as proof of a non-IND study.

**Ingestion, Terra medium (`codex:gpt-5.6-terra@medium`), hard-02 to hard-05.** About 470 Codex calls ran, two per document, plus a first hard-02 pass. Both fixes below had to land first:

- The 12,000-character cap cut off the protocol's equipment and lab section.
- Delegation tasks came back as legend text instead of codes.

After both fixes, every expected finding was found: 19 of 19. Two false findings remain, both `equipment.calibration_missing` for a BP monitor, on hard-02 and hard-04. The protocol measures blood pressure at every visit, but the generated world does not list a BP monitor as required equipment. This is a realism gap between the generator's protocol text and its world, and it is still open.

The other differences do not change any finding. Terra wrote training versions as "v2.0" and added the site name to job titles.

## Missing rules and hard-06, hard-07 (2026-12-12)

Seven checks close the partial and missing failure modes. Each has a graph rule, a legacy check, a manifest derivation, a generator defect and a catalog entry with its source keys. No LLM or eval ran.

| Check | Tier | FM | Source |
|---|---|---|---|
| `irb.site_mismatch` | P0 | 1 | R20, R21, R13 |
| `form1572.signer_mismatch` | P0 | 6 | R17, R15 |
| `form1572.protocol_mismatch` | P0 | 5, 7 | R17, R19 |
| `training.before_irb_approval` | P2 | 2, 19 | R1, R13, R16 |
| `identity.staff_name_mismatch` | P2 | 21 | R15, R17 |
| `lab.normal_ranges_wrong_lab` | P2 | 17 | R16, R21 |
| `document.version_missing` | P3 | 23 | R10, R12 |

Findings:

- FM 4 needed no check. A letter's expiry is the continuing-review due date, so `irb.approval_expiring_soon` is already the `monitor` item.
- FM 10 stays planned. Every non-investigator with task D or E already fails `task_outside_role`, and sub-investigators fail `subinvestigator_not_listed`. hold-05 expects exactly one finding for its nurse.
- FM 17 superseded ranges stays planned. No verified source says how to tell that a newer sheet exists but is not filed.
- Conditional approval is a determination that never counts as an approval, so no new check was needed. It now renders as its own letter.
- A 1572 for another protocol made profile selection report two studies and run no rules. Selection now ignores the 1572's protocol number.
- Training before approval applies only to versions first approved by an amendment letter. Applied to initial approvals it fired on `training_old_version` in dev-08.

hard-06 (IND, flat): 1572 for another protocol and signed by the coordinator, a nurse trained on the amendment six days before its approval, a pharmacist misspelled on the training log. Traps: PI and coordinator name variants, a conditional letter before the final one, an affiliate site's approval letter, training on the approval day, a superseded ranges sheet.

hard-07 (non-IND, nih): approval for another site, amendment conditionally approved, central lab ranges filed under another lab, consent without a version date. Traps: sub-investigator and nurse name variants, a departed pharmacist, GCP without an expiry, a superseded ranges sheet.

`uv run python -m oracle.diagnose` finds 77 of 77 on dev and hard with no extras (66 before). Regenerating dev, holdout and hard-01 to hard-05 leaves `git status` clean.

## Our agent against native Haiku (2026-12-12)

Run `runs/agent-v1-haiku`: hard-03 and hard-05, one trial each, graded by Sonnet 5.5. Both arms got the same chat prompt.

- **Baseline (`claude:claude-haiku-5-5`):** native `claude -p` with Read, Glob and Grep on the binder folder.
- **Agent (`agent:claude:claude-haiku-5-5`):** `oracle.harness` with our instructions and tools (run_checks, get_facts, inspect_entity, get_requirements, search_documents, list_documents, read_document). The tools are served over MCP to a Claude CLI session that has no built-in tools. Extraction also uses Haiku.

| Arm | Score | Top blocker first | F1 | Found | False positives | $ per binder | Seconds |
|---|---|---|---|---|---|---|---|
| baseline | 0.968 | 1/2 | 0.60 | 10/11 | 11 | 0.22 | 110 |
| agent | 1.000 | 2/2 | 0.88 | 11/11 | 3 | 0.09 | 77 |

The agent's $0.09 is $0.08 of Haiku extraction for about 120 calls, plus a $0.01 session. Extraction is cached, so a repeat run on the same binder costs about $0.01.

The agent's three false positives:

- Justin Harding, the unlisted-staff trap.
- A BP monitor with no calibration. This is the generator gap where the protocol measures blood pressure but the world requires no monitor. The agent did not drop it, although its instructions say to verify.
- A model-only "continuing review due" item that repeats `irb.approval_expiring_soon`.

The baseline missed the late PI authorization on hard-03 and buried it at rank 6. Its false positives were mostly decoys and conventions, for example the 1572 file name containing "DRAFT", typed signatures and missing staff licenses.

Two binders and one trial each is a signal, not a result. The next round adds hard-02, hard-04, hard-06 and hard-07.

## LinkML ontology as one source, and in-prompt world model (2026-12-12)

Branch `linkml-ontology`. `ontology/oracle.yaml` (LinkML 1.12.1, dev dependency) models people, role slots, delegation and training: Person, RoleSlot, Study, ProtocolVersion, Task, DelegationEntry, TrainingRecord, the dated events (DelegationAuthorized, DutiesStarted, DutiesEnded, TrainingCompleted, GcpCompleted, IrbApprovedVersion), eight relations with domain and range, and ten requirements with windows and conditions. Tiers stay in `CHECKS`.

- **Extraction models.** `gen-pydantic` output (`src/oracle/ontology/models.py`, committed, checked current by a test) matches `documents.py` field for field for Address, NamedSite, DelegationEntry, DelegationLog, TrainingEntry and TrainingLog: names, order, types, enum values, descriptions and required-ness. Every delegation and training log in dev and hard validates to the same dump through both. The generated models do not replace `documents.py`. LinkML emits optional lists as `Optional[list]` defaulting to `None`, where documents use `default_factory=list`, so a swap would change behaviour for absent lists. `uv run python -m oracle.diagnose --split dev+hard` still finds 77/77 with no extras.
- **Rule terms.** Tests tie the ontology to the code: role slots equal `SLOTS`, task codes equal `TASKS`, every slice requirement names real checks and agrees with the catalog entry.
- **World model text.** `oracle.ontology.render` renders entities, relations, 8 role slots, 15 tasks, events with windows, and all 49 catalog entries (slice entries from the ontology, the rest from `catalog_requirements.py`) as plain text: 9.6k characters, about 2.4k tokens.
- **Eval arm.** Model prefix `agent+onto:` adds the text to `INSTRUCTIONS` as the Claude CLI system prompt. `agent:` is unchanged.

Run `runs/agent-v2-onto`: hard-03 and hard-05, one trial, Haiku auditor and extractor (extractions from the v1 cache, zero extraction calls), Sonnet grader.

| Arm | Score | Top blocker first | F1 | Found | False positives | Auditor $ per binder | Turns (total) | Seconds |
|---|---|---|---|---|---|---|---|---|
| agent (v1) | 1.000 | 2/2 | 0.88 | 11/11 | 3 | 0.009 plus 0.08 extraction | 58 | 77 |
| agent+onto (v2) | 1.000 | 2/2 | 0.92 | 11/11 | 2 | 0.009 | 35 | 30 |

- **False positives.** The Justin Harding decoy and the duplicate continuing-review item are gone. The BP-monitor calibration stays. A new one appears: hard-03's draft Form 1572 reported as the only 1572 on file.
- **Tool calls (v1 to v2, both binders).** read_document 38 to 21, search_documents 7 to 4, inspect_entity 5 to 2, run_checks 2 to 2, list_documents 2 to 2. Fewer turns and less document reading, same findings.
- The v2 seconds exclude extraction, which v1 paid for. Compare turns and reads, not seconds. With n=2 and one trial this is a direction, not a result.

## Agent v3: persona prompt, correct_fact, in-loop review, cited evidence (2026-12-12)

Branch `agent-v3`. Runs `runs/agent-v3-haiku` (hard-02 to hard-07) and `runs/agent-v3-haiku-dev` (dev-02, dev-09, dev-11, dev-12) in oracle-harder, plus `agent-v3.1-haiku` and `agent-v3.1-haiku-dev`. Haiku 5.5 extracts and audits, Sonnet 5.5 grades, one trial per arm. Extractions came from the shared cache. The eight binders without cached Haiku extractions were extracted once beforehand for $0.60. No holdout was read.

**Hypotheses, bundled in one version (v3):**

1. A situation, role, principles and skills prompt (`prompts/auditor-v3.md`) removes model-only false positives in the conditional-requirement, content-over-labels, convention and restatement families.
2. `correct_fact` lets the agent fix a misread fact behind a false check finding, removing that finding without touching the rules.
3. `review_issues` (in-loop) and the code-side quote check drop unsupported model-only issues before they reach the answer.

The separate-context verifier (`v3-pass`, `prompts/verifier-v1.md`) was tested both as an arm and offline on v2's saved findings.

| Cohort | Arm | F1 | Found | False positives | Top blocker first | $ per binder | Turns (total) |
|---|---|---|---|---|---|---|---|
| hard-02 to hard-07 | v2 (`agent+onto:`) | 0.866 | 29/30 | 8 | 6/6 | 0.007 | 113 |
| | **v3** | **0.936** | 29/30 | **3** | 6/6 | 0.007 | 98 |
| | v3-pass | 0.950 | 29/30 | 2 | 6/6 | 0.010 | 128 |
| | v3.1 | 0.921 | 29/30 | 4 | 6/6 | 0.007 | 110 |
| dev-02, 09, 11, 12 | v2 | 0.645 | 10/10 | 11 | 2/3 | 0.010 | 113 |
| | **v3** | **0.869** | 10/10 | **3** | 3/3 | 0.008 | 68 |
| | v3-pass | 0.769 | 10/10 | 6 | 3/3 | 0.008 | 62 |
| | v3.1 | 0.769 | 10/10 | 6 | 3/3 | 0.008 | 70 |

Per binder, as found/expected and false positives, v2 then v3: hard-02 2/2 fp2 then 2/2 fp1; hard-03 4/4 fp0 then fp0; hard-04 6/6 fp1 then fp0; hard-05 7/7 fp1 then fp0; hard-06 4/5 fp1 then 4/5 fp0; hard-07 6/6 fp3 then fp2; dev-02 (clean) fp4 then fp1; dev-09 3/3 fp3 then fp1; dev-11 2/2 fp3 then fp0; dev-12 5/5 fp1 then fp1. Every arm misses the same expected finding on hard-06: `training.protocol_missing` for John Vargas, whose training row is misspelled "Vargae". Extraction joins the misspelled row to him, so `identity.staff_name_mismatch` fires but the missing-training check does not.

**Which false positives each change removed:**

- **Prompt principles (v2 to v3):** model-only false positives went from 10 to 0, and stayed at 0 in all 30 v3-family sessions (v3, v3-pass, v3.1). The families removed were: GCP or tasks for departed staff (hard-02, dev-02 twice, dev-11; *requirements are conditional*), a 1572 demanded in a non-IND study (hard-04; *conditional*), an affiliate site's IRB letter (hard-06), training dated before a conditional approval (hard-07), the "DRAFT" 1572 (dev-02; *content outranks labels*), and a restated IRB determination (dev-11; *one problem, one issue*).
- **`correct_fact`:** 8 corrections in 5 of 30 sessions, each with a verified quote. On dev-09, v3 changed an amendment letter's extracted determination from `modifications_required` to `approved`, which removed two false P0 findings (`irb.protocol_version_not_approved`, `irb.consent_version_not_approved`). On dev-02, it corrected a CV signature misread as unsigned (`cv.unsigned`). On hard-05, v3-pass removed the inferred `bp_monitor` from the protocol's required equipment, quoting the equipment paragraph. Only one of the three dev-09 sessions made the IRB correction, so whether it happens varies a lot from session to session.
- **Quote check and `review_issues`:** the code dropped no issue for a missing quote. The agent called `review_issues` in 20 of 30 sessions. The step adds a turn, and its effect cannot be separated from the prompt's in this bundle.
- **Separate verifier.** In the v3-pass arm it had nothing to judge, because v3 proposed no model-only issues. Offline on v2's saved findings, a Haiku verifier dropped 6 of 10 model-only false positives and no true issue, for $0.011 across both cohorts. A Sonnet verifier gave the same verdicts on hard for $0.067 (`v2-plus-verifier*.json` in each run). Both kept the departed-staff items. **In-loop wins:** the v3 prompt plus review removed 10 of 10, at no extra cost. The separate verifier stays available as `v3-pass`, to be retested once auditors propose more model-only issues, for example on Sonnet.

**Remaining false positives** are all check-backed:

- The BP-monitor calibration item (6 of 10 binders, every arm). This is the generator gap where the protocol's schedule lists vital signs but the world requires no monitor.
- hard-07 `training.gcp_missing` for a departed pharmacist. Extraction lost his end date, which the PDF prints split as "2026-11 -09".
- hard-07 equipment kind "other" (v3 only).

**v3.1 (rejected).** `review_issues` showed the page row behind each check-backed issue. F1 fell on both cohorts (hard 0.921, dev 0.769). The row never appeared for the target false positive, because `gcp_missing` is an absence finding with no evidence document. The dev difference is the dev-09 correction not recurring, so most of the change is session variance. The next hypothesis for this failure class: for an absence finding about a person, show that person's delegation row.

**Evidence for presentation.** Every v3 issue carries page-level evidence. A check-backed issue gets the page and a 25-word quote, located in the PDF text by subject names, identifiers and dates, plus the requirement statement and its source (`requirement_for`). A model-only issue must carry its own citation, and code verifies it on the page. This needed no extraction change, and the cache stays valid. Adding page and quote fields to the extraction schema instead would change every fact schema, and so every cache key: about $0.075 × 22 binders ≈ $1.65 to refresh dev and hard with Haiku.

**Spend:** $1.60 in total. That is $0.60 of extraction, $0.32 of agent sessions, $0.60 of Sonnet grading, $0.08 for the offline verifier tests and a smoke run.

**Decision:** keep v3 as the dev baseline. Do not promote v3-pass or v3.1. The promotion gate (`hillclimb-runbook.md`) runs on the rebuilt holdout.

## Holdout baselines on dataset v1, and an Opus check of the Sonnet grader (2026-12-13)

Runs `runs/baseline-holdout-v1` (native) and `runs/oracle-holdout-v1` (Oracle agent versions), all 6 holdout binders, 39 expected issues, Sonnet 5.5 judge. Haiku 5.5 runs at medium effort (its default; the agent arms pass `--effort medium`). Oracle cost per binder excludes extraction, which v1 paid first (about $0.065 a binder) and later arms read from the cache.

| Arm | Score | Found | False positives | F1 | Top blocker first | $/binder | s/binder |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Haiku, `claude -p` | 0.868* | 33/39 | 30 | 0.63 | 4/5 | 0.33 | 163 |
| Terra 6.1 @medium, Codex | 0.765* | 28/39* | 13* | 0.69* | 2/5 | plan credits | 52 |
| Oracle v1 | 0.971 | 38/39 | 9 | 0.88 | 5/5 | 0.072 | 72 |
| Oracle v2 | 0.993 | 38/39 | 6 | 0.91 | 4/5 | 0.008 | 32 |
| Oracle v3 (production) | 0.956 | 37/39 | 6 | 0.90 | 4/5 | 0.007 | 24 |
| Oracle v3.1 | 0.949 | 36/39 | 5 | 0.90 | 5/5 | 0.008 | 28 |
| Oracle v3.2 | 0.956 | 37/39 | 6 | 0.90 | 5/5 | 0.008 | 29 |

\* Opus-corrected; see below. Sonnet gave Haiku 0.882 and Terra 0.735, 26/39, 14 false positives.

**Grader check.** Opus 5.5 regraded every saved session (`runs/baseline-holdout-v1-opus-judge`, `runs/oracle-holdout-v1-opus-judge`, $2.38). On the 195 Oracle decisions the judges agreed on all of them. On the 78 native decisions they disagreed on 8, and on reading each against the auditor text Opus was right every time: Sonnet shifted all six decisions on Haiku h02 one slot (each expected finding got its neighbour's match, so the found count stayed 6 by coincidence), wrote "No prediction about GCP... wait" and recorded a miss for Terra's explicit GCP finding on h02, and refused Terra's "ranges labelled Atlas rather than Covalent" as Covalent's missing ranges on h06. Twelve sampled agreements were all correct, and every Oracle miss is absent from the predictions. Sonnet stays the judge for agent arms; the match step now makes each decision copy its expected finding's title, so a slot shift fails validation and retries.

Oracle v2 to v3.2 are within one finding of each other on holdout; the binders are close to saturated for the agent, so hill climbing should use dev and harder cases.

## Agent v4 hill-climb (2026-12-13)

Runs `runs/hc-v4-dev` (18 dev binders, 83 expected) and `runs/hc-v4-holdout` (6 binders, 39 expected), Haiku 5.5 @medium for extraction and auditor, Sonnet 5.5 judge, score is the F2 headline. v3 and v4 ran together in each directory on the current data (after 84f6b99). v4 = extraction variant v2 + reinstate-or-justify + 20-issue cap + prompt without the older-CV sentence.

| Split | Arm | Score | Weighted recall | Found | False positives | F1 | Top blocker first | Auditor $/binder | s/binder |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dev | v3 | 0.959 | 0.967 | 80/83 | 5 | 0.952 | 18/18 | 0.009 | 28 |
| dev | v4 | 0.985 | 0.993 | 82/83 | 4 | 0.970 | 18/18 | 0.073 | 75 |
| holdout | v3 | 0.983 | 0.985 | 38/39 | 1 | 0.974 | 0.8 | 0.017 | 35 |
| holdout | v4 | 0.988 | 0.985 | 38/39 | 0 | 0.987 | 1.0 | 0.088 | 75 |

Cost and seconds are not comparable: the v3 arm read extractions cached from earlier runs, while v4 changed the extraction prompts and extracted live (about $0.065 and 45 s per binder). Session-only cost was equal within noise.

**Extraction before and after** (diagnose against truth.json, dev, Haiku): the CTA "not executed" false finding went from 8 of 18 binders to 0 in d03, d06, d10, d14. The unblinding procedure filed as IP handling (d06, d10) was fixed; d18's deviation log read as a delegation log (missed `delegation.log_missing`) was fixed. Residual: a temperature log still reads as calibration in d06 and d14, and one calibration certificate was read as a lab certificate in one pass.

**What moved the score.** v4 recovered `cv.stale` (d03) and `delegation.log_missing` (d18) and removed the CTA and unblinding false positives. One reinstatement happened (d03, a check finding the model had dropped). Two rejections were accepted in the dev run. One was wrong: in d08 the agent rejected `blinding.emergency_procedure_missing` with a quote that is on the page but only shows the protocol mentions unblinding, so d08 still misses it. The quote gate checks that the text exists, not that it supports the rejection.

**Spend:** about $5.3 in total: $1.0 extraction diagnosis, $1.5 dev sessions and extraction, $0.6 dev judge, $0.7 holdout, $0.24 holdout judge and overhead estimate.

**Decision:** PRODUCTION is v4. Revert by setting `PRODUCTION = "v3"` in `agents.py`.

## Dataset v2 spot checks (2026-12-13)

These runs measure how hard dataset v2 (`data/v2`, [benchmark-v2.md](benchmark-v2.md)) is. The score is F2 of precision and tier-weighted recall with severity credit. Recall is weighted recall (the old score). FP counts false positives. The judge is Sonnet 5.5 throughout, and every auditor ran at @medium.

| Round | Arm | Binders | Score | Recall | Found | FP | Auditor $ | Data state |
|---|---|---|---:|---:|---:|---:|---:|---|
| v2-spot-1 | native Haiku | e03, e09, e14 | 0.513 | 0.678 | 18/30 | 12 | 1.16 | before scans |
| v2-spot-2 | native Haiku | e05, e16 | 0.752 | 0.839 | 17/23 | 6 | 0.68 | before scans |
| v2-spot-2 | agent v3 | e05, e16 | 0.950 | 0.946 | 20/23 | 0 | 0.27 | before scans |
| v2-spot-terra | Terra 6.1 | e03, e05 | 0.699 | 0.771 | 14/22 | 5 | unmetered | before scans |
| v2-spot-4 | agent v4 | e09, e14 | 0.914 | 1.000 | 19/19 | 9 | 0.26 | with scans, before the prose fix |

- **Unjudged runs.** `v2-spot-3` (native Haiku and agent v3 on e09 and e14) hit its run cap after the auditor sessions, and the merge of agent v4 then changed the configuration, so it was never judged.
- **Holdout baselines, paused on the owner's request.** `v2-holdout-haiku` audited g01 to g05 ($2.46; $0.40 to $0.67 per binder), then stopped at its run cap before g06 and was not judged. `v2-holdout-agents` was stopped after agent v4 had audited g01 to g03 ($0.46), with no agent v3 sessions and no judging.
- **Agent v4's false positives.** All nine on e09 and e14 come from scanned records: "file has no extractable text, so no GCP certificate (or calibration, or disclosure) is recorded." Its recall is perfect, because every expected finding is rule-detectable once a record is read.
- **Generator flaws.** Native Haiku and Terra false positives exposed five generator flaws, all fixed before the freeze:
  - an older CV that told a different career;
  - archive files filed inside another person's folder;
  - protocol section 17 contradicting the unblinding procedure;
  - a coin-flip simile against 2:1 randomization;
  - contradictory injury-payment text.
- **Remaining native false positives.** These are judgment calls: a site activation notice not filed, temperature-log weekend gaps, participant materials not relisted on later IRB letters, and a GCP certificate without a printed expiry.
- **Cost per binder on v2.**
  - Native Haiku: $0.30 to $0.67, plus about $0.04 for the judge.
  - Agent v4: $0.12 to $0.17 all in. Extraction alone is $0.10 to $0.14 (`.cache/extract-cost`), inside the $0.25 target.

## Agent v4.1 hill-climb on dataset v2 (2026-12-13)

Runs `runs/hc-v41-dev` (6 of the 18 v2 dev binders: e01, e04, e07, e10, e13, e16, every third id so the mix is not hand-picked; 46 expected) and `runs/hc-v41-holdout` (g01-g06, 53 expected). Haiku 5.5 @medium for extraction and auditor, Sonnet 5.5 judge. v4 and v4.1 ran together in the dev run dir, each extracting live with its own cache.

| Split | Arm | Score | Weighted recall | Found | False positives | Top blocker first | Auditor $/binder | s/binder |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dev (6) | v4 | 0.890 | 0.974 | 45/46 | 23 | 0.8 | 0.142 | 133 |
| dev (6) | v4.1 | 0.996 | 1.000 | 46/46 | 1 | 1.0 | 0.137 | 141 |
| holdout (6) | v4.1 | 1.000 | 1.000 | 53/53 | 0 | 1.0 | 0.125 | 114 |

v4.1 changes: extraction variant v3 puts a hidden OCR text layer (rapidocr-onnxruntime, 330 dpi, cached by page image hash) under every image-only PDF before any reader sees it, so extraction, `read_document`, `search_documents` and quote verification all read the same text; a rejection in reinstate-or-justify counts only if its quote is on the cited page, names the finding's subject (or topic for a study-level finding) and shows a date when the finding is dated (`review.refutes`); temperature and usage logs are described as other, not calibration. v4 keeps its behaviour (the strict rule is a version flag, the v2 extraction cache is untouched).

**OCR quality** (all 90 dev scans against the text they were rasterized from, `oracle.synth.dataset.make` as reference, the auditor never sees it): 87.8% of reference words reproduced exactly, 97.5% when spaces are ignored (rapidocr drops spaces between words in small print: "signedbyLauraFrancis"), 97.3% of numeric tokens (dates, IDs). The worst pages are signature pages and disclosures (56-60%) where a small-print paragraph is missed; the signer name, signature and date were read on the page checked by eye. About 1 s per page.

**Where the v4 false positives came from:** nearly all of the 23 were scans the text extractor read as empty (a GCP, calibration, CLIA or CAP certificate looking missing). With OCR one remained. The tightened rejection was exercised once in v4.1 (rejected, not accepted) and zero times in v4; it is covered by a unit test only, not shown to matter here.

**Spend:** about $2.9: dev $1.67 sessions plus $0.33 judge, holdout $0.75 plus $0.16. The calibrate budget reserves `--session-usd` per concurrent worker, so 4 workers at $0.75 hit a $3 cap after $1.2 of real spend; resumed with $0.4 per session.

## Dataset v3 spot checks (2026-12-13)

These runs measure how much headroom dataset v3 (`data/v3`, [benchmark-v3.md](benchmark-v3.md)) gives agent v4. v3 adds three held-out issue types that no auditor check defines. Same protocol as the v2 spot checks: F2 score, Sonnet 5.5 judge, no `--review-extras` (unmatched findings count as false positives), auditors at @medium. No holdout run.

| Round | Arm | Binders | Score | Weighted recall | Found | Held-out found | FP | Auditor $ | Judge $ |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| v3-spot | agent v4 (Haiku 5.5) | k09, k14 | 0.777 | 0.806 | 19/23 | 0/4 | 9 | 0.07 + 0.05 extraction | 0.09 |
| v3-spot | native Haiku 5.5 | k09, k14 | 0.586 | 0.778 | 17/23 | 4/4 | 23 | 0.84 | 0.10 |
| v3-spot-2 | agent v4 (Haiku 5.5) | k03 | 0.654 | 0.641 | 10/14 | 0/3 | 4 | 0.16 | 0.05 |
| v3-spot-2 | native Haiku 5.5 | k03 | 0.652 | 0.846 | 12/14 | 2/3 | 8 | 0.38 | 0.06 |

Runs: `runs/v3-spot-agent`, `runs/v3-spot-haiku`, `runs/v3-spot-2-agent`, `runs/v3-spot-2-haiku`. Spend about $1.85 of the $3 cap.

- **Agent v4 found every shared finding but one and no held-out finding.** On k09 and k14 its 19 hits are exactly the 19 shared findings; on k03 it missed one shared finding (`form1572.subinvestigator_not_listed`) and all three held-out ones. Its false positives are again the scanned records ("no readable text").
- **Native Haiku found 6 of 7 held-out findings.** It quoted the sponsor task matrix against the delegation log ("Jody C. Cox, CCRC is delegated Task B (determine eligibility), which the sponsor matrix limits to investigators") and did the DARF arithmetic ("the balance still reads 24 (should be 23)"; "shipment SHP-246854 received 24 kits, but the DARF records 12 received"). The held-out types are resolvable from the pages; v4 misses them because it trusts its rule engine.
- **Generator flaw found and fixed after the first round.** The DARF's second removal said kits were retained as reserve samples "per pharmacy manual", which the manual does not say; Haiku reported it on k14. It is now a second damaged-kit return. Hazmat certificate filenames were also changed to each layout's style after round 2. Both changes came before the freeze; k09 and k14 were judged on the pre-fix files.
- **Remaining native false positives** include v2-era judgment calls (lab kits in the supply room against the welcome letter's quarantine sentence, sub-investigators without a protocol agreement page, temperature-log weekend gaps) and misreads of scanned GCP certificates.

## Dataset v3 holdout baselines (2026-12-13)

Run `runs/v3-holdout-baselines`, judge Sonnet, 6 holdout binders (m01-m06), 64 expected findings (11 of held-out types).

| Arm | Score (F2) | Weighted recall | Precision | False positives | Severity accuracy | Cost / binder | Latency / binder |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Oracle v4.1 on Haiku 5.5 | 0.88 | 0.85 | 1.00 | 0 | 1.00 | n/a | 45s (cache partly warm) |
| Native Claude, Haiku 5.5 | 0.652 | 0.92 | 0.47 | 60 | 0.53 | $0.48 | 216s |
| Native Codex, Terra 6.1 (rerun with page images) | 0.648 | | | 16 | | | |

Terra finished 4 of 6 binders. On m01 and m03 it ran the repo Python to rasterize scans and the isolation guard
stopped the session; a resume hit the same guard. Native Haiku finds more of the key than v4.1 but reports ten false
positives a binder, which F2 still punishes. v4.1 misses mostly the held-out types (sponsor task matrix, hazmat
training). v4.1's extraction cost is not priced: its cache entries predate per-entry pricing.

Terra was rerun on all six binders (`runs/v3-holdout-terra`) after the Codex harness began rendering image-only pages
for it: 51/64 found, 16 false positives, score 0.648. The first run (4 of 6 binders, 0.57) is superseded.

**Grader check.** Opus 5.5 regraded both native arms from the same sessions (`runs/v3-holdout-natives-opus-judge`).
The totals match Sonnet exactly: Haiku 57/64 found with 60 false positives, Terra 51/64 with 16. Sonnet grading is
kept.

**Cold extraction prices** (`calibrate price`, empty cache, Haiku 5.5):

| Variant | m01 | m02 | m03 | m04 | m05 | m06 | Mean $ | Mean s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v3 (agent v4.1) | 0.101 | 0.089 | 0.096 | 0.092 | 0.101 | 0.075 | 0.092 | 64 |
| v4 (agent v4.2) | 0.162 | 0.141 | 0.154 | 0.153 | 0.159 | 0.106 | 0.146 | 70 |

## Agent v4.2 on dataset v3 (2026-12-13)

v4.2 (parent v4.1) reads two kinds of binder record that v4.1 typed as other: a sponsor delegation task matrix and an
IP accountability ledger. Code checks the delegation log against whatever matrix the sponsor filed, and checks the
ledger's arithmetic and its agreement with the IP shipment receipts. Extraction v4 also rejoins dates whose year
wraps onto the next line, which had left every delegation start date null. The prompt asks the agent to read
sponsor-written and other-typed documents as requirements. Motivating dev failures and sources are in
`decisions.tsv`. Haiku 5.5 @medium, Sonnet 5.5 judge, F2 score, no `--review-extras`.

| Set | Arm | Score | Weighted recall | Found | FP | Paid $/binder | Full $/binder | s/binder |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A: k02 k05 k08 k11 k14 k17 | v4.1 | 0.891 | 0.883 | 61/69 | 4 | 0.012 (cached) | ~0.16 | 44 (cached) |
| A | v4.2 | **0.991** | **1.000** | **69/69** | 3 | 0.021 | ~0.17 | 52 |
| B: k03 k06 k09 k12 k15 k18 | v4.1 | 0.878 | 0.865 | 58/68 | 4 | 0.147 | 0.147 | 139 (uncached) |
| B | v4.2 | **0.982** | **0.992** | **67/68** | 4 | 0.020 | ~0.16 | 55 |
| Holdout m01-m06 | v4.1 (runs/v3-holdout-baselines) | 0.88 | 0.85 | | 0 | | | 45 |
| Holdout m01-m06 | v4.2 | **0.97** | **0.971** | **61/64** | 2 | 0.025 | ~0.16 | 64 |

Runs: `runs/hc-v42-v3-dev-a`, `runs/hc-v42-v3-dev-b`, `runs/hc-v42-holdout`. Full $/binder adds the uncached
extraction: v3 extraction costs about $0.14 a binder and v4 adds about $0.012 (the second classification question
and the re-extracted delegation logs). Set A's v4.1 rerun scored 0.891 against 0.873 in the run behind the failure
report, which is run-to-run variance. Set B was not used to build v4.2. Holdout failures were not read.

- **Recall closes on both dev sets.** Set A finds all 10 findings v4.1 missed there; set B, untouched while building,
  goes from 58 to 67 of 68. False positives stay level (3 and 4 against 4 and 4).
- **Holdout follows dev**: 0.97 against v4.1's 0.88, with 2 false positives against 0.
- Extraction v4 keeps every v3 classification (two-step question), so v4.1 runs reproduce from cache.

## Dashboard API performance (2026-12-13)

Compared dashboard branch base `14537bc8` with request-scoped reuse in Evaluations and Ontology. The synthetic fixture used 18 runs of 18 dev binders with 324 sessions of approximately 32 KB each and 324 judgments. Both sides used the same files and local FastAPI test client. Nine alternating warm measurements per side followed an excluded warm-up pair. Every benchmark and Ontology report matched the baseline JSON. The lighter dataset picker response retained all version names and the selected version.

| API path | Before median and range | After median and range |
| --- | --- | --- |
| Evaluations Dev benchmark plus dataset picker | 264 ms (255–300) | 84 ms (80–110) |
| Ontology | 139 ms (110–200) | 105 ms (75–138) |

Baseline profiling found 342 truth loads for 18 binders in Evaluations and 36 projections for 18 binders across the two Ontology profiles. The new code shares each truth load and each projection within the request. Dev loads the dataset picker without historical holdout summaries. The timing includes the API, response serialization, and test-client JSON parsing. It excludes browser rendering and model response time. Ontology ranges overlapped on the final run. The local scripts, profiles, and synthetic inputs are under `.cache/dashboard-perf` in the dashboard worktree.
## Agent v5 and v5.1 against v4.2 on dataset v4 dev, set A (2026-12-13)

v5 rewrites the prompt (workflows, tiers P0-P3, ripple principle), returns a tiered answer with `total_found` and
`truncated`, and uses toolset 2 (real PDF pages, paginated search). v5.1 adds the check catalog to the world model.
Haiku 5.5 @medium, Sonnet 5.5 judge, F2 score, issue cap 40. Extraction was warm, so paid cost is agent only.

| Arm | Score | Precision | Recall | Weighted recall | Found | FP | Top blocker first | Paid $/binder | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v4.2 | 0.541 | 0.802 | 0.533 | 0.500 | 65/122 | 16 | 0.833 | 0.063 | 82 |
| v5 | 0.600 | 0.700 | 0.631 | 0.619 | 77/122 | 33 | 0.667 | 0.070 | 151 |
| v5.1 | **0.650** | 0.697 | **0.689** | **0.658** | **84/122** | 36 | **1.000** | 0.098 | 153 |

Run: `runs/hc-v5-v4-dev-a` (p02 p05 p08 p11 p14 p17). No session hit the cap or fell back to engine findings.

- **Recall gains come from types with no check.** v5.1 finds 8 of 12 lapsed sponsor certifications (v4.2: 3) and
  starts finding held-out types (2 of 3 inadequate registrations, 3 of 9 undelegated IP handling).
- **One type dominates the misses.** Late IRB deviation reports are 18 of 122 expected; every arm finds 2 or fewer.
- **About a third of v5.1's false positives come from misclassification.** 12 of 36 are "lacks a version date" on a
  protocol synopsis or a parental permission page that extraction typed as protocol or consent form.
- **Several false positives repeat across binders and look like real inconsistencies in the generated documents**:
  assent forms stamped approved before the IRB approval letter (p05 p11 p17), IRB correspondence logs dating the
  initial submission after the initial approval (p08 p17), an adult recruitment flyer or adult protocol population in
  a pediatric binder (p08 p17). The judge does not review unmatched findings, so these count as false positives.
- v4.2 on p02 returned 3 issues where the checks gave more; the v5 answer schema's `total_found` makes such drops visible.

## Extraction arms on dataset v4.1 dev p03 p05 p14 (2026-12-13)

Fresh extraction (empty cache) through the harness's own path, `python -m oracle.diagnose quality --fresh`. 442
documents per arm. "Findings changed" swaps each misread document alone into the truth binder and counts check
results added or removed against the rules run on truth documents.

| Arm | Classification | Field accuracy | Null on required | Findings changed | Notes on real errors | Calls | Cost (3 binders) | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v4, Haiku | 94.6% | 93.4% | 6 | +13 −1 (12 docs) | | 980 | $0.68 | 582 |
| v5 low, Haiku | 94.8% | 93.7% | 7 | +10 (8 docs) | 4 of 86 | 983 | $0.71 | 536 |
| v5 medium, Haiku | 96.2% | 93.7% | 9 | +9 (7 docs) | 7 of 79 | 983 | $0.46 | 555 |
| v5 first page, Haiku | 94.8% | 93.8% | 6 | +11 (9 docs) | 5 of 83 | 983 | $0.41 | 667 |
| **v5 batch, Haiku** | **96.8%** | **94.7%** | 7 | +10 (8 docs) | 4 of 99 | **557** | **$0.32** | **480** |
| v5 low, Sonnet | 97.3% | 94.1% | 3 | +10 (8 docs) | 5 of 77 | 987 | $9.33 | 692 |

Runs: `runs/extraction-quality/x41-*.json`. Arms ran three at a time, so prompt-cache reuse makes the per-arm costs
of the per-document Haiku arms noisy; the batch arm's lower cost comes from 43% fewer calls.

- **The classification rule works.** No v5 arm reads a protocol synopsis as the protocol, which v4 still does.
- **Batch classification is the best Haiku arm** on every measure and the cheapest.
- **Sonnet is not worth it for extraction**: 13 times the batch arm's cost for half a point of classification.
- **Notes do not point at errors.** 4-9% of notes sit on a field that was wrong or missing; most are "missing" on
  values the document really lacks. They add agent context without signal.
- Most remaining findings changed come from documents the key types as other but the auditor reads as a sponsor task
  matrix, an IP accountability log or a consent form. Some of those added findings may match held-out key findings,
  so "findings changed" measures disagreement with the rules on truth documents, not harm.

## Agents v4.2, v5, v5.1 and v5.2 on dataset v4.1 dev, set A (2026-12-13)

Same six binders and settings as the v4 run above, on the fixed dataset. v5.2 is v5 with extraction v5 (notes,
classification rule, low effort), extracted cold, so its cost and latency include extraction.

| Arm | Score | Precision | Recall | Found | FP | Top blocker first | Paid $/binder | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v4.2 | 0.551 | 0.815 | 0.541 | 66/122 | 15 | 0.833 | 0.05 | 99 |
| v5 | 0.638 | 0.743 | **0.697** | **85/122** | 29 | 0.833 | 0.09 | 167 |
| v5.1 | **0.653** | 0.713 | **0.697** | **85/122** | 33 | 0.833 | 0.09 | 179 |
| v5.2 | 0.634 | **0.757** | 0.664 | 81/122 | **26** | **1.000** | 0.23 (cold) | 335 (cold) |

Run: `runs/hc-v5-v41-dev-a`.

- **The dataset fix removed the population and stamp-order false positives** (0 and at most 1 per arm, from about 8).
- **The classification rule halves version-date false positives**: 6 for v5.2 against 10 and 11 for v5 and v5.1.
- **The v5 family stays ahead of v4.2 by 0.08-0.10.** Between v5, v5.1 and v5.2 the spread (0.634-0.653) is within
  run-to-run variance: v5 moved from 0.600 to 0.638 between the v4 and v4.1 runs.
- Late IRB deviation reports (18 expected) remain the largest miss: 4 at best.

## Native baselines on dataset v4.1 (2026-12-13)

Native Claude Haiku 5.5 @medium and native Codex Terra 6.1 @medium, issue cap 40, Sonnet 5.5 judge.

| Split | Arm | Score | Precision | Recall | Weighted recall | Found | FP | $/binder | s/binder |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Holdout q01-q06 | Native Haiku | 0.556 | 0.34 | 0.88 | 0.87 | 93/106 | 155 | 0.74 | 319 |
| Holdout q01-q06 | Native Terra | 0.550 | 0.58 | 0.66 | 0.67 | 70/106 | 46 | 0.16 | 86 |
| Dev A | Native Haiku | 0.561 | 0.42 | 0.83 | 0.85 | 101/122 | 128 | 0.67 | 311 |
| Dev A (4 of 6) | Native Terra | 0.612 | 0.70 | 0.70 | 0.72 | 58/83 | 23 | 0.14 | 84 |

Runs: `runs/v41-holdout-baselines`, `runs/v41-dev-a-baselines`. Terra's p08 and p14 were first rejected by the
workspace guard (an awk pattern and a `/dev/stdin` read, both inside the binder; the second is now allowed), then hit
the Codex usage limit on retry.

- **Native Haiku finds the held-out issue types the Oracle agent misses**, by reading every document: on dev A it
  finds 16 of 18 late deviation reports, 9 of 9 undelegated IP handling and 12 of 12 lapsed sponsor certifications,
  against v5.1's 2, 5 and 6. It misses what the rules catch: missing documents and credentials expiring soon.
- Its precision (0.34-0.42) keeps its score near Terra's despite the recall.

## Agents v5.3 and v5.4 on dataset v4.1 dev, set A (2026-12-13)

v5.3 is v5.1 with extraction v5.1 (batched classification, notes off). v5.4 adds the deviation reporting check
(deviation log and IRB correspondence log joined against the sponsor's window; extraction v5.2). Both ran in one run
directory with the same system prompt (sha 2fe9cd99), after the deviation requirement entered the definitions, so
v5.3's catalog world model already lists it. Extraction was cold for both.

| Arm | Score | Precision | Recall | Weighted recall | Found | FP | Top blocker first | $/binder | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v4.2 (earlier run) | 0.551 | 0.815 | 0.541 | 0.515 | 66/122 | 15 | 0.833 | 0.05 | 99 |
| v5.1 (earlier run) | 0.653 | 0.713 | 0.697 | 0.678 | 85/122 | 33 | 0.833 | 0.09 | 179 |
| v5.3 | 0.803 | 0.781 | 0.820 | 0.822 | 100/122 | 25 | 1.000 | 0.17 | 198 |
| **v5.4** | **0.838** | **0.836** | **0.852** | **0.861** | **104/122** | 20 | **1.000** | 0.09 | 173 |

Run: `runs/hc-v53-v54-v41-dev-a`.

- **v5.4's check finds all 18 late deviation reports** (code fired 3 per binder).
- **v5.3 already finds 14 of 18** with no check: the catalog world model names the requirement, and the agent then
  joins the logs itself. A cited requirement in the world model changes what the agent looks for, which is part of
  v5.3's jump over v5.1 (0.653 to 0.803) besides batched classification.
- v5.4 is cheaper and faster than v5.3 (code does the join) but still slower and costlier than v4.2, with 5 more false
  positives. Dev set B (v4.2 against v5.4) and v5.5 on set A are running.

## Agent v5.5 on dataset v4.1 dev, set A (2026-12-13)

v5.5 adds two checks on sponsor-stated staff rules: a task credential lapsed under the sponsor's reissue period, and
a task-log entry by someone not delegated the task (extraction v5.3). Cold extraction.

| Arm | Score | Precision | Recall | Weighted recall | Found | FP | $/binder | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v5.4 | **0.838** | 0.836 | **0.852** | **0.861** | **104/122** | 20 | 0.09 | 173 |
| v5.5 | 0.804 | **0.866** | 0.844 | 0.822 | 103/122 | **16** | 0.10 | 208 |

Run: `runs/hc-v55-v41-dev-a`.

- **The credential check finds all 12 lapsed sponsor certifications** (v5.4: 6), but at P1 where the key has P2, so
  none earns severity credit and the tier-weighted score drops.
- **The task-log check never fired** on any binder; undelegated IP handling fell from 5 to 1 of 9, as the agent left
  the class to a check that produced nothing.
- Not promoted. v5.6 re-tiers the credential check, fixes the task-log check, and reads consent components (assent,
  parental permission, translation) as parts of a consent version, which accounts for 7 of v5.4's 20 false positives.

## Agents v4.2 and v5.4 on dataset v4.1 dev, set B (2026-12-13)

Set B (p03 p06 p09 p12 p15 p18) was not used to build v5.3-v5.5. Both arms extracted cold.

| Arm | Score | Precision | Recall | Weighted recall | Found | FP | Top blocker first | $/binder | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v4.2 | 0.626 | 0.850 | 0.595 | 0.595 | 69/116 | 12 | **1.000** | 0.21 | 238 |
| **v5.4** | **0.808** | **0.916** | **0.750** | **0.787** | **87/116** | **8** | 0.833 | **0.16** | **170** |

Run: `runs/hc-v54-v41-dev-b`. v5.4 confirms on the held-back dev half: it beats v4.2 on score, precision, recall,
false positives, cost and latency; it puts the top blocker first on 5 of 6 binders against 6 of 6.

## Agent v5.4 on dataset v4.1 holdout (2026-12-13)

Run once, headline only (no sessions or failures read). Cold extraction.

| Arm | Score | Precision | Recall | Weighted recall | Found | FP | Top blocker first | $/binder | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Oracle v5.4** | **0.865** | **0.795** | 0.877 | **0.896** | 93/106 | 23 | **0.8** | 0.22 | 274 |
| Native Haiku | 0.556 | 0.343 | 0.877 | 0.870 | 93/106 | 155 | 0.4 | 0.74 | 319 |
| Native Terra | 0.550 | 0.582 | 0.660 | 0.667 | 70/106 | 46 | 0.4 | 0.16 | 86 |

Run: `runs/hc-v54-v41-holdout`. Production v4.2 has no v4.1 holdout run, so promotion waits for the v4.2-dataset
reruns, where v4.2, v5.4 and v5.6 run on the same documents.

## Agents v4.2, v5.4 and v5.6 on dataset v4.2 (2026-12-13)

Dev set A (p02 p05 p08 p11 p14 p17), and the holdout run once (headline only, no sessions or failures read).
Precision is found / (found + false positives). Cost and latency are medians per binder and depend on which
extraction results were already cached, so they compare arms only roughly.

| Split | Arm | Score | Precision | Recall | Found | FP | Top blocker first | $/binder | s/binder |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| dev A | v4.2 | 0.535 | 0.842 | 0.525 | 64/122 | 12 | 0.833 | 0.03 | 87 |
| dev A | v5.4 | 0.864 | 0.897 | 0.852 | 104/122 | 12 | 0.833 | 0.10 | 210 |
| dev A | **v5.6** | **0.888** | **0.939** | **0.885** | **108/122** | **7** | **1.000** | 0.06 | 147 |
| holdout | v4.2 | 0.652 | 0.841 | 0.651 | 69/106 | 13 | 1.000 | 0.22 | 255 |
| holdout | **v5.4** | **0.810** | **0.857** | **0.792** | **84/106** | 14 | 1.000 | **0.07** | **128** |
| holdout | Native Haiku | 0.544 | 0.411 | 0.783 | 83/106 | 119 | 0.8 | 0.71 | 332 |

Runs: `runs/v42-dev-a`, `runs/v42-holdout-agents`, `runs/v42-holdout-baselines`. On the same documents v5.4 beats
production v4.2 on holdout score, precision and recall, ties on top blocker first, and has one more false positive.
v5.6 beats v5.4 on every dev A metric. Native Terra on the v4.2 holdout, v5.6 on dev set B and v5.6 on the holdout
are still to run.

## Agent v5.6 confirmation and cold-cache cost on dataset v4.2 (2026-12-13)

v5.6 on dev set B and once on the holdout (headline only, no sessions or failures read):

| Split | Arm | Score | Precision | Recall | Found | FP | Top blocker first | $/binder | s/binder |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| dev B | v5.6 | 0.932 | 0.924 | 0.940 | 109/116 | 9 | 0.833 | 0.08 | 241 |
| holdout | v4.2 | 0.652 | 0.841 | 0.651 | 69/106 | 13 | 1.000 | — | — |
| holdout | v5.4 | 0.810 | 0.857 | 0.792 | 84/106 | 14 | 1.000 | — | — |
| holdout | **v5.6** | **0.898** | **0.904** | **0.887** | **94/106** | **10** | **1.000** | 0.06 | 222 |

Cold cost and latency: v4.2 and v5.6 on dev A, each with its own empty extraction cache (no cache hits in either),
running at the same time as two other evals, so both latencies are inflated by the same load:

| Arm | Score | Found | FP | Extraction calls/binder | $/binder | Median s/binder | Median extraction s |
|---|---:|---:|---:|---:|---:|---:|---:|
| v4.2 cold | 0.619 | 74/122 | 15 | ~317 | 0.248 | 421 | 383 |
| **v5.6 cold** | **0.886** | **108/122** | **8** | ~181 | **0.151** | **386** | **291** |

Runs: `runs/v42-dev-b-v56`, `runs/v42-holdout-v56`, `runs/v42-dev-a-cold-v42`, `runs/v42-dev-a-cold-v56`. From a cold
start v5.6 costs 39% less than v4.2 and finishes sooner: batched classification makes ~43% fewer extraction calls,
while its agent loop takes longer (median ~95 s against ~38 s after extraction). The earlier "v4.2 is cheaper"
reading came from cached extraction. v4.2's cold dev A score (0.619) is higher than its warm one (0.535), which shows
the run-to-run spread of one six-binder run.

## Native Terra on the dataset v4.2 holdout (2026-12-13)

`codex:gpt-6.1-terra@medium`, issue limit 40, run once (headline only). Codex runs on plan credits, so cost is not metered.

| Arm | Score | Precision | Recall | Found | FP | Top blocker first | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Oracle v5.6** | **0.898** | **0.904** | **0.887** | **94/106** | **10** | **1.0** | 222 |
| Native Terra | 0.599 | 0.743 | 0.708 | 75/106 | 26 | 0.4 | 86 |
| Native Haiku | 0.544 | 0.411 | 0.783 | 83/106 | 119 | 0.8 | 332 |

Run: `runs/v42-holdout-terra`. All six sessions finished without errors. Terra is faster than the agent and more precise
than native Haiku, but it misses more issues than either and ranks the top blocker first least often (0.4).

## Complete baselines on the dataset v1 and v2 holdouts (2026-12-14)

The earlier v1 holdout runs were graded on protocol PDFs that commit 84f6b995 later changed, and v2 had no native
baselines. Both holdouts were rerun with every arm on today's files, once each, judged by Sonnet 5.5. The v0 arm is
`claude:claude-haiku-5-5@medium+oracle`: native Claude Code with the oracle-audit plugin. It is today's plugin, which
extracts with Haiku 5.5 and runs the current rules, not the original prototype (local Qwen extraction, one binder).

Dataset v1 holdout, 6 binders, 39 expected issues:

| Arm | Score | Weighted recall | Precision | Found | FP | $ (6 binders) | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Oracle v1 (Haiku 5.5)** | **0.954** | **1.000** | **0.867** | **39/39** | **6** | **0.05** | **28** |
| v0: Claude Code + plugin (Haiku 5.5) | 0.680 | 1.000 | 0.342 | 39/39 | 73 | 2.46 | 287 |
| Native Terra (Codex) | 0.627 | 0.809 | 0.569 | 30/39 | 22 | 0.31 | 52 |
| Native Haiku (Claude Code) | 0.507 | 0.941 | 0.233 | 36/39 | 112 | 2.43 | 229 |

Dataset v2 holdout, 6 binders, 53 expected issues (Oracle v5 scored 1.000 with 0 false positives on this holdout):

| Arm | Score | Weighted recall | Precision | Found | FP | $ (6 binders) | s/binder |
|---|---:|---:|---:|---:|---:|---:|---:|
| Native Terra (Codex) | 0.601 | 0.794 | 0.644 | 41/53 | 21 | 0.65 | 73 |
| Native Haiku (Claude Code) | 0.555 | 0.863 | 0.323 | 45/53 | 90 | 3.82 | 237 |

Runs: `runs/v1-holdout-complete`, `runs/v2-holdout-baselines`. Dollar figures are API-equivalent; CLI arms ran on plan
credits. On today's files native Haiku scores 50.7% on v1, far below the 86.8% recorded on the earlier files, mostly
from false positives (112). Today's plugin finds every v1 issue but keeps native Haiku's false-positive habit (73), so
it beats native Haiku here, unlike the original prototype on one binder (58.3% against 91.7%). Oracle's lead comes
from precision: the same model returns 6 false positives instead of 73 to 112.

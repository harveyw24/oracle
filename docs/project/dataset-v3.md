# Dataset v3 design

> Superseded by [dataset v5](dataset-v5.md). Binder ids in this note (dev-xx, hard-xx, hold-xx, f0x) are retired; v5 maps them to d01-d18 and h01-h06.

Status: 2026-12-12. Steps 1 to 4 landed on the `harder-binders` branch; steps 5 and 6 are proposed. See [Next session](#next-session). Builds on [dataset v2](dataset-v2.md). Sonnet 5.5 found all 18 labelled issues in five v2 binders. It also reported 37 valid findings that no label covered, and most of those came from generator artifacts. v3 has two aims. First, make the ground truth complete enough that "no other issues" is a claim we can test. Second, make the hard part finding the main blocker, not spotting any single defect.

## 1. The world manifest is the ground truth

Each binder gets a `manifest.json`. It holds every fact that a check, a contradiction or a date comparison could depend on. Documents are renderings of the manifest. An LLM may write the prose and structure around these facts, but it never writes a fact.

`synth/world.py` already holds most of this state in the `World` dataclass. v3 makes it a typed, serialized model and the single source for rendering, defects and scoring.

```
Manifest
  study      id, protocol_number, phase, study_type, ind_number | null, sponsor, product, indication
  dates      as_of, activation_target, siv
  site       name, address, irb {name, address, kind: local | central}
  versions   protocol [{version, issued}], consent [...], ib [...]
  approvals  [{review: initial | amendment | continuing, approved, expires | null, protocol, consents}]
  people     [{id, names (canonical and variants), role, on_delegation, tasks, start, end | null,
               license {state, number, issued, expires}, gcp {completed, expires | null},
               cv {signed}, disclosure {signed}}]
  labs       [{id, names, address, clia {number, effective, expires, exemption | null}, analytes}]
  equipment  [{asset_id, serial, kind, calibrated, due}]
  policy     sponsor rules that vary by study (section 4)
  catalog    expected documents (below)
  defects    [{id, kind, edits to the manifest or a document, expected findings, root}]
```

**Catalog.** The catalog lists each expected document type with three parts:

- an applicability rule, for example `1572 if ind_number`, `cv for people where role in investigators or policy.cv_all_staff`, or `calibration for equipment the protocol requires`;
- the properties a compliant copy must have, for example `signed`, `lists every sub_investigator`, `version == current`, `valid through activation_target`;
- the manifest fields each property draws from.

**Planted issues are differences.** An issue is either a manifest fact that breaks a catalog property, such as a license expiring before activation, or a document that differs from the manifest, such as a missing document, a missing signature, or a field that contradicts it. The expected findings then come from comparing the manifest with the documents. This is a second derivation, independent of `CHECKS`. Today the replay test compares the checks only with themselves. In v3 it compares the checks against the catalog. When they disagree, one of the two is wrong, and the disagreement shows us which issue to look at.

**The LLM writes the fluff.** Prose sections, letter bodies and CV narratives may be generated. Every person's name, date, version, number, serial and address on the page must come from a manifest field.

**Provenance check.** The renderer records which field produced each printed value. A test reads the finished PDF text and fails when a value of those kinds appears that no field accounts for. That covers dates, names, versions, protocol numbers, serials, CLIA numbers and addresses. Most v2 artifacts would have failed this test. The free-text screen in `synth/corpus.py` becomes a fallback.

**Clean-world invariants.** These rules hold in every manifest before defects are applied. Dates follow the expected order: license issued before employment, CV signed before the 1572, training before delegation, approval before training on that version. Each entity has one canonical value: the site address, protocol number, IRB and sponsor are the same everywhere. Every person on the delegation log has the documents the catalog requires. `synth/validate.py` grows into this rule set and stays separate from `CHECKS`.

## 2. Scoring

Each run reports five numbers per model:

- **Score**: recall weighted toward blockers, with class weights 8, 4, 2 and 1 from blocker down to warning.
- **Top blocker first**: the share of binders whose first finding is one of their highest-class expected issues.
- **F1** over all findings.
- **Issues found** over issues expected.
- **False positives**.

Severity agreement is not scored. The only severity signal is whether the most urgent issue comes first. A valid finding with no label is not a false positive. Unlabelled findings are triaged as a generator bug, a missing label, acceptable noise or a false positive, and only false positives count. Decisions are recorded in `data/adjudications.tsv`, keyed by binder and finding text, so the triage carries over between runs. Missing labels count against the dataset, not the auditor.

## 3. Cases

**Chained changes.** One upstream change leaves stale records downstream, and the root ranks first. Examples:

- **PI change:** 1572, delegation sign-off, IRB notification, financial disclosure, CV, license.
- **Lab change:** 1572 section 4, CLIA certificate, normal ranges, protocol lab manual.
- **New IB edition:** IRB submission, acknowledgment, training.
- **IRB change:** 1572 section 3, approval history.
- **Site move:** 1572 address, lab address, IRB letter.

Existing cascades: `staff_turnover`, `amendment_pending`.

**Contract, budget and ethics queues.** Real activation delays often come from an unsigned contract clause, a budget still waiting in an approval queue, or a slow IRB. These need new document types: a contract status memo or redline with open clauses, a budget approval email, and an activation tracker. Each has lead times, so the top-1 root becomes a real choice.

**Unreferenced distractors.** These are documents that look relevant but belong to nobody the requirements cover:

- the CV of someone who appears only in an email chain;
- a license for a former employee;
- GCP certificates for another study's staff;
- an old CV and an expired license kept beside the current ones.

**Conditional exemptions.** These are cases where the obvious rule does not apply. Each needs a cited source in `docs/research/verified/` before it becomes a trap.

| Candidate | Status |
|---|---|
| A signed 1572 does not need re-execution when the form's printed OMB expiry passes | In FP research list; the generator prints a fixed 2029 expiry, so the trap never fires. Vary the printed expiry. |
| Labs in New York and Washington operate under a CMS-approved state exemption from CLIA | Plausible; needs source |
| A CLIA certificate of waiver covers waived tests only | Plausible; needs source |
| A lab certificate past its printed expiry carries a CMS grace or extension | Not confirmed; no source found yet |
| A state license stays valid while a timely renewal is pending | Varies by state; needs source per state |
| A new sub-investigator recorded by note to file before the revised 1572 | FDA does not require a new 1572 for an added sub-I (FP-04); sponsor rule decides |

**Sponsor policy.** Each binder carries a sponsor checklist that sets the rules the catalog uses: whether CVs must be re-signed every two years, whether nurse licenses are collected, and whether GCP is renewed every three years. The same document can then be compliant in one binder and a finding in another.

## 4. Escalation

If v3 is still easy for frontier auditors, vary the study type: IND drug, IDE device, non-IND (exempt) and investigator-initiated studies. Applicability is the first thing an auditor must infer from the binder. A model that has learned one study's checklist then has to work out the rules again for each study.

## Step 1 outcome

- `World` is now the manifest: a Pydantic model written to `data/<split>/<id>/manifest.json`, beside `truth.json` and outside the `binder/` folder auditors receive. It holds every fact the documents print, including per-person license state and dates, GCP provider and printed expiry, tasks, PI authorization date, training sessions, the IRB approval history and each signature date.
- Defects run in two stages. 25 world defects and 2 world traps edit the manifest before `build`; 22 record defects and 6 record traps edit documents after. `staff_turnover` and the `departed_staff` trap have a part in each stage; `amendment_pending` is now purely a world change.
- `clean_world_violations` checks 24 invariants on every unmodified manifest, with a 90-day margin past activation, and `make` refuses a world that breaks one.
- Regenerating all 20 binders left every PDF and `truth.json` byte-identical except dev-12. There `consent_unapproved` used to rewrite the v2.0 consent in place as v3.0; it now adds consent v3.0 beside the approved v2.0. Truth replay stays exact.
- The catalog moved to step 3, where its first consumer (catalog-derived expected findings) lands.

## Order of work

1. Done: manifest model and clean-world invariants, with `World` and the defects ported.
2. Done: provenance check on rendered PDFs (`provenance_violations`, run by `write`).
3. Done: catalog-derived expected findings (`synth/catalog.py`), cross-checked against declared findings and `CHECKS` in `tests/test_synth.py`.
4. Done: five-number scoring and the adjudication ledger (`data/adjudications.tsv`, header only so far). The dashboard shows the five numbers.
5. Chained changes, distractors and sourced exemptions.
6. Contract and budget document types, sponsor policy, then study types.

## Next session

State on 2026-12-12, branch `harder-binders` in the `oracle-harder` worktree. Main has the graph audit MVP committed (`a6bbd1a`) and is merged into this branch.

1. **Eval harness v2 is in place.** It uses the chat-style baseline prompt `calibrate.TASK`, at most 10 findings, match-only grading by Sonnet 5.5, and cost and latency in every summary. Treat this prompt as final for before-and-after comparisons. Change it only with a decision row.
2. **Hard pair.** `data/hard/hard-01` is clean and `hard-02` holds the defects Haiku missed, behind four traps ([results](results.md#baseline-eval-v2-and-the-hard-pair-2026-12-12)). Next, add more defects of the kind Haiku misses: dates that lapse between activation and a later deadline, and rules that need an implied expiry. Repeat each trial at least twice, because Haiku's misses vary between runs.
3. **Ontology plugin, merged, with same-model extraction and graph traces.** The design for a fuller ontology is in [ontology.md](ontology.md). The dashboard shows each profile's ontology at `#/ontology`, and on plugin-arm binder pages it shows the graph the tool built against the truth graph. `plugins/oracle-audit` has a skill describing the requirement ontology and an MCP tool, `audit_binder`, that runs extraction plus the graph verifier on the binder copy. Add `+oracle` to a `claude:` model spec to run the same session with the plugin. The one-binder smoke favoured baseline ([results](results.md#ontology-plugin-smoke-2026-12-12)). Next:
   - Run the paired comparison on hard-02 and about five dev binders, roughly $0.45 a binder for both conditions.
   - Make the tool fast and reliable: cache extractions or use a stronger extractor.
   - Close the graph verifier's 5 missing v3 rules.
   - Decide whether the skill should ask the agent to verify tool findings or to trust them.
4. **Generator realism, still open.** Each comes from the hard-01 false positives:
   - The consent text does not mention the protocol's procedures (ECG, PK sampling, pregnancy testing).
   - The Investigator's Brochure is three sections long.
   - The Summary of Changes cites sections whose text does not change.
   - Temperature logs do not name their asset.
   - The graph verifier misses 5 of 47 v3 labels (`oracle eval --system graph`).
5. **Then step 5 and step 6** as designed above.

To browse runs, start the dashboard from this worktree on another port: `uv run python -c "from pathlib import Path; from oracle.web.app import serve; serve(Path('data'), port=8001)"`.

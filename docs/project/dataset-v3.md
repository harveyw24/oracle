# Dataset v3 design

Status: 2026-12-12. Step 1 landed (manifest and clean-world invariants); the rest is proposed. Builds on [dataset v2](dataset-v2.md). Sonnet 5.5 found all 18 labelled issues in five v2 binders. It also reported 37 valid findings that no label covered, and most of those came from generator artifacts. v3 has two aims. First, make the ground truth complete enough that "no other issues" is a claim we can test. Second, make the hard part finding the main blocker, not spotting any single defect.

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

The headline metric is **weighted recall of blocker and critical issues**. Recall is reported per binder and pooled, together with **top-1 root**: whether the auditor's first item is the root issue of the binder's highest-priority chain.

We also report **precision** and **F1** over all findings. Precision is only meaningful once unlabelled findings are judged, because a valid finding with no label is not a false positive. Each unlabelled finding is triaged into one of four classes:

- a generator bug, to be fixed;
- a missing label, to be added to the manifest;
- acceptable noise, kept and not counted;
- a false positive, counted.

Decisions are recorded in `data/adjudications.tsv`, keyed by binder and finding text, so the triage carries over between runs. Missing labels count against the dataset, not the auditor.

False negatives weigh more than false positives in the headline score. Precision is reported beside it, because each false positive costs a coordinator time to verify.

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
2. Provenance check on rendered PDFs.
3. Catalog and catalog-derived expected findings, cross-checked against `CHECKS`.
4. Scoring: weighted recall, top-1 root, precision, F1 and the adjudication ledger.
5. Chained changes, distractors and sourced exemptions.
6. Contract and budget document types, sponsor policy, then study types.

# Dataset v2

Status: 2026-12-12. Replaces the v1 binders after Terra found 18 of 20 v1 issues (see [results](results.md)). The aim is cases that test regulatory reasoning and cross-document work. Scans and handwriting are deliberately out of scope.

## What changed in the clean world

| Area | v1 | v2 |
|---|---|---|
| Staff | 6 to 7 people | 9 to 12: two or three sub-investigators, two coordinators, two or three nurses, a pharmacist, one or two lab technicians |
| IRB history | One approval letter covering the current protocol, with its own one-year clock | Initial approval, an amendment approval and, for studies older than a year, a continuing-review approval. Amendment letters state no expiry. The approval period runs from the initial or continuing-review approval. |
| Superseded records | Optional trap | Always present: protocol, signature page and consent for version 1.0 beside version 2.0 |
| Protocol | 2 pages | 10 to 15 pages: synopsis, background, objectives, eligibility lists, procedures, schedule of assessments, safety, statistics, ethics and a sample-handling appendix. Required equipment and the central laboratory appear only in the procedure text and the schedule. |
| IB and consent | 1 page each | Several pages of product and participant-facing text |
| CVs | One table | Education, experience, research history, board certification, publications, memberships, attestation |
| GCP certificates | All print an expiry | Some providers print only a completion date, so expiry follows the 3-year convention |
| Distractors | 4 one-line notes | SIV report with attendees, note to file, IP shipment notice, empty screening and deviation logs, temperature log |
| Volume | About 37 PDFs, 6k tokens of text | About 55 to 67 PDFs, several times the text |

Background prose comes from a corpus written once by a local model (`synth/corpus.py`) and committed under `synth/corpus/`. A screen rejects passages that mention dates, versions, labs, equipment or oversight bodies, so prose cannot contradict a checked fact.

A timeline validator (`synth/validate.py`) rejects any binder with a completed event after the audit date, an interval that ends before it starts, an approval of a version before it was issued, or training on a version before it was issued. `dataset.make` raises on any violation.

## New failure modes

| Family | Defect | What makes it hard | Check |
|---|---|---|---|
| Version chains | `irb_ack_only` now hits the amendment letter | The initial approval is present and looks complete. Only the amendment receipt shows the current version is unapproved. | `irb.protocol_version_not_approved`, `irb.consent_version_not_approved` |
| Version chains | `consent_amendment_not_approved` | The amendment letter approves the protocol but lists only the old consent | `irb.consent_version_not_approved` |
| Unprinted expiry | `irb_continuing_review_missing` | A recent amendment letter states no expiry. The initial approval's year has run out with no continuing review. | `irb.approval_expired` |
| Unprinted expiry | `gcp_implicit_expired` | The certificate prints only a completion date | `training.gcp_expired` |
| Buried requirement | `form1572_drop_lab` | The central lab is named only in the protocol's procedure text and appendix | `form1572.lab_not_listed` (new) |
| Current document | `unsigned_1572_copy` trap | A blank, unsigned copy sits beside the signed 1572. The signed form governs. | none |
| Delegation timing | `delegation_authorized_late` | PI initials are dated after the delegated start date | `delegation.authorized_after_start` (new) |
| Role knowledge | `task_outside_role` | A nurse is delegated prescribing. Only a reader who knows which tasks need an investigator catches it. Holdout only. | `delegation.task_outside_role` (new) |

## Cascades

A cascade is one event that leaves several linked gaps. The answer key ranks the root first.

- **`staff_turnover`.** A sub-investigator joins six days before the audit. The CV, license and GCP certificate are filed. The signed 1572 does not list them, and an unsigned revision that does is filed beside it. The financial disclosure is missing. The PI authorized the delegation after the start date. There is no protocol training. Four findings.
- **`amendment_pending`.** The sponsor issued protocol and consent 3.0. Staff were trained on 3.0, but the IRB letter for it is only a submission receipt, and the PI has not signed the 3.0 signature page. Three findings. The IRB approval has the longest lead time.
- **Credential decay (dev-10).** A PI license, local CLIA certificate and equipment calibration all lapse between the audit and activation, and one GCP certificate lapses soon after.

## Splits

Dev has 15 binders that cover every check except `delegation.task_outside_role` (holdout family C) and `protocol.missing`. Dev-01 and dev-02 are clean and carry traps. Holdout follows the agreed composition:

- **A. Clean.** hold-01 (with traps) and hold-02.
- **B. Seen families in new worlds.** hold-03 and hold-04.
- **C. A family unseen in dev.** hold-05.

## Known limits

- Extraction reads the first 12,000 characters of each document. Requirements now sit deep in long protocols, so the pipeline needs page-aware extraction before it can find them.
- FDA does not require a new 1572 when a sub-investigator is added (FP-04). `form1572.subinvestigator_not_listed` encodes a sponsor rule, as before.

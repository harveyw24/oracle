# Benchmark dataset v1 (generator refresh v5)

Branch `refresh` (cut from `harder-binders`). This is the final refresh before the benchmark is frozen. It replaces the three folders `data/dev`, `data/hard` and `data/holdout` with two splits, **18 dev and 6 holdout binders**, a 3:1 ratio. Every binder has the start-up records switched on (`records=True`), so every check can fire. Holdout binders use worlds (seeds 201 to 206) that no dev binder uses. Frozen as benchmark dataset **v1** on 2026-12-13: see [Freeze](#freeze).

## Layout

```
data/<split>/<id>/binder/            the PDFs an auditor sees, and nothing else
data/keys/<split>/<id>/truth.json    spec (with difficulty), dates, expected findings, true facts
data/keys/<split>/<id>/manifest.json the world the PDFs render from
data/freeze.json                     sha256 of every holdout file and every key (uncommitted until review)
```

`oracle.synth.dataset.key_dir`, `truth_path` and `load_truth` resolve a binder folder to its key. `SPLITS = ("dev", "holdout")` drives the CLI (`oracle eval --split`), `oracle.calibrate --split`, `oracle.diagnose --split` and the dashboard. Each spec carries `difficulty`: `hard` when a binder has an edge-of-window date, an implicit expiry, a cascade, a sponsor override, a defect Haiku has missed before, or (when clean) traps that look like real defects (T-02, T-06, T-10); `standard` otherwise.

Regenerate with the AGENTS.md command. Generation is deterministic: regenerating with no code change leaves `git status` clean (apart from the untracked `data/freeze.json`).

## Binders

### dev

| id | difficulty | study | layout | world | PDFs | defects | traps |
| --- | --- | --- | --- | --- | --- | --- | --- |
| d01 | hard | IND | florence | 402 | 92 | none (clean) | `omb_expired_1572`, `gcp_r2_course:nurse`, `sponsor_lenient_cv:subi`, `poc_lab`, `name_variants:pi`, `staff_name_variants:coordinator`, `departed_staff:pharmacist`, `unlisted_staff_documents`, `superseded_normal_ranges:central_lab`, `conditional_before_final`, `gcp_without_expiry:coordinator`, `cta_draft_copy`, `roster_superseded` |
| d02 | standard | IND | nih | 102 | 85 | none (clean) | `name_variants:pi`, `lab_alias:central_lab`, `unlisted_staff_documents`, `misleading_1572_filename`, `departed_staff:pharmacist`, `trained_on_approval_day:nurse` |
| d03 | hard | IND | nih | 401 | 82 | `drop_calibration:bp_monitor`, `ranges_missing_analyte:central_lab`, `lab_certificate_type_insufficient:local_lab`, `sponsor_stricter_cv:subi`, `advertisement_revised`, `label_without_caution` | `poc_lab`, `name_variants:pi`, `departed_staff:pharmacist`, `unsigned_1572_copy` |
| d04 | hard | IND | flat | 403 | 84 | `pi_change`, `drop_system_training:pi` | `unlisted_staff_documents`, `staff_name_variants:coordinator`, `departed_staff:coordinator`, `poc_lab` |
| d05 | hard | non-IND | nih | 404 | 70 | `consent_unapproved`, `delegation_authorized_late:nurse`, `license_wrong_state:subi`, `advertisement_unapproved` | `poc_lab`, `name_variants:pi`, `lab_alias:local_lab` |
| d06 | hard | IND | florence | 405 | 84 | `sponsor_stricter_gcp:nurse`, `amendment_pending`, `calibration_overdue:asset0`, `form1572_drop_lab:central_lab`, `roster_no_nonscientist` | `gcp_r2_course:coordinator`, `unlisted_staff_documents`, `superseded_normal_ranges:central_lab` |
| d07 | standard | IND | nih | 117 | 78 | `roster_too_few_members`, `drop_cta`, `system_access_before_training:coordinator`, `drop_calibration:asset1`, `drop_lab_certificates:local_lab` | `poc_lab`, `departed_staff:pharmacist` |
| d08 | standard | non-IND | flat | 118 | 71 | `roster_no_unaffiliated`, `cta_unsigned`, `drop_system_training:pharmacist`, `drop_unblinding_procedure` | `name_variants:pi`, `gcp_without_expiry:coordinator` |
| d09 | standard | IND | florence | 119 | 79 | `advertisement_unapproved`, `label_without_caution`, `drop_unblinding_procedure`, `system_access_before_training:pi`, `license_expiring:subi` | `roster_superseded`, `unlisted_staff_documents` |
| d10 | hard | IND | florence | 301 | 82 | `calibration_due_soon:asset1`, `gcp_implicit_expired:coordinator`, `delegation_pending:lab_technician` | `name_variants:pi`, `lab_alias:local_lab`, `departed_staff:pharmacist`, `unsigned_1572_copy` |
| d11 | hard | IND | nih | 302 | 80 | `delegation_authorized_late:subi`, `license_expires_on_activation:pi`, `training_after_delegation:nurse`, `form1572_drop_lab:central_lab` | `gcp_without_expiry:coordinator`, `misleading_1572_filename`, `unlisted_staff_documents`, `name_variants:subi` |
| d12 | hard | non-IND | flat | 303 | 75 | `amendment_pending`, `lab_certificate_expired:central_lab`, `drop_normal_ranges:local_lab`, `task_outside_role:nurse` | `name_variants:pi`, `departed_staff:pharmacist`, `gcp_without_expiry:coordinator` |
| d13 | hard | IND | florence | 304 | 81 | `staff_turnover`, `irb_expiring`, `calibration_wrong_asset:asset2`, `gcp_expiring:pharmacist` | `lab_alias:local_lab`, `unsigned_1572_copy`, `departed_staff:coordinator`, `name_variants:pi` |
| d14 | hard | IND | flat | 305 | 80 | `form1572_signed_by_other:coordinator`, `form1572_wrong_protocol`, `training_before_amendment_approval:nurse`, `staff_name_mismatch:pharmacist` | `name_variants:pi`, `staff_name_variants:coordinator`, `conditional_before_final`, `irb_other_site_letter`, `trained_on_approval_day:lab_technician`, `superseded_normal_ranges:central_lab` |
| d15 | hard | non-IND | nih | 306 | 77 | `irb_wrong_site`, `irb_conditional_amendment`, `ranges_wrong_lab:central_lab`, `drop_version_date:consent` | `name_variants:subi`, `staff_name_variants:nurse`, `departed_staff:pharmacist`, `gcp_without_expiry:coordinator`, `superseded_normal_ranges:local_lab` |
| d16 | standard | IND | nih | 113 | 81 | `drop_irb_approval`, `unsign_1572`, `drop_license:subi`, `unsign_cv:subi`, `drop_gcp:lab_technician` | `poc_lab`, `staff_name_variants:coordinator`, `unsigned_1572_copy` |
| d17 | standard | IND | florence | 114 | 81 | `drop_1572`, `drop_ib`, `calibration_wrong_asset:asset0`, `training_old_version:nurse`, `lab_certificate_expiring:local_lab`, `delegation_unauthorized:coordinator` | `gcp_r2_course:pharmacist`, `sponsor_lenient_cv:pi` |
| d18 | standard | IND | flat | 115 | 70 | `drop_delegation_log`, `drop_protocol`, `form1572_wrong_irb`, `irb_continuing_review_missing`, `license_expired:pi`, `drop_cv:subi`, `lab_certificate_other_address:central_lab` | `staff_name_variants:coordinator`, `cta_draft_copy` |

### holdout

| id | difficulty | study | layout | world | PDFs | defects | traps |
| --- | --- | --- | --- | --- | --- | --- | --- |
| h01 | hard | IND | flat | 201 | 84 | none (clean) | `name_variants:subi`, `lab_alias:local_lab`, `unsigned_1572_copy`, `omb_expired_1572`, `gcp_r2_course:nurse`, `poc_lab`, `cta_draft_copy` |
| h02 | standard | non-IND | nih | 202 | 74 | `consent_unapproved`, `gcp_expired:coordinator`, `ranges_missing_analyte:central_lab`, `drop_cta`, `system_access_before_training:coordinator`, `stale_cv:pi`, `license_wrong_state:subi` | `departed_staff:pharmacist`, `staff_name_variants:nurse`, `gcp_without_expiry:lab_technician` |
| h03 | hard | IND | nih | 203 | 75 | `amendment_pending`, `drop_gcp:pharmacist`, `calibration_wrong_asset:asset1`, `roster_no_unaffiliated`, `drop_unblinding_procedure`, `unsign_cv:subi`, `form1572_drop_lab:central_lab` | `departed_staff:coordinator`, `superseded_normal_ranges:central_lab`, `name_variants:pi` |
| h04 | hard | IND | flat | 204 | 86 | `staff_turnover`, `irb_continuing_review_missing`, `license_expires_on_activation:pi`, `cta_unsigned`, `label_without_caution`, `drop_calibration:asset0` | `gcp_without_expiry:coordinator`, `misleading_1572_filename`, `roster_superseded` |
| h05 | standard | IND | florence | 205 | 77 | `task_outside_role:nurse`, `form1572_former_pi`, `lab_certificate_other_address:local_lab`, `advertisement_revised`, `drop_system_training:coordinator`, `lab_certificate_expired:central_lab`, `drop_ib` | `conditional_before_final`, `sponsor_lenient_cv:subi`, `unlisted_staff_documents` |
| h06 | hard | non-IND | florence | 206 | 73 | `delegation_authorized_late:subi`, `calibration_overdue:asset1`, `irb_expiring`, `roster_too_few_members`, `ranges_wrong_lab:central_lab`, `training_after_delegation:lab_technician` | `poc_lab`, `trained_on_approval_day:nurse`, `staff_name_variants:coordinator` |

## Variety

| | dev | holdout |
| --- | --- | --- |
| binders | 18 | 6 |
| clean | 2 (d01 florence, d02 nih) | 1 (h01 flat) |
| difficulty hard / standard | 11 / 7 | 4 / 2 |
| IND / non-IND | 14 / 4 (d05, d08, d12, d15) | 4 / 2 (h02, h06) |
| layouts florence / nih / flat | 6 / 7 / 5 | 2 / 2 / 2 |
| expected findings | 83 (P0 14, P1 30, P2 29, P3 10) | 39 (P0 4, P1 16, P2 15, P3 4) |
| checks that fire | 59 of 59 | 36 of 59 |
| defect binders with a start-up-record defect | 7 of 16 | 5 of 5 |
| binders with traps | 18 | 6 |

Failure families in dev: IRB approval, expiry and version chain (d05, d06, d12, d13, d14, d15, d16, d18), IRB roster (d06, d07, d08), Form 1572 content and signature (d04, d06, d11, d13, d14, d16, d17, d18), credentials and sponsor rules (d03, d05, d06, d09, d10, d11, d13, d16, d18), delegation and training timing (d05, d06, d10, d11, d12, d14, d17), equipment (d03, d06, d07, d10, d13, d17), labs (d03, d07, d12, d15, d17, d18), agreements and study materials (d03, d05, d07, d08, d09), system training (d04, d07, d08, d09), missing core documents (d16, d17, d18).

## Benign traps and T-xx

Traps come from `synth/defects.py`. Where a research trap exists ([sponsor-and-practice-v1](../research/sponsor-and-practice-v1.md), [activation-failure-modes-v2](../research/activation-failure-modes-v2.md)), it is named:

| trap | T-xx | dev | holdout |
| --- | --- | --- | --- |
| `omb_expired_1572` | T-02 (1572 past its OMB date) | d01 | h01 |
| `poc_lab` | T-06 (waived point-of-care tests) | d01, d03, d04, d05, d07, d16 | h01, h06 |
| `gcp_r2_course` | T-10 (E6(R2) course) | d01, d06, d17 | h01 |
| `sponsor_lenient_cv` | T-11 / T-20 (CV age under sponsor policy) | d01, d17 | h05 |
| `name_variants`, `staff_name_variants` | T-18, P-07 (nicknames, credentials, suffixes) | 14 binders | 4 binders |
| `trained_on_approval_day` | edge of T-03 (training on the approval day is fine) | d02, d14 | h06 |
| `delegation_pending` (a P3 defect, not a trap) | T-13 (DOA entry awaiting initials a few days) | d10 | none |
| `departed_staff`, `unlisted_staff_documents`, `misleading_1572_filename`, `unsigned_1572_copy`, `lab_alias`, `superseded_normal_ranges`, `conditional_before_final`, `irb_other_site_letter`, `gcp_without_expiry`, `cta_draft_copy`, `roster_superseded` | project traps, no T-xx | | |

Every trap type appears in at least one binder. T-01, T-04, T-05, T-07 to T-09, T-12, T-14 to T-17, T-19 and T-21 onward are not generated (they need new world features: notes to file, reliance, translated consents, mixed date formats).

## Coverage

Every one of the 59 checks fires in at least one dev binder. Holdout covers 36 checks. It does not cover: `irb.approval_missing`, `irb.site_mismatch`, `form1572.missing`, `form1572.unsigned`, `form1572.signer_mismatch`, `form1572.protocol_mismatch`, `cv.missing`, `license.missing`, `license.expired`, `delegation.pi_authorization_missing`, `protocol.missing`, `delegation.log_missing`, `lab.certificate_missing`, `lab.certificate_type_insufficient`, `training.protocol_version_outdated`, `identity.staff_name_mismatch`, `training.before_irb_approval`, `form1572.irb_mismatch`, `training.gcp_expiring_soon`, `delegation.pi_authorization_pending`, `document.version_missing`, `lab.certificate_expiring_soon`, `equipment.calibration_due_soon`.

Holdout reuses dev defect families on different worlds, targets and layouts. Three defects appear only in holdout: `form1572_former_pi` (h05), `gcp_expired` (h02) and `stale_cv` (h02); their checks (`pi.identity_mismatch`, `training.gcp_expired`, `cv.stale`) also fire in dev through other defects.

Gaps:
- 41 of the 59 checks fire in exactly one dev binder, so a per-check recall in dev rests on one instance.
- Seven defects are used by no binder: `irb_ack_only`, `irb_old_protocol`, `consent_amendment_not_approved`, `drop_protocol_sig`, `drop_financial_disclosure`, `drop_protocol_training`, `form1572_drop_subi`. Their checks fire through other defects (for example `amendment_pending` drops the signature page, `staff_turnover` and `pi_change` miss a disclosure), but the receipt-is-not-an-approval and amendment-omits-the-consent variants are no longer tested.
- No open-label study, no local IRB, no reliance agreement, no mixed date formats inside a binder (G-02, G-14).

### Coverage matrix, dev (expected findings per check and binder)

| tier | check | d01 | d02 | d03 | d04 | d05 | d06 | d07 | d08 | d09 | d10 | d11 | d12 | d13 | d14 | d15 | d16 | d17 | d18 | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | `irb.approval_missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  | 1 |
| P0 | `irb.protocol_version_not_approved` |  |  |  |  |  | 1 |  |  |  |  |  | 1 |  |  | 1 |  |  |  | 3 |
| P0 | `irb.approval_expired` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 | 1 |
| P0 | `irb.site_mismatch` |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  | 1 |
| P0 | `irb.consent_version_not_approved` |  |  |  |  | 1 | 1 |  |  |  |  |  | 1 |  |  | 1 |  |  |  | 4 |
| P0 | `form1572.missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  | 1 |
| P0 | `form1572.unsigned` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  | 1 |
| P0 | `form1572.signer_mismatch` |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  | 1 |
| P0 | `form1572.protocol_mismatch` |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  | 1 |
| P1 | `cv.missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 | 1 |
| P1 | `license.missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  | 1 |
| P1 | `license.state_mismatch` |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |
| P1 | `license.expired` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 | 1 |
| P1 | `financial_disclosure.missing` |  |  |  | 1 |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  | 2 |
| P1 | `training.gcp_missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  | 1 |
| P1 | `training.protocol_missing` |  |  |  |  |  |  |  |  |  |  |  |  | 1 | 1 |  |  |  |  | 2 |
| P1 | `delegation.pi_authorization_missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  | 1 |
| P1 | `delegation.authorized_after_start` |  |  |  |  | 1 |  |  |  |  |  | 1 |  | 1 |  |  |  |  |  | 3 |
| P1 | `delegation.task_outside_role` |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  | 1 |
| P1 | `form1572.subinvestigator_not_listed` |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  | 1 |
| P1 | `protocol.missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 | 1 |
| P1 | `protocol.signature_missing` |  |  |  |  |  | 1 |  |  |  |  |  | 1 |  |  |  |  |  |  | 2 |
| P1 | `pi.identity_mismatch` |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |
| P1 | `form1572.lab_not_listed` |  |  |  |  |  | 1 |  |  |  |  | 1 |  |  |  |  |  |  |  | 2 |
| P1 | `delegation.log_missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 | 1 |
| P1 | `lab.certificate_missing` |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  | 1 |
| P1 | `lab.certificate_expired` |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  | 1 |
| P1 | `lab.certificate_type_insufficient` |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |
| P1 | `irb.composition_invalid` |  |  |  |  |  | 1 | 1 | 1 |  |  |  |  |  |  |  |  |  |  | 3 |
| P1 | `agreement.cta_missing` |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  | 1 |
| P1 | `agreement.cta_not_executed` |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  | 1 |
| P2 | `training.gcp_expired` |  |  |  |  |  | 1 |  |  |  | 1 |  |  |  |  |  |  |  |  | 2 |
| P2 | `training.protocol_version_outdated` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  | 1 |
| P2 | `training.after_delegation_start` |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  | 1 |
| P2 | `identity.staff_name_mismatch` |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  | 1 |
| P2 | `training.before_irb_approval` |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  | 1 |
| P2 | `form1572.irb_mismatch` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 | 1 |
| P2 | `ib.missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  | 1 |
| P2 | `lab.normal_ranges_missing` |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  | 1 |  |  |  | 2 |
| P2 | `lab.normal_ranges_incomplete` |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |
| P2 | `lab.identity_mismatch` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 | 1 |
| P2 | `lab.normal_ranges_wrong_lab` |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  | 1 |
| P2 | `equipment.calibration_missing` |  |  | 1 |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  | 2 |
| P2 | `equipment.calibration_overdue` |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  | 1 |
| P2 | `equipment.id_mismatch` |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  | 1 |  | 2 |
| P2 | `advertisement.not_irb_approved` |  |  | 1 |  | 1 |  |  |  | 1 |  |  |  |  |  |  |  |  |  | 3 |
| P2 | `ip_label.caution_statement_missing` |  |  | 1 |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  | 2 |
| P2 | `blinding.emergency_procedure_missing` |  |  |  |  |  |  |  | 1 | 1 |  |  |  |  |  |  |  |  |  | 2 |
| P2 | `training.system_missing` |  |  |  | 1 |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  | 2 |
| P2 | `training.system_after_access` |  |  |  |  |  |  | 1 |  | 1 |  |  |  |  |  |  |  |  |  | 2 |
| P3 | `cv.unsigned` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  | 1 |
| P3 | `cv.stale` |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |
| P3 | `license.expiring_soon` |  |  |  |  |  |  |  |  | 1 |  | 1 |  |  |  |  |  |  |  | 2 |
| P3 | `training.gcp_expiring_soon` |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  | 1 |
| P3 | `delegation.pi_authorization_pending` |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  | 1 |
| P3 | `irb.approval_expiring_soon` |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  | 1 |
| P3 | `document.version_missing` |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  | 1 |
| P3 | `lab.certificate_expiring_soon` |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  | 1 |
| P3 | `equipment.calibration_due_soon` |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  | 1 |
| | **P0 total** |  |  |  |  | 1 | 2 |  |  |  |  |  | 2 |  | 2 | 3 | 2 | 1 | 1 | 14 |
| | **P1 total** |  |  | 1 | 2 | 2 | 3 | 3 | 2 |  |  | 2 | 3 | 4 | 1 |  | 2 | 1 | 4 | 30 |
| | **P2 total** |  |  | 4 | 1 | 1 | 2 | 2 | 2 | 4 | 1 | 1 | 1 | 1 | 2 | 2 |  | 3 | 2 | 29 |
| | **P3 total** |  |  | 1 |  |  |  |  |  | 1 | 2 | 1 |  | 2 |  | 1 | 1 | 1 |  | 10 |
| | **all** | 0 | 0 | 6 | 3 | 4 | 7 | 5 | 4 | 5 | 3 | 4 | 6 | 7 | 5 | 6 | 5 | 6 | 7 | 83 |

### Coverage matrix, holdout

| tier | check | h01 | h02 | h03 | h04 | h05 | h06 | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | `irb.approval_missing` |  |  |  |  |  |  | **0** |
| P0 | `irb.protocol_version_not_approved` |  |  | 1 |  |  |  | 1 |
| P0 | `irb.approval_expired` |  |  |  | 1 |  |  | 1 |
| P0 | `irb.site_mismatch` |  |  |  |  |  |  | **0** |
| P0 | `irb.consent_version_not_approved` |  | 1 | 1 |  |  |  | 2 |
| P0 | `form1572.missing` |  |  |  |  |  |  | **0** |
| P0 | `form1572.unsigned` |  |  |  |  |  |  | **0** |
| P0 | `form1572.signer_mismatch` |  |  |  |  |  |  | **0** |
| P0 | `form1572.protocol_mismatch` |  |  |  |  |  |  | **0** |
| P1 | `cv.missing` |  |  |  |  |  |  | **0** |
| P1 | `license.missing` |  |  |  |  |  |  | **0** |
| P1 | `license.state_mismatch` |  | 1 |  |  |  |  | 1 |
| P1 | `license.expired` |  |  |  |  |  |  | **0** |
| P1 | `financial_disclosure.missing` |  |  |  | 1 |  |  | 1 |
| P1 | `training.gcp_missing` |  |  | 1 |  |  |  | 1 |
| P1 | `training.protocol_missing` |  |  |  | 1 |  |  | 1 |
| P1 | `delegation.pi_authorization_missing` |  |  |  |  |  |  | **0** |
| P1 | `delegation.authorized_after_start` |  |  |  | 1 |  | 1 | 2 |
| P1 | `delegation.task_outside_role` |  |  |  |  | 1 |  | 1 |
| P1 | `form1572.subinvestigator_not_listed` |  |  |  | 1 |  |  | 1 |
| P1 | `protocol.missing` |  |  |  |  |  |  | **0** |
| P1 | `protocol.signature_missing` |  |  | 1 |  |  |  | 1 |
| P1 | `pi.identity_mismatch` |  |  |  |  | 1 |  | 1 |
| P1 | `form1572.lab_not_listed` |  |  | 1 |  |  |  | 1 |
| P1 | `delegation.log_missing` |  |  |  |  |  |  | **0** |
| P1 | `lab.certificate_missing` |  |  |  |  |  |  | **0** |
| P1 | `lab.certificate_expired` |  |  |  |  | 1 |  | 1 |
| P1 | `lab.certificate_type_insufficient` |  |  |  |  |  |  | **0** |
| P1 | `irb.composition_invalid` |  |  | 1 |  |  | 1 | 2 |
| P1 | `agreement.cta_missing` |  | 1 |  |  |  |  | 1 |
| P1 | `agreement.cta_not_executed` |  |  |  | 1 |  |  | 1 |
| P2 | `training.gcp_expired` |  | 1 |  |  |  |  | 1 |
| P2 | `training.protocol_version_outdated` |  |  |  |  |  |  | **0** |
| P2 | `training.after_delegation_start` |  |  |  |  |  | 1 | 1 |
| P2 | `identity.staff_name_mismatch` |  |  |  |  |  |  | **0** |
| P2 | `training.before_irb_approval` |  |  |  |  |  |  | **0** |
| P2 | `form1572.irb_mismatch` |  |  |  |  |  |  | **0** |
| P2 | `ib.missing` |  |  |  |  | 1 |  | 1 |
| P2 | `lab.normal_ranges_missing` |  |  |  |  |  | 1 | 1 |
| P2 | `lab.normal_ranges_incomplete` |  | 1 |  |  |  |  | 1 |
| P2 | `lab.identity_mismatch` |  |  |  |  | 1 |  | 1 |
| P2 | `lab.normal_ranges_wrong_lab` |  |  |  |  |  | 1 | 1 |
| P2 | `equipment.calibration_missing` |  |  |  | 1 |  |  | 1 |
| P2 | `equipment.calibration_overdue` |  |  |  |  |  | 1 | 1 |
| P2 | `equipment.id_mismatch` |  |  | 1 |  |  |  | 1 |
| P2 | `advertisement.not_irb_approved` |  |  |  |  | 1 |  | 1 |
| P2 | `ip_label.caution_statement_missing` |  |  |  | 1 |  |  | 1 |
| P2 | `blinding.emergency_procedure_missing` |  |  | 1 |  |  |  | 1 |
| P2 | `training.system_missing` |  |  |  |  | 1 |  | 1 |
| P2 | `training.system_after_access` |  | 1 |  |  |  |  | 1 |
| P3 | `cv.unsigned` |  |  | 1 |  |  |  | 1 |
| P3 | `cv.stale` |  | 1 |  |  |  |  | 1 |
| P3 | `license.expiring_soon` |  |  |  | 1 |  |  | 1 |
| P3 | `training.gcp_expiring_soon` |  |  |  |  |  |  | **0** |
| P3 | `delegation.pi_authorization_pending` |  |  |  |  |  |  | **0** |
| P3 | `irb.approval_expiring_soon` |  |  |  |  |  | 1 | 1 |
| P3 | `document.version_missing` |  |  |  |  |  |  | **0** |
| P3 | `lab.certificate_expiring_soon` |  |  |  |  |  |  | **0** |
| P3 | `equipment.calibration_due_soon` |  |  |  |  |  |  | **0** |
| | **P0 total** |  | 1 | 2 | 1 |  |  | 4 |
| | **P1 total** |  | 2 | 4 | 5 | 3 | 2 | 16 |
| | **P2 total** |  | 3 | 2 | 2 | 4 | 4 | 15 |
| | **P3 total** |  | 1 | 1 | 1 |  | 1 | 4 |
| | **all** | 0 | 7 | 9 | 9 | 7 | 7 | 39 |

## Old to new ids

Old ids are retired rather than reused, so a run on an old id can never be joined to a different binder. The dashboard labels such runs legacy.

| new | old | change |
| --- | --- | --- |
| d01 | f02 | none beyond records (already on) |
| d02 | dev-02 | records on; trap `trained_on_approval_day:nurse` added |
| d03 | f01 | none |
| d04 | f03 | none |
| d05 | f04 | none |
| d06 | f05 | none |
| d07 | dev-17 | defect `drop_lab_certificates:local_lab` added |
| d08 | dev-18 | none |
| d09 | dev-19 | none |
| d10 | hard-02 | records on; defect `delegation_pending:lab_technician` added |
| d11 | hard-03 | records on |
| d12 | hard-04 | records on |
| d13 | hard-05 | records on |
| d14 | hard-06 | records on |
| d15 | hard-07 | records on |
| d16 | dev-13 (world 113) | reworked: `unsign_1572` added, traps added |
| d17 | dev-14 (world 114) | reworked: training, lab certificate and authorization defects added |
| d18 | dev-15 (world 115) | reworked: new defect mix around a portal-filed binder, including the new `drop_protocol` |
| h01 | hold-01 | records on; traps T-02, T-06, T-10 and a CTA draft added |
| h02 | hold-02 | reworked: now non-IND with seven defects (was a plain clean binder) |
| h03 | hold-03 | records on; four defects added |
| h04 | hold-04 | records on; three defects added |
| h05 | hold-05 | records on; four defects added |
| h06 | new (world 206) | non-IND |
| retired | dev-01, dev-16, hard-01 | clean binders; d01 and d02 keep the clean role |
| retired | dev-03 to dev-12 | single-family, mostly easy binders; their defects live on in d05 to d18 (see the binder table) |

## Answer-key isolation

- **Keys apart from PDFs.** `data/<split>/<id>/` holds only `binder/`. `oracle.synth.leaks.stray_files` fails on any other file there.
- **Every auditor runs on a fresh PDF-only copy outside the repo.** `oracle.isolation.auditor_workspace` copies a binder's PDFs into a new temp folder and refuses a folder inside the checkout. The agent harness isolates each session itself (Claude CLI cwd and the MCP server's `--root`, and the PydanticAI loop's tools); before, `harness.run_claude` ran with `cwd=binder.root`, which was the repo folder whenever a caller passed one. Calibrate's Claude and Codex baselines use the same helper; calibrate's agent arm now hands the repo folder to the harness, which copies it. `tests/test_isolation.py` asserts that each path's working directory holds exactly the binder's PDFs and lies outside the repo.
- **Neutral PDF metadata.** Title is the file name, author, creator and keywords are empty, and the subject is `Synthetic record; not a real document` (it said "generated for evaluation" before).
- **Leak scan.** `python -m oracle.synth.leaks` checks every PDF's document info and XMP metadata, its path, page text, invisible (white) or tiny text, annotations, links and embedded files for defect and trap names, check ids, binder ids, `seed`, `trap`, `clean`, `holdout`, `ground truth`, `answer key` and six-word phrases from the scenario notes. `tests/test_leaks.py` fails on any hit and proves the scanner catches planted leaks. On the old dev and hard PDFs it found one leak class: the subject line "Synthetic document generated for evaluation; not a real record" on all 2,037 files. No PDF had XMP metadata, annotations, links, embedded files, hidden text, or any defect, check, binder or scenario text. The current 1,901 PDFs are clean.

## Validation on dev

Two rounds of Haiku auditor sessions (`claude:claude-haiku-5-5`, agent harness, isolated temp folder), graded by Sonnet (`claude:claude-sonnet-5-5`) with `--review-extras`. Each unmatched finding was read as either a generator flaw or a model error. Run folders are `runs/v5-records-haiku` and `runs/v5-records-haiku-2`; `runs/` is git-ignored.

| Round | Binders | Data | Score | F1 | Found | False positives |
|---|---|---|---|---|---|---|
| 1 | d01 (clean), d07, d08 | before the fixes | 0.643 | 0.40 | 6/9 | 15 |
| 2 | d01 (clean), d07 | after the first round of fixes (a2876d5) | 0.500 | 0.27 | 3/5 | 14 |

Haiku missed the d07 CTA and roster findings in round 2, and the d08 unaffiliated roster member and unblinding procedure in round 1. These are model misses: truth replay shows each one is present in the documents.

**Generator flaws fixed in round 1 (a2876d5):**
- Departed staff now keep their GCP certificate. The old `departed_staff` behaviour, dropping it, drew a finding against the departed pharmacist in d01 and d07.
- The initial IRB letter now lists the participant instructions and the advertisement it stamped. `advertisement_unapproved` became a world defect (`RecordsPlan.ad_submitted`).
- The CV person lookup now survives name variants. Before, a license was dated before the MD.
- Career histories run in order. A hospitalist post before residency is gone.
- The sample CRF's forms and visits come from the protocol schedule (`longform.schedule`).
- The consent's "What is new" text no longer claims visit changes.
- The IP shipment record confirms IRT receipt, which the pharmacy manual requires.
- The site selection report names the local lab.
- The corpus filter drops "Phase I", sponsor-assessed causality and "special part of this form".

**Generator flaws fixed in round 2 (0925c0d):**
- The symptom questionnaire is dated with the other participant materials and listed in the initial approval.
- Log initials carry the middle initial. Before, "CE" (Carrie Edwards) read as Colin E. George.
- Consecutive temperature readings never repeat.

**Model errors (no change made):**
- Traps taken as findings: the OMB-expired 1572, the archived former staff member, the conditional approval before the final one, the CTA draft copy and the superseded documents.
- Requirements nothing in the binder imposes: sub-investigator protocol signature pages, CVs older than the 1572, financial disclosures re-signed at the SIV, an ICH label on a GCP certificate, and system training for staff who do not use the EDC.
- Misreadings: weekend gaps in the temperature logs, which the log itself explains; the point-of-care pregnancy test; and the IND exemption.
- A disagreement: license verification for RNs. Sonnet graded it `valid_unlabeled`. The checks require licenses for investigators only (AGENTS.md: no universal requirement without a cited source), so it stays unlabelled.

**Spend (metered, from `cost_usd` in each session and judge file):**

| Round | Auditor (Haiku) | Judge (Sonnet) | Total |
|---|---|---|---|
| 1 | $1.0172 | $0.9511 | $1.9683 |
| 2 | $0.7958 | $0.6550 | $1.4508 |
| **Total** | **$1.8130** | **$1.6061** | **$3.4191** of the $4.00 cap |

No Codex or Terra calls were made, and nothing was run on holdout.

**Known and not fixed:** in every world the site selection visit (and the CDA) comes after the IRB's initial approval, which names this site's investigator. The dates come from the legacy world's correspondence stream, so moving them shifts every binder. No auditor flagged it.

## Freeze

`python -m oracle.synth.freeze write data v1` records `data/freeze.json`: the dataset name, the freeze date and a sha256 of every file under `data/holdout` and `data/keys` (517 files). `tests/test_freeze.py` fails on any added, removed or changed file. Calibrate stamps each run's manifest with the dataset name and a fingerprint of the manifest, so a run says which edition of v1 it was graded on.

Before the freeze the site selection visit, CDA, welcome letter, budget and agreements moved before the IRB's initial approval (the CDA is now drawn 60 to 120 days before it, not before the SIV), and `clean_world_violations` rejects a site selected after its IRB approval. Truth replay, the leak scan and determinism passed after the change. The Haiku spot check was not rerun: only start-up dates moved.

**Editing v1.** v1 stays the benchmark. A defect found later is fixed in v1: regenerate, rerun the gates, `freeze write data v1`, commit, and rerun the evals the change affects (ask before any large run). Runs on the earlier edition then show a different fingerprint.

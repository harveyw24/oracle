# Benchmark dataset v2

Built 2026-12-13 on branch `dataset-v2` (from `harder-binders`). v1 scored too easy: on v1 holdout the Oracle agents scored 0.95-0.99 and native Haiku 0.87 on the old recall score (0.634 on the F2 score). v2 aims for native Haiku near 0.5-0.6 F2 and agent v3 well below 0.9, while every expected finding stays check-backed and replays exactly.

v2 lives beside v1, not in place of it:

```
data/v2/<split>/<id>/binder/          the PDFs an auditor sees
data/v2/keys/<split>/<id>/truth.json  spec, dates, expected findings, true facts
data/v2/freeze.json                   sha256 of every v2 holdout file and key (dataset "v2")
```

Ids are new (dev `e01`-`e18`, holdout `g01`-`g06`), so no v1 run can be graded against a v2 key. Specs live in `src/oracle/synth/v2.py`. Regenerate with `uv run python -m oracle.synth.v2` (deterministic), replay with `uv run oracle eval --data data/v2 --split dev` (and `--system graph`, `--split holdout`), and point calibrate at it with `--data data/v2`.

## What makes v2 harder

1. **Larger teams** (`staffing="large"`): 5-7 more staff (4-5 sub-investigators, 3 coordinators, 4-6 nurses, 2 pharmacists, 2-3 technicians), so 15-20 people on the delegation log and 50-60 staff documents to cross-check.
2. **History in the logs**: investigators carry version 1.0 training from the investigator meeting as well as 2.0; up to three staff join after the initiation visit with their own delegation, authorization and training dates.
3. **Longer documents** (`long_documents=True`): protocols add six appendices of realistic boilerplate (investigator obligations, records, monitoring, data protection, AE definitions, deviations) and a seven-row amendment summary; physician CVs run 3 pages with 8-18 trials, 10-24 publications, presentations and service.
4. **More issues per binder**: 7-13 expected findings per defect binder (v1: 3-9). Dev holds 165 expected findings (v1: 83), holdout 53 (v1: 39).
5. **Issues on buried staff**: defects target the third nurse or fourth sub-investigator (`nurse3`, `subi3`), not just the first of each role.
6. **More look-alikes (false-positive tests)**: three new traps where a superseded record sits beside the current one: an expired GCP certificate beside its renewal (`gcp_renewed`), an older CV beside the current one (`cv_superseded`) and last year's calibration certificate (`calibration_prior`). Every v1 trap is reused, 3-15 per binder.
7. **Scanned records**: five paper records per binder (chosen by seed among the 1572, financial disclosures, signature pages, lab and calibration certificates and GCP certificates) are filed as grayscale page images with no text layer (`synth/scan.py`). Text extraction returns nothing; an auditor must look at the page.
8. **A fourth layout**: `tmf`, TMF-style zone folders with a folder per person.
9. **Combined subtleties**: edge dates (expiry on activation day, authorization six days late, training on the approval day), conditional applicability (six non-IND binders where IND documents must not be asked for), sponsor overrides, cascades (`pi_change`, `staff_turnover`) and cross-document joins (1572 against labs, sub-investigators and IRB), several per binder.
10. Five defects unused in v1 dev return: `irb_ack_only`, `drop_protocol_sig`, `drop_financial_disclosure`, `drop_protocol_training`, `form1572_drop_subi`.

Bundled v1 fixes on this branch: the protocol pregnancy-test text fix (84f6b99), the F2 score (cherry-picked 05f1dbd). No new requirement or check was added: no verified source in `docs/research/verified/` yet supports device, pediatric or oncology-specific requirements, so new study types are left open.

## Stats

| | dev | holdout |
| --- | --- | --- |
| binders | 18 | 6 |
| clean | 1 (e01) | 1 (g01) |
| IND / non-IND | 14 / 4 | 4 / 2 |
| staffing large / standard | 15 / 3 | 5 / 1 |
| layouts florence / nih / tmf / flat | 5 / 5 / 5 / 3 | 1 / 2 / 2 / 1 |
| PDFs (per binder) | 1668 (72-105) | 570 (77-105) |
| pages | 2397 | 832 |
| expected findings | 165 (P0 16, P1 74, P2 55, P3 20) | 53 (P0 4, P1 25, P2 19, P3 5) |
| expected per defect binder | 7-13, mean 9.7 | 9-13, mean 10.6 |
| checks that fire | 59 of 59 | 40 of 59 |

v1 for comparison: about 80 PDFs, 115 pages and 150k characters per binder; v2 averages about 93 PDFs, 135 pages and 185k characters.

## Binders

| id | study | staffing | layout | world | PDFs | pages | expected | defects | traps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e01 | IND | large | florence | 701 | 104 | 147 | 0 | none (clean) | `gcp_renewed:nurse2`, `cv_superseded:subi2`, `calibration_prior:asset0`, `omb_expired_1572`, `sponsor_lenient_cv:subi`, `name_variants:pi`, `staff_name_variants:coordinator2`, `departed_staff:pharmacist`, `unsigned_1572_copy`, `conditional_before_final`, `superseded_normal_ranges:central_lab`, `gcp_without_expiry:nurse3`, `poc_lab`, `roster_superseded`, `trained_on_approval_day:lab_technician` |
| e02 | non-IND | large | tmf | 702 | 90 | 130 | 8 | `consent_unapproved`, `delegation_authorized_late:nurse3`, `license_wrong_state:subi2`, `advertisement_unapproved`, `drop_gcp:coordinator3`, `calibration_overdue:asset1`, `drop_normal_ranges:local_lab`, `unsign_cv:subi3` | `poc_lab`, `name_variants:pi`, `gcp_renewed:nurse`, `cta_draft_copy`, `calibration_prior:asset0` |
| e03 | IND | large | nih | 703 | 99 | 142 | 11 | `drop_calibration:bp_monitor`, `ranges_missing_analyte:central_lab`, `lab_certificate_type_insufficient:local_lab`, `sponsor_stricter_cv:subi2`, `advertisement_revised`, `label_without_caution`, `form1572_drop_subi:subi3`, `training_after_delegation:nurse4`, `gcp_expiring:coordinator2`, `drop_system_training:pharmacist2`, `task_outside_role:nurse2` | `poc_lab`, `gcp_renewed:nurse`, `cv_superseded:subi`, `departed_staff:lab_technician` |
| e04 | IND | large | flat | 750 | 105 | 145 | 8 | `pi_change`, `drop_system_training:pi`, `license_expired:subi3`, `training_old_version:nurse3`, `system_access_before_training:coordinator2`, `cta_unsigned`, `drop_gcp:lab_technician2` | `unlisted_staff_documents`, `staff_name_variants:coordinator`, `departed_staff:coordinator3`, `poc_lab`, `gcp_renewed:subi2`, `calibration_prior:asset1` |
| e05 | IND | large | nih | 725 | 101 | 144 | 11 | `irb_ack_only`, `form1572_drop_lab:central_lab`, `drop_financial_disclosure:subi2`, `unsign_cv:subi`, `gcp_implicit_expired:nurse2`, `drop_protocol_training:pharmacist2`, `calibration_due_soon:asset0`, `roster_no_nonscientist`, `lab_certificate_expiring:local_lab`, `delegation_pending:lab_technician2` | `name_variants:subi3`, `gcp_renewed:coordinator`, `superseded_normal_ranges:local_lab`, `unsigned_1572_copy`, `cv_superseded:subi2` |
| e06 | IND | large | tmf | 736 | 100 | 157 | 10 | `sponsor_stricter_gcp:nurse`, `amendment_pending`, `calibration_overdue:asset0`, `form1572_drop_lab:central_lab`, `roster_no_nonscientist`, `drop_cv:subi3`, `license_expiring:subi2`, `drop_system_training:coordinator3` | `gcp_r2_course:coordinator`, `unlisted_staff_documents`, `superseded_normal_ranges:central_lab`, `gcp_renewed:nurse3`, `calibration_prior:asset1` |
| e07 | IND | large | florence | 707 | 96 | 134 | 9 | `roster_too_few_members`, `drop_cta`, `system_access_before_training:coordinator`, `drop_calibration:asset1`, `drop_lab_certificates:local_lab`, `drop_license:subi2`, `drop_cv:subi3`, `drop_unblinding_procedure`, `drop_gcp:nurse4` | `poc_lab`, `departed_staff:pharmacist`, `gcp_renewed:nurse`, `cv_superseded:pi`, `irb_other_site_letter` |
| e08 | non-IND | large | nih | 708 | 84 | 119 | 10 | `roster_no_unaffiliated`, `cta_unsigned`, `drop_system_training:pharmacist`, `drop_unblinding_procedure`, `training_after_delegation:nurse2`, `gcp_expired:coordinator3`, `license_expiring:subi3`, `stale_cv:subi2`, `lab_certificate_expired:central_lab`, `drop_protocol_training:lab_technician2` | `name_variants:pi`, `gcp_without_expiry:coordinator`, `gcp_renewed:nurse3`, `calibration_prior:asset0` |
| e09 | IND | large | tmf | 709 | 99 | 143 | 8 | `advertisement_unapproved`, `label_without_caution`, `drop_unblinding_procedure`, `system_access_before_training:pi`, `license_expires_on_activation:subi`, `delegation_authorized_late:nurse4`, `gcp_expiring:pharmacist2`, `drop_normal_ranges:central_lab` | `roster_superseded`, `unlisted_staff_documents`, `trained_on_approval_day:nurse`, `cv_superseded:subi2`, `gcp_renewed:coordinator2`, `staff_name_variants:nurse2` |
| e10 | IND | large | florence | 710 | 95 | 133 | 7 | `calibration_due_soon:asset1`, `gcp_implicit_expired:coordinator`, `delegation_pending:lab_technician`, `irb_expiring`, `task_outside_role:nurse3`, `unsign_cv:subi2`, `drop_financial_disclosure:subi3` | `name_variants:pi`, `lab_alias:local_lab`, `departed_staff:pharmacist`, `unsigned_1572_copy`, `gcp_renewed:nurse2`, `calibration_prior:asset0` |
| e11 | IND | large | nih | 711 | 96 | 135 | 8 | `delegation_authorized_late:subi`, `license_expires_on_activation:pi`, `training_after_delegation:nurse`, `form1572_drop_lab:central_lab`, `calibration_due_soon:asset0`, `lab_certificate_expiring:local_lab`, `gcp_expiring:nurse3`, `training_before_amendment_approval:coordinator2` | `gcp_without_expiry:coordinator`, `misleading_1572_filename`, `unlisted_staff_documents`, `name_variants:subi2`, `gcp_renewed:pharmacist`, `trained_on_approval_day:nurse2` |
| e12 | non-IND | standard | flat | 712 | 72 | 125 | 10 | `amendment_pending`, `lab_certificate_expired:central_lab`, `drop_normal_ranges:local_lab`, `task_outside_role:nurse`, `drop_gcp:nurse2`, `drop_license:subi2`, `system_access_before_training:coordinator2`, `drop_calibration:asset2` | `name_variants:pi`, `departed_staff:pharmacist`, `gcp_without_expiry:coordinator`, `cv_superseded:subi` |
| e13 | IND | large | florence | 713 | 99 | 137 | 10 | `staff_turnover`, `irb_expiring`, `calibration_wrong_asset:asset2`, `gcp_expiring:pharmacist`, `license_expired:subi2`, `system_access_before_training:coordinator2`, `advertisement_revised` | `lab_alias:local_lab`, `unsigned_1572_copy`, `departed_staff:coordinator`, `name_variants:pi`, `gcp_renewed:nurse`, `calibration_prior:asset0` |
| e14 | IND | large | tmf | 714 | 90 | 130 | 11 | `form1572_signed_by_other:coordinator`, `form1572_wrong_protocol`, `training_before_amendment_approval:nurse`, `staff_name_mismatch:pharmacist`, `drop_financial_disclosure:subi3`, `stale_cv:subi2`, `gcp_expired:lab_technician2`, `ranges_missing_analyte:central_lab`, `drop_cta`, `drop_system_training:pharmacist2` | `name_variants:pi`, `staff_name_variants:coordinator2`, `conditional_before_final`, `irb_other_site_letter`, `trained_on_approval_day:lab_technician`, `gcp_renewed:nurse3` |
| e15 | non-IND | large | nih | 715 | 87 | 125 | 11 | `irb_wrong_site`, `irb_conditional_amendment`, `ranges_wrong_lab:central_lab`, `drop_version_date:consent`, `license_wrong_state:subi3`, `drop_gcp:coordinator2`, `calibration_overdue:asset2`, `roster_too_few_members`, `delegation_authorized_late:pharmacist2` | `name_variants:subi`, `staff_name_variants:nurse`, `departed_staff:pharmacist`, `gcp_without_expiry:coordinator`, `superseded_normal_ranges:local_lab`, `cv_superseded:subi2` |
| e16 | IND | standard | flat | 716 | 74 | 109 | 12 | `drop_irb_approval`, `unsign_1572`, `drop_license:subi`, `unsign_cv:subi2`, `drop_gcp:lab_technician`, `drop_gcp:nurse3`, `drop_financial_disclosure:subi2`, `drop_protocol_training:coordinator2`, `drop_unblinding_procedure`, `label_without_caution`, `cta_unsigned`, `drop_lab_certificates:central_lab` | `poc_lab`, `staff_name_variants:coordinator`, `unsigned_1572_copy`, `gcp_renewed:nurse` |
| e17 | IND | large | florence | 717 | 98 | 138 | 13 | `drop_1572`, `drop_ib`, `calibration_wrong_asset:asset0`, `training_old_version:nurse`, `lab_certificate_expiring:local_lab`, `delegation_unauthorized:coordinator`, `drop_protocol_sig`, `license_expiring:subi2`, `gcp_implicit_expired:nurse4`, `roster_no_unaffiliated`, `advertisement_unapproved`, `drop_system_training:coordinator2`, `drop_financial_disclosure:subi3` | `gcp_r2_course:pharmacist`, `sponsor_lenient_cv:pi`, `gcp_renewed:nurse2`, `calibration_prior:asset1` |
| e18 | IND | standard | tmf | 728 | 79 | 94 | 8 | `drop_delegation_log`, `drop_protocol`, `form1572_wrong_irb`, `irb_continuing_review_missing`, `license_expired:pi`, `drop_cv:subi`, `lab_certificate_other_address:central_lab`, `unsign_cv:subi2` | `staff_name_variants:coordinator`, `cta_draft_copy`, `cv_superseded:pi` |
| g01 | IND | large | nih | 801 | 105 | 145 | 0 | none (clean) | `name_variants:subi`, `lab_alias:local_lab`, `unsigned_1572_copy`, `omb_expired_1572`, `gcp_r2_course:nurse`, `poc_lab`, `cta_draft_copy`, `gcp_renewed:coordinator2`, `cv_superseded:subi3`, `calibration_prior:asset1`, `departed_staff:nurse3`, `gcp_without_expiry:lab_technician`, `trained_on_approval_day:nurse2` |
| g02 | non-IND | large | flat | 802 | 90 | 130 | 9 | `consent_unapproved`, `gcp_expired:coordinator`, `ranges_missing_analyte:central_lab`, `drop_cta`, `system_access_before_training:coordinator2`, `stale_cv:pi`, `license_wrong_state:subi`, `training_after_delegation:nurse3`, `drop_license:subi3` | `departed_staff:pharmacist`, `staff_name_variants:nurse`, `gcp_without_expiry:lab_technician`, `gcp_renewed:nurse2`, `calibration_prior:asset0` |
| g03 | IND | large | tmf | 803 | 97 | 157 | 13 | `amendment_pending`, `drop_gcp:pharmacist`, `calibration_wrong_asset:asset1`, `roster_no_unaffiliated`, `drop_unblinding_procedure`, `unsign_cv:subi`, `form1572_drop_lab:central_lab`, `form1572_drop_subi:subi3`, `license_expiring:subi2`, `drop_system_training:coordinator2`, `lab_certificate_expiring:local_lab` | `departed_staff:coordinator`, `superseded_normal_ranges:central_lab`, `name_variants:pi`, `gcp_renewed:nurse`, `cv_superseded:subi2` |
| g04 | IND | large | florence | 816 | 99 | 142 | 11 | `staff_turnover`, `irb_continuing_review_missing`, `license_expires_on_activation:pi`, `cta_unsigned`, `label_without_caution`, `drop_calibration:asset0`, `gcp_implicit_expired:nurse3`, `task_outside_role:nurse2` | `gcp_without_expiry:coordinator`, `misleading_1572_filename`, `roster_superseded`, `gcp_renewed:pharmacist`, `calibration_prior:asset1`, `cv_superseded:subi` |
| g05 | IND | large | nih | 805 | 102 | 143 | 11 | `task_outside_role:nurse`, `form1572_former_pi`, `lab_certificate_other_address:local_lab`, `advertisement_revised`, `drop_system_training:coordinator`, `lab_certificate_expired:central_lab`, `drop_ib`, `staff_name_mismatch:nurse3`, `delegation_authorized_late:subi2`, `drop_financial_disclosure:subi3` | `conditional_before_final`, `sponsor_lenient_cv:subi`, `unlisted_staff_documents`, `gcp_renewed:coordinator2`, `calibration_prior:asset0` |
| g06 | non-IND | standard | tmf | 806 | 77 | 115 | 9 | `delegation_authorized_late:subi`, `calibration_overdue:asset1`, `irb_expiring`, `roster_too_few_members`, `ranges_wrong_lab:central_lab`, `training_after_delegation:lab_technician`, `gcp_expiring:nurse2`, `unsign_cv:subi2` | `poc_lab`, `trained_on_approval_day:nurse`, `staff_name_variants:coordinator`, `gcp_renewed:pharmacist`, `cv_superseded:subi` |

## Freeze

`PYTHONPATH=src uv run python -m oracle.synth.freeze write data/v2 v2` wrote `data/v2/freeze.json` (618 files, dataset "v2"); `... freeze check data/v2` verifies it. The freeze commit is separate from the generator commits.

## Known gaps

- Scanned records cannot be read by the Oracle text extractor (`pymupdf` text). That is a deliberate capability gap to hill-climb (OCR or page-image reading), not a key error: every scan is legible to a vision model.
- No new study types (device, pediatric, oncology) or requirements: none has a cited source in `docs/research/verified/` yet.
- Lab certificates still check every copy, so there is no superseded-CLIA trap.
- Each binder has exactly five scans, so the agent's scan false positives are spread evenly across binders.
- Holdout covers 40 of 59 checks.

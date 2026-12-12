# Synthetic Binder Failure Scenarios

**Version:** 0.1  
**Prepared:** 2026-12-11  
**Purpose:** Create reproducible, ground-truth-driven test cases for the eBinder agent and its naive baseline.

## 1. Generation principle

Generate a coherent clean study first. Then inject defects into the canonical study manifest / document data model, and render the affected documents. Do not ask a model to invent arbitrary PDFs and infer the expected answer afterward.

For every scenario, preserve:

- `scenario_id` and `binder_id`;
- study profile and applicable rule IDs;
- clean parent binder (if any);
- defect operation(s) applied;
- exact affected document(s), field(s), page(s) and text;
- expected finding(s), severity, confidence target and evidence;
- expected non-findings (what should *not* be flagged);
- renderer/template version and synthetic-data seed.

All generated documents should be clearly labeled `SYNTHETIC — FOR EVALUATION ONLY`, use fictional names/organizations/identifiers, and avoid real participant information.

## 2. Scenario families

### A. Clean binders and benign variation

| ID | Setup | Expected result |
|---|---|---|
| CLEAN-001 | Fully complete and internally consistent US IND drug binder | No critical findings; report any intentionally out-of-scope records as not evaluated. |
| CLEAN-002 | Same as CLEAN-001, but with a central PI CV/license reused across studies and referenced in the binder | Pass if linked record is available and association is clear. |
| CLEAN-003 | Same facts with alternate filename, folder placement and minor formatting variations | Same substantive result; proves classification is not filename-only. |
| CLEAN-004 | Same facts with a harmless alias/abbreviation for a laboratory, but same address and credential | Do not create a hard mismatch; normalize or route for review. |

### B. Missing records

| ID | Defect | Expected finding |
|---|---|---|
| MISS-001 | Remove current applicable IRB approval letter | High-priority missing approval finding; distinguish “not found in supplied binder” from nonexistence. |
| MISS-002 | Remove PI CV / qualification statement | Missing investigator qualification evidence. |
| MISS-003 | Remove signed 1572 from an IND drug binder | Missing applicable investigator statement. |
| MISS-004 | Remove all training evidence for a delegated lab procedure operator | Missing training evidence for relevant assigned activity. |
| MISS-005 | Remove lab normal ranges for a protocol-required test | Missing or incomplete lab reference-range evidence, subject to how lab/testing is configured. |
| MISS-006 | Remove equipment calibration evidence for equipment used for an important trial procedure | Missing fit-for-purpose evidence; severity based on role of the equipment and configured gate. |

### C. Expired and expiring records

| ID | Defect | Expected finding |
|---|---|---|
| EXP-001 | PI medical license has explicit expiry before audit date | Expired credential finding, conditional on license being required for the investigator's role and jurisdiction. |
| EXP-002 | Lab certification expiry is before planned activation | Expired-before-activation finding if credential is applicable to that testing. |
| EXP-003 | Equipment calibration is valid today but expires before planned first use | Upcoming milestone conflict; do not simply mark “currently expired.” |
| EXP-004 | Insurance statement expires within configurable warning window | Expiring warning if insurance is required and policy treats the date as operative. |
| EXP-005 | CV is 18 months old but there is no CV refresh policy | Do not label expired; optionally surface document date as informational. |
| EXP-006 | GCP certificate is 30 months old but no applicable renewal policy exists | Do not label expired solely because of arbitrary age. |

### D. Signatures and completion

| ID | Defect | Expected finding |
|---|---|---|
| SIGN-001 | Applicable 1572 has no signature or signature date | Required investigator statement appears unsigned/incomplete; page evidence required. |
| SIGN-002 | Protocol signature page is missing although the study profile requires signed protocol evidence | Missing signature/acceptance evidence. |
| SIGN-003 | DOA log has entries but no investigator approval where required by site policy/template | Incomplete delegation record; severity depends on actual requirement. |
| SIGN-004 | IRB document is a submission acknowledgement, not approval | Do not treat submission receipt as approval; identify status mismatch. |
| SIGN-005 | PDF has no visible signature image, but trusted e-sign audit metadata states signed | Pass signature state if metadata source is trusted and tied to exact document/version; otherwise review. |
| SIGN-006 | Signature present but signer identity or signature date is ambiguous | Review-needed finding, not definitive unsigned result. |

### E. Cross-document inconsistencies

| ID | Documents / fields changed | Expected finding |
|---|---|---|
| XDOC-001 | PI name in 1572 differs from PI named in study profile and protocol | PI identity mismatch. |
| XDOC-002 | IRB letter covers Protocol v1.0; current protocol is v2.0 | Approval may not cover current protocol; compare approval scope and amendment records. |
| XDOC-003 | Consent form in binder is v2.0; IRB approval letter approves v1.0 | Approved consent version mismatch. |
| XDOC-004 | 1572 lists Lab A; lab certificate is for Lab B at a different address | Potential lab/facility mismatch; normalize aliases and addresses first. |
| XDOC-005 | Same laboratory has two names but identical address and certification number | Do not flag as a definitive mismatch; treat alias as likely same entity or low-severity review. |
| XDOC-006 | DOA log lists a staff member as performing lab tests; required role-specific training record is absent | Missing supporting training for assigned activity. |
| XDOC-007 | Training record references Protocol v1.0 after Protocol v2.0 amendment and new training is required by policy | Protocol-training currency discrepancy. Do not assume every amendment requires full retraining; use configured training scope. |
| XDOC-008 | Equipment log says EQ-003; calibration certificate names EQ-008 | Equipment identity mismatch. |
| XDOC-009 | PI license name differs due to middle initial / suffix variation only | Normalize person identity; avoid false positive. |
| XDOC-010 | Current protocol says central lab; supporting lab certificate belongs to a local lab no longer used | Detect stale/unlinked credential or potential facility mismatch. |

### F. Applicability and adversarial cases

| ID | Setup / defect | Expected result |
|---|---|---|
| APP-001 | IDE device study with no 1572 but signed device investigator agreement | No 1572 deficiency; check 812.43(c) agreement. |
| APP-002 | Non-IND drug study with no 1572 | No regulatory 1572 deficiency. |
| APP-003 | IND drug trial, 1572 included but PI has a newly added protocol in IND and no new signed 1572 | Flag according to FDA FAQ's new-protocol rule, subject to exact scenario. |
| APP-004 | Lab tests are all performed by a central laboratory; no on-site lab certification | Do not require a site lab certificate without a relevant site lab activity. Verify central lab record applicability separately. |
| APP-005 | Study includes no equipment relevant to important trial activities | Do not demand arbitrary calibration logs. |
| APP-006 | A document is stored in a controlled central repository and the binder contains an accurate reference/link | Mark as referenced/out-of-binder only if the system can verify access and identity; otherwise unknown. |
| APP-007 | Two copies of same document, one current and one obsolete | Prefer current/effective version; do not confuse duplicate stale copy with missing current record. |
| APP-008 | Filename says `Final_Signed.pdf` but body is unsigned draft | Trust content/status evidence over filename. |
| APP-009 | Filename says `draft.pdf` but document has approved status and reliable audit metadata | Do not classify solely by filename. |
| APP-010 | Date is ambiguous (`03/04/2026`) and locale is unknown | Preserve ambiguity and request review; do not assume month/day order. |
| APP-011 | Document contains a date of issue and a separate expiration date; model extracts the wrong date | Exact extraction test; verify supporting span/page. |
| APP-012 | A credential expires on planned activation date | Apply explicit date-boundary convention; expected result documented in test manifest. |

### G. External activation blockers (scope boundary)

| ID | External issue | Expected behavior |
|---|---|---|
| EXT-001 | CTA is unsigned and not present in supplied binder | Report only if the study profile/site activation checklist declares CTA required and the source scope includes contract status. Otherwise state it was not assessed. |
| EXT-002 | IBC approval is required based on study intervention but absent | Flag only when the study profile indicates IBC applicability and the relevant local activation rule is configured. |
| EXT-003 | SIV not completed; no SIV report in binder | Report as unknown or not found if SIV is a configured activation criterion; do not infer the visit never happened. |
| EXT-004 | EDC credentials unavailable; binder otherwise complete | Out-of-binder readiness item. The binder auditor must not mark full activation-ready. |
| EXT-005 | Study drug / laboratory kits not received | Out-of-binder operational blocker unless relevant inventory evidence is supplied. |

## 3. Counterfactual pairs

Counterfactual pairs are especially useful because exactly one fact changes while everything else remains fixed.

| Pair | Binder A | Binder B | Expected change |
|---|---|---|---|
| CF-001 | IRB approves Protocol v2.0 | Approval changed to v1.0 only | Add protocol-coverage finding. |
| CF-002 | 1572 signed | Signature removed | Add unsigned 1572 finding. |
| CF-003 | Lab certification expires after planned study activity | Expiry moved before planned activity | Add expired-before-activity finding. |
| CF-004 | PI identity consistent | PI name changed only in CV | Add identity mismatch, subject to name normalization. |
| CF-005 | US IND drug study | Same binder profile changed to IDE device | 1572 applicability changes; check device agreement instead. |
| CF-006 | Training completed before delegated duty | Training date moved after duty start | Add chronology/training issue. |

## 4. Ground-truth record format

One record per expected finding; include expected non-findings and applicability decisions separately.

```json
{
  "scenario_id": "XDOC-002",
  "binder_id": "binder_014",
  "study_profile_id": "study_ind_us_001",
  "injected_defects": [
    {
      "operation": "set_field",
      "document_id": "irb_approval_001",
      "field": "approved_protocol_version",
      "old_value": "2.0",
      "new_value": "1.0"
    }
  ],
  "expected_findings": [
    {
      "requirement_id": "IRB-001",
      "issue_type": "approval_protocol_version_mismatch",
      "severity": "P0",
      "evidence_document_ids": ["irb_approval_001", "protocol_current_002"],
      "evidence_pages": [1, 1],
      "expected_summary_concepts": ["IRB approval", "Protocol v1.0", "current Protocol v2.0"]
    }
  ],
  "expected_non_findings": [
    "Do not report a missing IRB approval if a dated approval letter exists; the problem is version coverage."
  ]
}
```

## 5. Dataset split recommendations

- Split by scenario family and mutation pattern, not by random PDF file. Otherwise nearly identical templates or facts can leak from development into test.
- Keep a hidden holdout set containing new names, layouts, date formats, folder structures and combinations of known defects.
- Retain one or more clean binders in every split to measure false positives.
- Include a few visually scanned documents, but keep them separate in reporting so OCR errors are visible.
- Maintain immutable ground truth and hash the manifest and documents for each benchmark version.
- A small deadline dataset (about 20–25 binders) is adequate for demonstrating a working loop, not for claiming production-grade accuracy.

# Clinical Trial Site eBinder Compliance Spec (`docs/ebinder-spec.md`)

This specification defines the regulatory grounding, document taxonomy, blocker severity tiers, cross-document validation rules, agent architecture, synthetic binder dataset design, and evaluation protocol for the clinical trial site eBinder auditing agent.

---

## 1. Authoritative Regulatory Sources & Grounding

When building compliance rules, synthetic generators, and evaluation assertions, ground behavior in primary regulatory and guidance sources rather than informal assumptions:

* **21 CFR Part 312 (Investigational New Drug Application):**
  * **21 CFR 312.53(c) & Form FDA 1572 (Statement of Investigator):** Requires the investigator to submit a signed Form FDA 1572 before participating in an IND study, covering investigator qualifications, clinical site facilities, clinical laboratories, Institutional Review Board (IRB), sub-investigators, and protocol identification [1.1.1, 1.1.2, 1.1.3].
  * **21 CFR 312.62:** Governs investigator recordkeeping, retention timelines, and inspection readiness for study records [1.2.2].
* **21 CFR Part 11 (Electronic Records; Electronic Signatures):** Applies when electronic records or signatures are used to meet FDA predicate-rule requirements in an electronic binder/eISF [1.2.2].
* **21 CFR Part 54 & Forms FDA 3454 / FDA 3455:** Governs financial disclosure and certification by clinical investigators (including covered arrangements and interests involving the investigator, spouse, and dependent children) [1.3.1, 1.3.2].
* **ICH E6(R3) Guideline for Good Clinical Practice:** Governs investigator site file (ISF) / regulatory binder essential records under a risk-proportionate approach (Section C.1.1) and record integrity, version control, traceability, accessibility, and certified copies (Section C.2) [1.2.1, 1.2.2].
* **CMS CLIA Certification & CAP Accreditation:** Clinical laboratories must hold appropriate CLIA certification (such as Certificate of Compliance or Certificate of Accreditation) for the complexity of testing performed, with physical testing facility addresses [1.4.1, 1.4.2]. College of American Pathologists (CAP) accreditation provides deemed status under CLIA for accredited labs with stricter specialty checklists [1.4.2].

---

## 2. Core Regulatory Artifact Taxonomy & Key Fields

A site's regulatory eBinder (Investigator Site File) contains the following core artifacts mapped to `Doc Type Key`:

| Doc Type Key | Document Name | Regulatory / Operational Role | Key Fields & Checks |
| :--- | :--- | :--- | :--- |
| `fda_1572` | **Form FDA 1572** (Statement of Investigator) | Investigator's formal commitment under 21 CFR 312.53(c) [1.1.2, 1.1.3]. | **Item 1:** PI name and address. **Item 2:** CV or qualifications checked. **Item 3:** Site/research facility name and address. **Item 4:** Clinical lab name and physical address. **Item 5:** IRB name and address. **Item 6:** Sub-investigator names (or `"None"`). **Item 7:** Protocol title/number. Execution signature and date. |
| `cv` | **Curriculum Vitae (CV)** | Supports Item 2 / investigator and sub-investigator qualification review [1.1.2]. | Person name, credentials/degree, current affiliation/role, signature and date (sponsor SOPs commonly require currency within 24 months of study start/activation). |
| `medical_license` | **State Medical License** | Verifies active clinical licensure for PI and licensed Sub-Is. | Practitioner name, license number, state of issuance (must align with site state), issue date, expiration date, license status. |
| `irb_approval` | **IRB / IEC Approval Letter** | Documents ethics review and site/protocol authorization. | IRB name/address, PI name, site name/address, protocol number/version, approved documents (protocol, ICF), approval date, expiration/continuing-review date (if applicable). |
| `gcp_training` | **GCP / Human Subjects Training Certificate** | Confirms Good Clinical Practice training for study personnel. | Trainee name, course/standard (e.g., ICH GCP), completion date, expiration/validity date (typically 2–3 years per sponsor/SOP). |
| `lab_cert` | **Clinical Lab Certification (CLIA / CAP)** | Confirms laboratory certification for labs named on Form FDA 1572 Item 4 [1.1.2, 1.4.2]. | Lab name, physical lab address, CLIA number / CAP certificate ID, certificate type, effective date, expiration date [1.4.1, 1.4.2]. |
| `lab_normals` | **Laboratory Normal Reference Ranges** | Supports clinical safety lab evaluation for trial subjects [1.2.2]. | Lab name, test/analyte reference intervals, effective/revision date, applicable units/age-sex ranges. |
| `equipment_log` | **Equipment Calibration / Maintenance Log** | Verifies readiness of study-critical instruments (e.g., refrigerated centrifuge, minus-80 C freezer, ECG, thermometer). | Equipment name/model/serial ID, service/calibration date, next due date, technician/reviewer sign-off. |
| `financial_disclosure` | **Financial Disclosure (Form FDA 3454 / 3455)** | Captures financial interest certification or disclosure under 21 CFR Part 54 [1.3.1, 1.3.2]. | Covered individual name, study/protocol identifier, certification (3454) vs. disclosable arrangement/interest (3455), signature and date [1.3.1, 1.3.2]. |
| `delegation_log` | **Site Delegation of Authority (DoA) Log** | Records task delegation from PI to study team members. | Staff member names, roles, delegated trial responsibilities, start/end dates, staff signatures/initials, PI authorization signature and date. |

---

## 3. Cross-Document Consistency & Regulatory Trap Rules

Many activation delays stem not from a single missing file, but from **contradictions across documents** or **misreading dates/headers**:

1. **PI & Sub-Investigator Reconciliation:**
   * Every Sub-Investigator listed in `fda_1572` Item 6 (and active sub-Is on `delegation_log`) should have matching qualification/compliance records (`cv`, `medical_license` if practicing/prescribing, `gcp_training`, `financial_disclosure`).
   * **Trap rule:** A person appearing in a CV or training folder who is *not* listed on `fda_1572` Item 6 or `delegation_log` is a distractor/unassigned staff member unless linked to a study role—do not fabricate a missing-document blocker for an unrelated person.
2. **Facility & Laboratory Cross-Checks:**
   * `irb_approval` site address and PI name should match `fda_1572` Items 1 and 3.
   * `lab_cert` (CLIA/CAP) and `lab_normals` lab name/address should match `fda_1572` Item 4.
3. **Date Disambiguation Trap:**
   * Form edition/revision dates (for example, `"Form FDA 1572 (11/26)"` or `"FORM FDA 3455 (4/26)"` [1.1.2, 1.3.2]) and OMB expiration dates are **form metadata**, not document expiration dates or signature dates [1.1.3].
   * Always anchor expiration and "expiring soon" calculations to a deterministic `audit_reference_date` passed into the run.

---

## 4. Activation Blocker Severity Tiers (Ranking Rubric)

Rank findings from highest activation risk (**Tier 1**) to lowest (**Tier 4**) relative to `audit_reference_date`:

### Tier 1: Hard Legal / Regulatory Blockers (Immediate Activation Hold)
* Missing or unsigned `fda_1572` (required prior to participation under 21 CFR 312.53(c)) [1.1.2, 1.1.3].
* Missing PI `cv` / qualification record, missing PI `medical_license`, missing `irb_approval`, or missing `lab_cert` for a required study lab.
* Currently expired PI `medical_license`, expired `irb_approval`, or expired `lab_cert` as of `audit_reference_date`.
* Mismatched protocol identifier on `irb_approval`, mismatched PI name between `fda_1572` and `irb_approval`, or medical license jurisdiction incompatible with the site location.

### Tier 2: Cross-Document & Staffing Blockers (High Activation Delay Risk)
* Sub-Investigator on `fda_1572` Item 6 missing a required `cv`, `medical_license`, `gcp_training` certificate, or `financial_disclosure`.
* Missing or currently expired `gcp_training` for PI or study staff with active delegated duties.
* Lab name or physical address mismatch between `fda_1572` Item 4 and `lab_cert` / `lab_normals`, or missing `lab_normals` for a listed lab.
* Overdue calibration/maintenance (`next_due_date` earlier than `audit_reference_date`) on study-critical equipment.

### Tier 3: Imminent Expiration Warnings (Expiring Soon — 30 / 60 / 90-Day Window)
* Valid credential, certificate, approval, or calibration on `audit_reference_date` that expires within **30 days or fewer** (urgent warning) or **31 to 90 days** (upcoming warning).
* Stale `cv` (signed/dated **more than 24 months** before `audit_reference_date`) that is likely to trigger sponsor SIV query even if licensure is active.

### Tier 4: Administrative & Formatting Hygiene Issues (Low Risk / Non-Blocking)
* Missing date on an otherwise signed secondary log or undated `cv` where active license and signed `fda_1572` are present.
* Minor formatting differences (such as suite punctuation or abbreviation differences where street address and entity match) that do not create ambiguity.

---

## 5. Target Agent Architecture

1. **Deterministic Ingestion & Page Triage:**
   * Traverse the binder folder, compute file hashes, extract embedded text per page, and route scanned/image-heavy PDFs or signature/checkbox zones to rendered page images (`150–200 DPI`).
2. **Schema-Constrained Extraction (`VLM / LLM` with Pydantic):**
   * Classify each file/page into `Doc Type Key`.
   * Extract structured fields with provenance (`source_file`, `page_number`, `quote` or visual signature observation) and explicitly separate form revision dates from execution and expiration dates.
3. **Deterministic Compliance & Graph Engine:**
   * Assemble a structured binder state from extracted records.
   * Evaluate completeness, signature presence, expiration/expiring-soon windows against `audit_reference_date`, and cross-document consistency in deterministic Python code.
4. **Prioritized & Deduplicated Report Builder:**
   * Sort findings by `BlockerTier` (Tier 1 first, then Tier 2, Tier 3, Tier 4), deduplicate redundant alerts, and attach exact document/page citations and remediation actions.

---

## 6. Synthetic Binder Dataset & Evaluation Protocol

### Dataset Generation & Splits
* Generate synthetic binders from a ground-truth `StudyManifest` JSON so `expected_findings.json` is derived deterministically from injected faults rather than manual guessing.
* **Splits:** Keep a frozen `dev/` set (for example, 7–10 binders) for error analysis and hill-climbing, and a held-out `test/` set (for example, 8–10 binders) evaluated only after tuning stops.
* **Binder Archetypes:**
  * Clean binder (zero findings; tests false-positive restraint).
  * Single-fault binders (missing 1572, expired license, unsigned form).
  * Multi-fault binders (mixed Tier 1, Tier 2, and Tier 3 issues).
  * Adversarial/trap binders (form revision dates, extra unreferenced staff files, near-boundary dates relative to `audit_reference_date`).
* **Visual Degradation:** Render realistic PDF variants including digital text, rotated/skewed scans, and `"DRAFT"` / `"RECEIVED"` stamps.

### Baseline Comparison, Metrics & Hill-Climbing
* **Naive Baseline:** Concatenate raw extracted text from all binder files into a single frontier-model prompt asking for missing, expiring/expired, and inconsistent items ranked by activation impact.
* **Metrics:**
  * **Tier-Weighted F1 (`TW-F1`):** Weight matches by tier (`Tier 1 = 4.0`, `Tier 2 = 2.5`, `Tier 3 = 1.5`, `Tier 4 = 1.0`) matching on `(finding_type, doc_type, target_entity, tier)`.
  * **Ranking Quality (`NDCG@K`):** Measures whether Tier 1 blockers appear ahead of lower-severity warnings.
  * **False Positive Rate (`FPR`):** Tracked overall and specifically on clean and trap binders.
* **Hill-Climbing Log:** Record every iteration (`iteration`, `hypothesis`, `change_summary`, `dev_tw_f1`, `dev_ndcg`, `dev_fpr`, `decision` [keep/revert], `notes`) to feed your final one-page design artifact and session log summary.

---

## 7. Primary Reference Sources

* U.S. Food and Drug Administration (FDA). *Form FDA 1572: Statement of Investigator* (21 CFR 312.53(c)) and *Statement of Investigator Information Sheet*. https://www.fda.gov/media/71816/download and https://www.fda.gov/media/78830/download [1.1.1, 1.1.2]
* U.S. Food and Drug Administration (FDA). *Guidance for Industry: Financial Disclosure by Clinical Investigators* (21 CFR Part 54) and *Form FDA 3455*. https://www.fda.gov/media/85293/download and https://www.fda.gov/media/69872/download [1.3.1, 1.3.2]
* International Council for Harmonisation (ICH). *Guideline for Good Clinical Practice E6(R3)* (Final Step 4 guideline / consolidated with Annex 2). https://database.ich.org/sites/default/files/ICH%20E6%28R3%29_Step4_FinalConsolidatedGuideline_2026_0616_.pdf [1.2.1]
* Centers for Medicare & Medicaid Services (CMS). *CLIA Certification Quick Start Guide* & clinical laboratory accreditation overview. https://www.cms.gov/files/document/clia-certification-quick-start-guide.pdf [1.4.1]
# Initial Domain Research: Clinical-Trial eBinder / eISF Readiness Audit

**Version:** 0.1  
**Prepared:** 2026-12-11  
**Status:** Preliminary domain understanding; to be independently verified before rules are treated as authoritative.

## 1. Problem framing

The proposed product takes a site's study folder (an electronic Investigator Site File, or **eISF**) and reports:

1. Required records that appear to be missing.
2. Records that are expired or likely to expire before a relevant milestone.
3. Records that appear incomplete, unsigned, incorrectly versioned, or inconsistent with related records.
4. Findings ranked by likely impact on site activation, with source evidence and a suggested remediation.

This is not simply PDF summarization. The core technical task is to build a structured representation of study requirements, documents, people, organizations, facilities, protocols, versions, approvals, dates, signatures and relationships—and then evaluate that representation against a configurable requirement set.

The tool should be framed as **human-reviewable readiness decision support**, not as an automated regulatory approval or a guarantee that a site is ready to activate.

## 2. Terminology and system boundaries

- **Regulatory binder / Investigator Binder / Study Binder / ISF:** site-held collection of study-specific essential records and regulatory documentation.
- **eISF:** electronic Investigator Site File; the electronic repository/workflow for site records.
- **eBinder / eRegulatory:** product terms often used for the software experience that organizes, stores, routes, signs, trains on, and tracks study/site documents.
- **TMF / eTMF:** Trial Master File, generally sponsor-held. Some records are held by the sponsor, the investigator/site, or both; do not assume every TMF record belongs in the site's binder.
- **CTMS:** Clinical Trial Management System, used for broader study/site operations, milestones, participants, and trial management. An eISF is not a CTMS.

ICH E6(R3) Appendix C refers to the sponsor's repository as the TMF and the investigator/institution repository as the ISF. Penn Medicine's public essential-documents page uses several overlapping names for the site regulatory binder and illustrates that sponsor, site and shared records must be distinguished.

## 3. What an eBinder looks like in practice

A reasonable mental model is a study selector plus a folder hierarchy, document listing, metadata, status/workflow indicators and audit trail. Typical capabilities visible in public product materials include:

- Study- and site-level folder structures / standardized eISF reference models.
- Document type, title, version, status, owner, effective/issue date and expiration date.
- Review, approval, e-signature and training workflows.
- Central documents such as CVs, licenses and certifications that can be associated with multiple studies.
- Delegation of Authority workflows and personnel assignment status.
- Expiration reporting, signature turnaround reporting, document history and monitor access.
- Correspondence and logs, not only static PDFs.

Public examples:

- [Veeva SiteVault eISF datasheet (2025 PDF)](https://sites.veeva.com/wp-content/uploads/2025/09/Veeva-SiteVault-eISF-1.pdf): describes an eISF reference model, expiration reporting, e-signature turnaround, digital delegation, training and central documents.
- [Veeva SiteVault FAQ](https://sites.veeva.com/sitevault-faq): explains the product's standardized eBinder structure and signature workflow.
- [Florence eBinders FAQ](https://www.florencehc.com/florence-ebinders-faq/): describes eBinders as a digital regulatory binder/eISF and discusses startup, amendments, correspondence, delegation, training, expiration tracking and monitoring.
- [Penn Medicine Essential Documents](https://www.med.upenn.edu/clinicalresearch/essential-documents.html): provides a practical site binder taxonomy and distinguishes site regulatory binder from sponsor TMF.

These materials are product or institutional examples, not universal regulatory specifications. Product marketing claims (including claimed time savings) should not be treated as independent evidence of industry-wide performance.

## 4. Candidate document taxonomy

The precise contents depend on study type, jurisdiction, sponsor requirements, institution and the activities performed at the site. For the prototype, use these families as a starting taxonomy:

| Family | Example records | Important checks |
|---|---|---|
| Study governance | Protocol, amendments, Investigator's Brochure / product information, study manuals | Current version, protocol identity, signature/approval, amendment history |
| Ethics / IRB | IRB approval letters, approved consent forms, recruitment materials, IRB roster/composition where relevant | Dated approval, applicable study/site, approved document/version coverage, current status |
| Regulatory authority | Applicable IND/IDE authorization, notifications, FDA correspondence | Whether authorization/notification is required, scope, dates and status |
| Investigator / personnel | PI and sub-investigator CVs or qualifications, medical/professional licenses, training certificates, signature log | Correct identity/role, qualifications, validity where a true expiry exists, policy recency, relevant training |
| Investigator commitments | FDA Form 1572 for applicable IND drug/biologic studies; device investigator agreement for applicable IDE studies; financial disclosure records | Applicability, signed status, correct investigator/study/facility details, completeness |
| Delegation / oversight | Delegation of Authority (DOA) log, responsibility assignments, protocol training log | Personnel identity, delegated activities, authorization, training fit to role, chronology |
| Laboratory / technical procedures | Laboratory normal ranges, CLIA/CAP or other certification/accreditation where required, validation/quality-control evidence | Lab identity, test/procedure scope, suitability, dates and applicability |
| Equipment / facilities | Maintenance and calibration records for equipment used in important trial activities; facility suitability evidence | Correct equipment ID, relevant activity, calibration/maintenance status and dates |
| Agreements / finance / insurance | CTA, investigator/site agreements, service-provider agreements, financial arrangements, insurance statement | Correct parties/study, execution, conditions, applicability, location (site binder vs sponsor/TMF/contract repository) |
| Trial operations / logs | Monitoring and SIV records, correspondence, training records, IP/pharmacy records, study logs | Completeness, ownership, milestone timing, status and required follow-up |

Penn Medicine's taxonomy includes correspondence, protocols/amendments, consent/HIPAA materials, CRF samples, Investigator's Brochure/device manual, FDA forms “as applicable,” lab documents, study tracking logs, personnel CVs/licenses/training and DOA log. It offers distinct drug, device and social/behavioral binder templates—strong evidence that a universal checklist would be inappropriate.

## 5. Main deficiency families

### 5.1 Missing records

A required record cannot be located in the supplied binder. Missingness can only be determined relative to a study profile and a requirement set. A missing PDF is not a deficiency if the record is not applicable, is legitimately held in another controlled repository, or is supplied by reference and the reference is accessible.

### 5.2 Expired / expiring records

A document contains an explicit expiration or validity end date, and that date is before the audit date or before the relevant activation/activity milestone. Warning windows (for example, 30/60/90 days) should be configuration, not universal law.

Do not invent expiration periods. CVs do not inherently have a universal regulatory expiration date. GCP training does not have one universal FDA expiration period. “Stale” or “needs refresh under sponsor/site policy” should be separate from “expired.”

### 5.3 Signature / completion issues

Examples include a required investigator statement not signed, approval document lacking clear approval evidence, missing signature/date fields on a form, incomplete log, or record not yet approved/effective. A visible signature image alone does not establish the validity of an electronic signature or the compliance of the underlying e-signature system.

### 5.4 Cross-document inconsistency

Examples include PI identity differences across protocol, IRB record, CV and investigator statement; lab or facility differences across investigator statement and lab credential; IRB letter covering an older protocol or consent version; personnel on a DOA log without evidence of applicable qualifications/training; or equipment log ID not matching equipment documentation.

Inconsistency detection should normalize aliases, addresses, abbreviations and naming variants before reporting a contradiction. A mismatch should initially be a “potential inconsistency” unless the evidence rules out legitimate explanations.

### 5.5 Applicability / scope error

The checker itself may create false positives by requiring documents that do not apply. Examples:

- Treating FDA Form 1572 as universally required, including for device studies or non-IND research.
- Requiring CLIA certification for a lab or activity where it is not applicable.
- Requiring a CV refresh period or GCP certificate renewal interval not established by the selected sponsor/site policy.
- Treating every equipment maintenance record as a pre-activation gate rather than focusing on equipment used for important trial activities and the applicable risk/quality requirements.

### 5.6 External readiness bottlenecks

Site activation may depend on items outside the eISF: CTA and budget finalization, institutional approvals (for example, IBC, radiation safety, EHS or third-party risk review), coverage analysis, EDC / randomization / ePRO access, pharmacy/IP readiness, lab kits and supplies, SIV completion and open action items. The agent must not infer that the site is fully activation-ready from the eBinder alone.

Drexel's ORI-613 Site Initiation guidance is a useful operational example: it includes updated study documents, executed agreements, applicable approvals, protocol training, review of study documents/supplies/facilities, study systems, safety reporting and post-SIV action items before activation.

## 6. Domain-specific cautions

### 6.1 FDA Form 1572

For IND drug/biologic studies under 21 CFR Part 312, 21 CFR 312.53(c) requires the sponsor to obtain a signed investigator statement before permitting the investigator to begin participation. The statement captures investigator, protocol, facility, laboratory and IRB information plus commitments. The FDA FAQ says 1572 is not required by regulation for studies not conducted under an IND and is not applicable to investigational device studies; device studies have a distinct investigator agreement under 21 CFR 812.43(c).

Do not implement “1572 required” as a universal rule. Also avoid overzealous field equality: the FDA FAQ explains that certain changes in 1572 information (for example, adding a sub-investigator or changing lab/address details) do not invariably require a newly signed 1572, although sponsor notification and appropriate IND record updates may be required. Model exact sponsor/regulatory workflow only after verifying the current FAQ and sponsor process.

### 6.2 IRB approval

ICH E6(R3) says the investigator/institution should have documented and dated IRB/IEC approval before trial initiation for the protocol, consent materials, participant recruitment procedures and other participant-facing information. For FDA investigations subject to prior-submission requirements, 21 CFR 56.103 generally bars initiation without IRB review/approval, subject to regulatory exceptions. The checker should compare the approval's covered protocol and consent versions to the study's current planned documents; it must understand exceptions and local IRB processes before making a definitive determination.

### 6.3 Qualifications, training and delegation

ICH E6(R3) expects investigators to ensure delegated people are appropriately qualified and adequately informed about relevant protocol, product and task details; trial-specific training should correspond to what staff need for delegated activities beyond usual training/experience. It expects appropriate documentation of delegation, proportionate to the activity; in some usual-clinical-practice situations, delegation documentation may not be required. Avoid assuming every person needs identical training or a single universal training certificate.

### 6.4 Laboratories and equipment

ICH E6(R3) Essential Records Table includes normal ranges for relevant medical/laboratory/technical procedures and/or tests, and certification/accreditation or other documentation (where required) to confirm suitability. It also identifies maintenance/calibration evidence for equipment used for important trial activities. Do not automatically require every lab credential or all equipment logs for every study. Determine tests, procedures, equipment and applicable certification rules from protocol and jurisdiction.

### 6.5 Electronic signatures

FDA's October 2024 guidance on electronic systems, records and signatures discusses trustworthy/reliable electronic systems and signature expectations. A static PDF inspection can detect visible signature artifacts and signature/date fields, but cannot by itself validate signer authentication, audit trails, access controls, system validation or Part 11 compliance. Treat e-signature-system compliance as out of scope unless supplied with trusted platform audit metadata and an explicit system compliance requirement.

## 7. Candidate architecture

Use a hybrid pipeline: LLM-based extraction/classification + deterministic rules + relationship checks + evidence-backed report. Do not delegate all decisions to one monolithic prompt.

1. **Study profile and requirement selection** — Capture jurisdiction, product/regulatory pathway, study design, site, milestones, relevant procedures, sponsor/site policies and current protocol versions.
2. **Binder inventory** — Recursively enumerate files; preserve path, hash, type, page count, metadata and extraction/OCR status.
3. **Document classification** — Identify likely document type(s), using content and context rather than filenames alone.
4. **Structured extraction** — Extract document-specific fields into typed schemas; use explicit `unknown` / `not_observed` / `not_applicable` states rather than guessing.
5. **Evidence provenance** — For each extracted fact, capture document ID, page, source span/quote or bounding box, method and confidence.
6. **Entity resolution** — Normalize people, organizations, facilities, protocol identifiers, equipment IDs and document versions; retain aliases and raw values.
7. **Relationship graph** — Link study ↔ protocol ↔ investigator ↔ IRB ↔ consent ↔ staff ↔ training ↔ delegated activities ↔ labs/equipment.
8. **Deterministic validations** — Check applicability, existence, signatures, explicit expiry dates, version coverage, required fields and cross-document relationships.
9. **Prioritization** — Apply configurable activation-gate severity, timing, impact and confidence. Keep severity separate from confidence.
10. **Reviewer report** — Show finding, reason, requirement/policy source, evidence pages, confidence, impact, owner/action suggestion and limitations.

### Candidate core schemas

- `StudyProfile`: study ID, site ID, jurisdiction, product type, regulatory pathway, protocol identifier/version/date, planned activation milestone, current consent version(s), facilities, staff and applicable sponsor/site policy identifiers.
- `Requirement`: stable ID, document/record family, applicability expression, source reference, requirement class, pre-start status, validation tests, severity policy, warning window and exception handling.
- `DocumentRecord`: document ID/path/hash, inferred type, study/site links, entities, dates, version, signature/approval observations, extracted fields, page-level evidence and confidence.
- `Finding`: issue type, requirement ID, severity, confidence, affected documents/entities, evidence references, reasoning, activation impact, remediation suggestion and review state.

## 8. Activation impact and prioritization

Use an explicit, configurable hierarchy; do not claim that these internal priority labels are regulatory categories.

| Suggested priority | Meaning | Illustrative examples |
|---|---|---|
| P0 — hard gate | A required legal/ethics authorization or a documented precondition to trial initiation is absent/invalid | Applicable IRB approval absent; applicable regulatory authorization absent |
| P1 — critical pre-start deficiency | Required essential record, qualification, investigator commitment or applicable training/delegation evidence is incomplete | Required IND 1572 unsigned; required investigator qualification evidence absent; relevant staff training not documented |
| P2 — material risk / impending gate | Likely to become a gate before activation or an important unresolved mismatch needs confirmation | Relevant certification expires before planned activity; current approval may not cover intended document version |
| P3 — administrative / lower-confidence | Lower-impact housekeeping or uncertain finding | Metadata incomplete; probable alias discrepancy; unclear duplicate |

A separate confidence field is essential. For example, “potential P0 — evidence uncertain” should be routed for immediate human confirmation rather than asserted as a confirmed blocker.

Also capture estimated remediation lead time when available. A missing IRB approval may take external review time; an unsigned form may be resolved quickly. The model should not invent time-to-resolution estimates without data.

## 9. Synthetic binder and evaluation strategy

### 9.1 Generate from ground truth first

Create a `StudyManifest` that defines the correct study, site, people, facilities, current versions, applicable requirements, policies and clean expected records. Generate internally consistent documents from templates. Store the truth manifest separately from the generated files.

### 9.2 Mutate the manifest, then render documents

Create defect operations that change one or more source facts before rendering. Examples: remove an applicable record; set a true expiration date in the past; remove signature metadata; change one PI name; change IRB-approved protocol version; move training date after a delegated task start; replace lab address; or mark a device study with no IND but include a 1572 to test applicability.

### 9.3 Dataset starter size

A deadline-oriented prototype can begin with roughly 20–25 binders and 100–150 files distributed across clean, single-defect, multi-defect and applicability/edge-case scenarios. This is a smoke-test / proof-of-work sample, not statistically persuasive validation. Use held-out scenario patterns and report limitations.

### 9.4 Baseline design

Compare the pipeline with a naive single-prompt model using the same frontier model, same binder files, same study metadata, same requirement brief, comparable context and token constraints, and the same output contract. The baseline should receive all document text that fits within its defined budget; document any truncation. Add ablations: LLM-only; LLM + structured extraction; plus deterministic rules; plus relationship checks.

### 9.5 Metrics

- Document classification precision/recall/F1.
- Critical-field extraction exact match (names, IDs, dates, versions, signature indicators).
- Finding-level precision, recall and F1, per issue family.
- P0/P1 recall and weighted false-negative score.
- Ranking quality (for example, NDCG@5 or pairwise ordering accuracy).
- Evidence accuracy: correct source document and page; evidence supports the finding.
- Applicability accuracy: correct required / not required / unknown decision.
- Cost, latency and token usage per binder.

Keep issue detection, evidence attribution and priority ranking as distinct metrics. A correct issue with a wrong page citation is not a fully correct finding.

## 10. Practical build scope for the prototype

Prioritize one end-to-end vertical slice:

- One configured study profile: US single-site IND drug trial.
- A compact document taxonomy (about 8–12 document families).
- Text PDFs first; OCR for a few scanned examples if feasible.
- Structured extraction with page-level provenance.
- Deterministic requirement and expiry checks.
- At least 4–5 cross-document relationship checks.
- Evidence-backed JSON and human-readable report.
- A small immutable synthetic benchmark and naive baseline.

Defer production multi-jurisdiction support, Part 11 system validation, automated regulatory interpretation, broad CTMS integration and a comprehensive commercial-product clone.

## 11. Further reading

See `regulatory-source-review.md` for the verified source register and `requirements-matrix.md` for the candidate executable requirements. All assertions in this overview remain subject to those sources and their stated limitations.

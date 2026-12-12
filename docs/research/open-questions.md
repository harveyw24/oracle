# Open Questions and Decisions

**Version:** 0.1  
**Prepared:** 2026-12-11  
**Purpose:** Track unresolved domain and engineering questions before rules are made executable.

## 1. Scope decisions to lock for the prototype

| Question | Recommended first-pass decision | Why / follow-up |
|---|---|---|
| Which trial type is in scope? | US, single-site, interventional IND drug/biologic study | Rich enough document set; allows meaningful 1572/IRB/training/lab checks. Add an IDE device negative-applicability profile. |
| What milestone is being audited? | Explicit planned activation date plus planned first trial activity date | Different sponsors/institutions define site activation, SIV, first participant enrollment and trial start differently. Keep both fields. |
| Is input only an eBinder directory? | Yes for initial slice; allow external status metadata as optional input | Avoid pretending to verify contracts, EDC access or Part 11 controls from PDFs alone. |
| How broad is the checklist? | A focused subset of ICH E6(R3) Essential Records Table and 21 CFR requirements, filtered by study profile | Avoid implementing a universal binder taxonomy. |
| Is output a legal readiness decision? | No; an auditable triage report for human review | Avoid claiming that a site is legally ready or that the AI has approved anything. |

## 2. Regulatory interpretation questions

### 2.1 ICH E6(R3) applicability and regional implementation

- Confirm the current consolidated E6(R3) version and Appendix C list; record exact page/section references in machine-readable metadata.
- Clarify which E6(R3) provisions are applicable through FDA's final guidance and distinguish FDA guidance from binding CFR requirements.
- The ICH page shows Annex 2 adopted June 3, 2026 and consolidated June 16, 2026. FDA's page now lists final Annex 2 as December 2026. Check its exact guidance PDF and publication details before adding Annex 2-specific rules.
- Determine whether the synthetic study design uses any Annex 2 features. If not, keep the first rule set focused on Principles/Annex 1 and Appendix C.

### 2.2 Definition of “activation”

- Does the challenge expect the agent to check readiness before SIV, before site activation, before first participant enrollment, or before first study procedure?
- Which items are legal prerequisites to initiating a trial versus sponsor/site activation gates?
- Can sponsor/site policy require more than regulatory minimums?
- Should the product distinguish “binder complete,” “regulatory start prerequisites met,” “SIV complete,” and “site operationally activated”?

**Recommendation:** Represent readiness as several named milestones, not one boolean.

### 2.3 IRB / ethics review

- What is the exact FDA regulatory scope and how should exceptions under 21 CFR 56.104 and 56.105 be represented?
- Is central IRB vs local IRB used? Which entity is responsible for approval and what records prove the relationship?
- What is an acceptable proof of approval and how are approval letters, stamped consents, approval rosters and conditions handled?
- How should continuing review or lapse/expiration rules be represented for the applicable study and IRB policy?
- Does an approval cover all protocol amendments, consent versions, translated materials, ads and participant-facing documents that the agent sees?

### 2.4 FDA Form 1572

- Confirm the study is actually conducted under an IND (not merely a study involving a drug).
- Which protocol identifier(s) must be listed? The form's protocol reference and version details should not be inferred beyond what it captures.
- How should the FDA FAQ's distinction between new 1572 requirements and sponsor notification/IND update for other changed information be encoded?
- Is sponsor-specific policy stricter than the regulatory minimum?
- What is the expected device investigator agreement artifact for the negative IDE test case?

### 2.5 Licenses and credentials

- Which professional licenses are required for which roles in the selected state and site?
- Does the license have an explicit expiry date and is it relevant to the particular delegated activity?
- Is an unrestricted license necessary, or can exceptions/temporary licenses/other authorizations apply?
- Are there sponsor/site-specific CV recency standards? If so, which version of the policy controls?

**Recommendation:** Do not invent a universal CV or license-document refresh interval. License status and legal ability to practice may be important; establish the state and role-specific rule before hard-coding it.

### 2.6 GCP / training

- Which roles require GCP training for the selected sponsor/site/institution?
- Is there a defined refresher period, and what is its source?
- Which protocol amendments require documented retraining vs read-and-acknowledge vs no additional training?
- How are training rosters from SIV, platform training records and individual certificates represented?
- How does training scope map to tasks delegated in the DOA log?

### 2.7 Laboratory / CLIA / CAP

- What tests does the protocol require and which lab actually performs each test (site, central lab, local third-party lab)?
- Which CLIA certificate type or other certification/accreditation is required for each relevant test and facility?
- Does CAP accreditation supplement or replace a particular requirement in this study context, or is it simply sponsor preference?
- Are state lab licenses/permits required in the selected state?
- How should a lab's legal name, trade name, address, satellite facility and certification number be normalized?
- Does an accepted validation / quality-assurance record satisfy the requirement when a specific certification is not required?

**Recommendation:** Make laboratory requirements activity- and jurisdiction-specific. Penn Medicine's binder template lists CLIA/CAP documents as a practical example but does not establish that every trial site needs them.

### 2.8 Equipment

- Which equipment is used for important trial activities under the protocol and risk/quality plan?
- What calibration/maintenance interval is defined by the manufacturer, institutional SOP, lab SOP or sponsor requirement?
- Is the certificate linked to exact serial number, asset ID, location and calibration method?
- What happens when equipment is used outside calibration range, repaired or moved?

**Recommendation:** Track the equipment inventory and the relevant requirement source; do not scan every piece of equipment at the institution as an activation-critical item.

### 2.9 Electronic signatures and system compliance

- Will source documents come from eBinder exports, where audit trails/e-signature metadata may be available, or flattened PDF copies only?
- Can the input include trusted platform audit logs, signature manifests, status metadata and document version history?
- Is the task asking only for document signature presence or also Part 11 / electronic-record compliance?

**Recommendation:** Keep system validation and Part 11 certification outside the MVP. If only PDFs are provided, explicitly report that authenticity and system controls were not assessed.

## 3. Product and workflow questions

- Is the user a site regulatory coordinator, PI, sponsor monitor, or sponsor/CRO startup specialist?
- Does the agent need to analyze a single site's binder or cross-study central documents reused at the site?
- What counts as “missing”: not in supplied folder, not in system, or not available to the reviewer? Use separate states.
- Are documents allowed to be stored centrally and linked from the binder? How will the agent verify linked records?
- How are drafts, superseded versions, approved/effective versions and historical records represented?
- Should the report recommend a responsible owner (PI, coordinator, IRB, sponsor, lab) or only the action?
- Does the user expect actionable task creation, or just an audit report?
- Is there a target eBinder product whose folder structure should be emulated?

## 4. Engineering decisions to make

| Question | Recommended default for MVP |
|---|---|
| PDF parsing | PyMuPDF / pdfplumber for text-first; OCR only for pages without usable text. Preserve page mapping. |
| Image/scanned documents | Add a small OCR/vision lane and report OCR confidence. Do not silently treat low-quality extraction as missing content. |
| LLM output | Typed JSON schema per document family; validate after generation. |
| Provenance | Every field stores document ID, page, source span/quote or bounding box, extraction method and confidence. |
| Rules | Declarative YAML/JSON, versioned with source and applicability expressions. |
| Entity linking | Deterministic normalized exact/alias matching first; LLM-assisted candidate resolution only for ambiguous cases. |
| Dates | Parse into typed dates, preserve raw text and locale assumptions, handle timezone/date boundary explicitly. |
| Unknown state | First-class `unknown`, `not_observed`, `not_applicable`, `not_in_supplied_scope`; never coerce to pass/fail. |
| Priority | Deterministic policy mapping; LLM may draft rationale but not set severity without validated inputs. |
| Output | JSON plus concise Markdown/HTML report, each finding linked to evidence pages. |
| Evaluation | Same model and comparable context/token budget for naive baseline and full pipeline. Immutable hidden holdout. |

## 5. Benchmark questions

- What constitutes one finding for scoring: one per requirement, one per affected document, or one per root cause?
- Are multiple detections of the same defect duplicates or separate issues?
- How should a missing required document be scored if a cross-reference points to another repository that the benchmark does not include?
- How should confidence calibration be evaluated?
- What is the cost/latency ceiling per binder?
- Which defect classes deserve the largest false-negative penalty?
- Will ground truth be manually reviewed by a clinical research professional? If not, clearly disclose that labels are synthetic and author-defined.
- How large can the naive prompt be before context truncation? Both systems must get comparable source data.

## 6. Prioritized decisions for the first implementation

1. Confirm US IND drug scope and define the site activation / first activity milestone.
2. Lock the initial `StudyProfile`, `Requirement`, `DocumentRecord` and `Finding` schemas.
3. Confirm which requirements are regulatory, ICH essential-record expectations or site/sponsor heuristics.
4. Choose document types and fields for the first clean synthetic binder.
5. Define 10–15 reproducible mutation scenarios and their expected non-findings.
6. Define how visible signatures differ from trusted electronic-signature metadata.
7. Establish the baseline's input budget and evaluation protocol.
8. Keep external readiness dependencies visible as out-of-scope/unknown unless represented in supplied data.

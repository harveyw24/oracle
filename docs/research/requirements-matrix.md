# Candidate Requirements Matrix — US Single-Site IND Drug Study

**Version:** 0.1  
**Prepared:** 2026-12-11  
**Status:** Prototype specification, not a finalized compliance checklist.

## 1. Scope and interpretation

This matrix assumes a US-based, single-site, interventional investigational drug/biologic study conducted under an IND. The study profile must still contain enough detail to determine which requirements apply (e.g., phase, procedures, labs, equipment, participant-facing materials, use of service providers and local institutional requirements).

**Do not interpret the `P0`–`P3` levels as regulatory classifications.** They are proposed product prioritization labels. The final rule's activation impact must be selected from the study-specific site/sponsor activation criteria.

Status definitions:

- `required_if_applicable`: the requirement applies only when the documented condition is true.
- `expected_prestart`: ICH E6(R3) marks the record with an asterisk as generally expected before trial start, but applicability remains conditional.
- `policy_configured`: validity/refresh requirement comes from sponsor/site policy, not a universal regulatory interval.
- `review_required`: the evidence is ambiguous and must not be converted into a hard failure automatically.

## 2. Proposed study-profile fields

At minimum:

```yaml
study:
  study_id: ABC-2026-001
  site_id: NY-001
  jurisdiction: US
  product_type: investigational_drug
  regulatory_pathway: IND
  phase: 2
  study_design: interventional
  planned_activation_date: 2026-12-18
  planned_first_trial_activity_date: 2026-12-18
  protocol:
    identifier: ABC-2026-001
    current_version: "2.0"
    current_version_date: 2026-10-01
  principal_investigator:
    name: "Dr. Sarah Johnson"
  irb:
    name: "Example IRB"
  facilities: []
  laboratories: []
  equipment_used_for_important_trial_activities: []
  delegated_personnel: []
  sponsor_policy_ids: []
  site_policy_ids: []
  warning_windows_days:
    default: 30
    by_document_type: {}
```

Dates and names above are fictional examples. The distinction between planned activation and first trial activity should be kept explicit because sponsors/institutions may define these milestones differently.

## 3. Requirement catalogue

### 3.1 Study protocol, IB and IRB

| ID | Record / check | Applicability | Candidate validation | Source basis | Pre-start status | Suggested initial priority |
|---|---|---|---|---|---|---|
| GOV-001 | Current protocol / amendment set | All in-scope interventional trials | Locate protocol; extract identifier, version and date; ensure study profile identifies the intended current version; check required investigator/institution agreement/signature or equivalent acceptance evidence. | ICH E6(R3) Appendix C Essential Records Table: signed protocol*; Annex 1 §2.5.1 says investigator/institution should sign protocol or alternative contract. | `expected_prestart` | P1; P0 only if local/sponsor activation gate says so |
| GOV-002 | Current Investigator's Brochure / basic product information | Where relevant to the investigational product and trial | Locate current copy; compare version/date to sponsor-provided current version if known; check that IRB submission/updates are handled as applicable. | ICH E6(R3) Appendix C: IB/basic product information brochure*; Annex 1 §2.4.3. | `expected_prestart` | P1 |
| IRB-001 | Dated documented IRB/IEC approval | For trials requiring IRB/IEC review; apply jurisdictional/regulatory exceptions | Detect approval/favorable opinion; verify study/site/PI association; compare covered protocol, consent and other participant-facing material versions; assess active/suspended/expired status where stated. | ICH E6(R3) Annex 1 §2.4.2; 21 CFR 56.103 for applicable FDA investigations, subject to §§56.104/.105. | `expected_prestart` | P0 when applicable approval is absent/invalid and initiation is prohibited |
| IRB-002 | IRB/IEC composition record | Where required / maintained for the trial and applicable IRB process | Locate composition/roster evidence; check institution's documented requirement and relevant date/version. | ICH E6(R3) Appendix C Essential Records Table marks IRB/IEC composition*. | `expected_prestart` | P2/P1 per sponsor/site checklist; do not assume P0 |
| IRB-003 | Approved informed consent / participant information | Where participants will be consented or materials are used | Match each planned consent/material to approval letter; compare document title/version/date; flag unapproved or superseded material. | ICH E6(R3) Annex 1 §2.4.2; Appendix C includes sample of participant information* including consent materials. FDA 21 CFR Part 50 also relevant (scope-specific). | `expected_prestart` | P0/P1 based on applicability and activation policy |
| REG-001 | Regulatory authority authorization / approval / notification | Where required by pathway/jurisdiction/product | Check record presence, authority, study/product/site scope, status and effective date; do not assume every study has the same authorization record. | ICH E6(R3) Appendix C includes regulatory authority authorization/approval/notification where required. FDA regulations vary by pathway. | `required_if_applicable` | P0 when it is a legal precondition to initiation |

### 3.2 Investigator statement and qualifications

| ID | Record / check | Applicability | Candidate validation | Source basis | Pre-start status | Suggested initial priority |
|---|---|---|---|---|---|---|
| IND-001 | FDA Form 1572 / signed investigator statement | IND investigations under 21 CFR Part 312; not universal to all research and not applicable to IDE device study | Check presence; detect signature and date evidence; extract investigator, protocol identifier, site/facility, laboratory and IRB details; compare relevant entities with study profile and related documents; route unexplained mismatches to review. | 21 CFR 312.53(c); FDA Form 1572 FAQ. | Required before sponsor permits investigator participation | P1 / P0 if sponsor's activation gate or applicable rule makes it a stop condition |
| IND-002 | 1572 update handling | IND study when relevant changes occur | Do not require a new signed 1572 for every change. Follow FDA FAQ: new form is needed for specified situations such as a new protocol added to the IND or a new investigator; other changes may be documented and communicated to sponsor for IND updating. | FDA Form 1572 FAQ. | Event-driven | P1/P2 depending on actual change and sponsor process |
| QUAL-001 | PI qualifications / CV or equivalent statement | All relevant investigator/site qualification requirements; specifically sponsor must obtain qualifications evidence under Part 312 for IND investigator | Locate CV/qualification statement; verify correct investigator identity; extract training, experience and document date; compare recency only to explicit sponsor/site policy; do not impose invented universal expiry. | 21 CFR 312.53(c)(2); ICH E6(R3) Appendix C includes relevant qualifications for investigators/sub-investigators*. | `expected_prestart` | P1 |
| QUAL-002 | Sub-investigator qualification records | Where sub-investigators perform trial duties / sponsor or site policy requires evidence | Match staff to identity/role; locate qualification evidence; evaluate according to role and relevant activities. | ICH E6(R3) Appendix C; investigator responsibilities in Annex 1 §2.3; 21 CFR 312.53(c) includes list of sub-investigators in the investigator statement. | `expected_prestart` | P1/P2 |

### 3.3 Personnel training, delegation and signatures

| ID | Record / check | Applicability | Candidate validation | Source basis | Pre-start status | Suggested initial priority |
|---|---|---|---|---|---|---|
| TRN-001 | Trial-specific training records | Personnel who need trial-specific training for assigned activities | Match person to training record; extract training subject, protocol version/material, completion date and evidence; compare against role/activity and current version where relevant. Avoid universal certificate expiration rule. | ICH E6(R3) Appendix C marks trial-specific training records*; Annex 1 §2.3.2. | `expected_prestart` | P1 for required activity before task; P2 when applicability uncertain |
| DEL-001 | Delegation of trial-related activities | Where activities are delegated and documentation is required by applicable policy/risk/activity | Match people, roles, tasks, dates and investigator authorization; compare delegation dates with training and planned activity. Treat documentation as proportionate; not every usual-care activity necessarily needs a formal DOA entry. | ICH E6(R3) Appendix C marks delegation documentation*; Annex 1 §2.3.3. | `expected_prestart` | P1 for critical duties without required evidence |
| SIG-001 | Signature/initials record | Where investigator/delegated-person signatures are used; Appendix C notes exception when only electronic signatures are used | Locate signature sheet or approved e-sign record; check required signer/date/initial fields; if electronic system evidence is external, mark `not_observed` rather than invalid. | ICH E6(R3) Appendix C: signature sheet documenting signatures/initials* unless only electronic signatures are used; C.2.1. | `expected_prestart` | P1/P2 depending on missing signature and affected record |
| TRN-002 | GCP / human-subject protection / role-specific training | When required by law, IRB, sponsor, institution, investigator role or protocol | Verify training record, topic, person, date and configured recency policy. Do not assume a universal certificate form or renewal interval. | ICH E6(R3) qualification/training principles; sponsor and institutional policies; local requirements. | `policy_configured` | P1/P2 per policy and activity |

### 3.4 Laboratories, tests and equipment

| ID | Record / check | Applicability | Candidate validation | Source basis | Pre-start status | Suggested initial priority |
|---|---|---|---|---|---|---|
| LAB-001 | Normal ranges for trial-related tests | Where relevant medical/lab/technical procedures or tests are included in the protocol | Locate applicable ranges; match laboratory and test/parameter; check document identity and effective date if provided; detect missing required parameters against configured protocol test list. | ICH E6(R3) Appendix C Essential Records Table. | Not asterisked in current table; applicability and milestone policy require review | P1/P2 based on whether site can safely/validly perform required test |
| LAB-002 | Lab certification/accreditation/validation evidence | Where required to confirm suitability of the tests/procedures used in trial conduct | Determine test and facility scope; match lab identity/address and credential scope; assess explicit expiration and effective dates; allow accepted alternative evidence where applicable. | ICH E6(R3) Appendix C says certification/accreditation or other documentation, including validation, “where required” to confirm suitability; may be pre-start (*). | `required_if_applicable` / `expected_prestart` | P1/P2; P0 only if legal/sponsor activation gate |
| LAB-003 | CLIA/CAP evidence | Only if applicable to the testing/facility and relevant jurisdictional requirements | Confirm which lab performs which tests and whether the applicable certification is required; check scope, facility and dates. | Requires separate CLIA/CAP and state-specific verification; institutional example (Penn) lists CLIA/CAP lab documents but is not universal law. | `required_if_applicable` | P1/P2 |
| EQP-001 | Maintenance/calibration evidence for important trial equipment | Equipment used for important trial activities; risk and procedure dependent | Match equipment ID/serial number to study/protocol/site inventory; inspect maintenance/calibration dates and next due/expiry dates; verify fit-for-purpose evidence. | ICH E6(R3) Appendix C Essential Records Table marks fitness-for-purpose records (e.g., maintenance/calibration) for equipment used for important trial activities*. | `expected_prestart` | P1/P2 according to affected procedure and activation gate |

### 3.5 Agreements and other startup records

| ID | Record / check | Applicability | Candidate validation | Source basis | Pre-start status | Suggested initial priority |
|---|---|---|---|---|---|---|
| AGR-001 | Financial arrangement between parties | Where applicable to the trial and responsible parties | Confirm appropriate agreement is executed and accessible; identify whether record resides in site binder, contract repository or sponsor TMF. | ICH E6(R3) Appendix C marks arrangement on financial aspects of trial*. | `required_if_applicable` / `expected_prestart` | P1/P2; depends on institution activation process |
| AGR-002 | Insurance statement | Where required | Check document, parties, coverage period and study relationship; verify against jurisdiction/sponsor/institution policy. | ICH E6(R3) Appendix C marks insurance statement*; also “where required” in institutional examples. | `required_if_applicable` / `expected_prestart` | P1/P2 |
| AGR-003 | Signed agreement between involved parties | Where parties (investigator/institution, sponsor, service providers, committees) have an agreement that should be documented | Check signatures, parties, study/site, effective date and scope; distinguish draft from executed. | ICH E6(R3) Appendix C marks signed agreement between involved parties* and gives examples. | `required_if_applicable` / `expected_prestart` | P1/P2 |
| OPS-001 | SIV completion and open actions | Where sponsor/institution/site workflow requires SIV before activation | Look for SIV report, attendee/training list and action log; check open actions against activation checklist. | Institutional operating example: Drexel ORI-613. | `policy_configured` | P1/P2; not inferred solely from binder files |
| OPS-002 | Local institutional approvals (IBC, radiation safety, EHS, privacy/third-party risk, etc.) | Only when triggered by study procedures, substances, facilities or institution policy | Require site-profile-declared approvals; verify approval scope/status/dates. | Local operational example: Drexel ORI-613; institution-specific. | `policy_configured` / `required_if_applicable` | P0/P1 per local policy and legal requirements |

## 4. Negative applicability requirements

These tests prevent the agent from inventing obligations.

| ID | Scenario | Expected behavior | Source basis |
|---|---|---|---|
| APP-001 | US IDE device study | Do not require FDA Form 1572; evaluate device investigator agreement under 21 CFR 812.43(c). | FDA 1572 FAQ; 21 CFR 812.43(c). |
| APP-002 | Non-IND drug study | Do not flag missing 1572 as a regulatory deficiency. Sponsor/site policy may separately request similar information. | FDA 1572 FAQ. |
| APP-003 | No protocol-required lab testing / no external lab | Do not require a CLIA certificate by default. Determine whether lab evidence is applicable. | ICH E6(R3) conditionality; specific lab regulations to be researched. |
| APP-004 | CV has an old document date but no configured refresh rule | Flag age as informational only or not at all; do not label expired. | No universal CV expiry period established by the reviewed sources. |
| APP-005 | GCP training certificate is older than an arbitrary two-year threshold, with no applicable renewal policy | Do not label expired. Apply only documented sponsor/site/local policy. | No universal renewal period established by the reviewed sources. |
| APP-006 | Equipment not used for important trial activities | Do not require calibration evidence under the proposed ICH equipment rule solely because the equipment exists on site. | ICH E6(R3) Appendix C wording is scoped to equipment used for important trial activities. |
| APP-007 | E-signature is used and a separate platform audit record exists outside the PDF | Do not treat the absence of a visible signature image as proof that the record is unsigned. Request trusted audit metadata or mark as not observable. | ICH E6(R3) Appendix C signature-sheet qualification; FDA electronic-records guidance. |

## 5. Canonical finding format

```json
{
  "finding_id": "IRB-001-001",
  "requirement_id": "IRB-001",
  "issue_type": "missing_or_unverified_approval",
  "severity": "P0",
  "confidence": 0.93,
  "applicability": "applicable",
  "status": "confirmed_missing",
  "summary": "No current documented IRB approval covering Protocol v2.0 was located.",
  "reasoning": "The study profile identifies Protocol v2.0 as current. The supplied approval evidence references Protocol v1.0 only.",
  "evidence": [
    {
      "document_id": "irb_approval_001",
      "path": "03_IRB/approval-letter.pdf",
      "page": 1,
      "field": "approved_protocol_version",
      "observed_value": "1.0",
      "source_text": "Protocol ABC-2026-001 Version 1.0"
    }
  ],
  "affected_entities": ["study:ABC-2026-001", "protocol:ABC-2026-001:v2.0"],
  "activation_impact": "Potential stop to trial initiation pending current applicable IRB approval; verify IRB status and local activation rules.",
  "recommended_action": "Obtain or confirm the current approval record and verify approved protocol/consent versions.",
  "review_required": true
}
```

The schema is illustrative. The final implementation should distinguish `confirmed_missing`, `not_found_in_supplied_binder`, `present_but_incomplete`, `expired`, `expiring`, `inconsistent`, `not_applicable`, and `unknown`.

## 6. Rule engine design notes

- Keep rule logic declarative and versioned; do not bury rules in prompts.
- Each rule must include source, source section, requirement class, applicability conditions, evidence requirements, milestone semantics and human-review behavior.
- Support `not_applicable`, `unknown`, `not_observed` and `not_in_supplied_scope` separately from `pass` / `fail`.
- Evaluate expiry against both audit date and relevant planned activity date.
- Use explicit document-specific expiry fields; never infer a validity period from document age unless an approved policy defines it.
- Compare versions semantically and by scope, not only text equality.
- Preserve raw extracted values and normalized values to make entity matching auditable.
- A low-confidence extraction should lead to a review finding, not a confident negative assertion.
- If the record may reside in another repository, report “not found in supplied binder” rather than “does not exist.”
- Never equate passing the binder checks with full site activation.

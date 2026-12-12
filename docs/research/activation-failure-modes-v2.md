# Activation failure modes v2: catalog, realism gaps and the final 20-binder plan

Status: research note, 2026-12-12, branch `harder-binders`. Nothing was generated. Holdout data and `runs/` were not read.

Builds on `verified/failure-modes.md` (FM-01..20, FP-01..19), `verified/synthetic-realism-review.md` (C1..C14, §5), `failure-scenarios.md` and `dataset-v3.md`. IDs from those notes are reused, not repeated. New ids here: `N-xx` (failure mode), `T-xx` (benign trap), `G-xx` (realism gap), `W-xx` (world rule).

**Evidence tags.** `[F]` source fetched and read this session. `[S]` search snippet only, treat as a lead. `[K]` regulation or practice known to the author and not re-fetched. `[obs]` seen in the generated binders (`data/hard/hard-03`, `-05`, `-07`) or in code. `[judgment]` author reasoning. No source gives defect prevalence per document type (same finding as `verified/failure-modes.md` §0.5), so frequency is qualitative: H / M / L means "recurs across sources", not a measured rate.

## 0. What the research adds

1. Start-up time is dominated by contracting, IRB and amendments, not by document collection. Pre-activation amendments add 4-6 weeks at most sites and 10+ weeks at about 20% of sites (AACI 2026 white paper citing Tufts CSDD) [S, A1]. A document-only audit therefore earns its keep by catching the version and date dependencies an amendment creates, not by counting missing forms.
2. Single-IRB reliance moves work from "get an approval letter" to "show this site is covered and the local institution agreed": a reliance agreement or acknowledgement, a site list on the approval, and a site-customized ICF the sponsor and sIRB both approved [F: FDA 2022 proposed rule via search, S, A2, A3]. The generator has only central IRBs and no such documents.
3. Many real requirements are conditional on a study feature the protocol states in prose: shipping on dry ice (IATA training, 24-month validity) [S, A4], research-only radiation (radiation safety committee before final IRB approval) [S, A5], Schedule II-V study drug (DEA registration that lists the shipping address) [S, A6], non-waived tests (CLIA certificate type) [S, A7], pediatric subjects (assent and parental permission approvals) [S, A8], devices (investigator agreement instead of 1572) [S, A9]. The audit must read the protocol to learn which apply. This is the best place for a document-only auditor to be tested, and it is also where naive LLM auditors over-flag.
4. ICH E6(R3) 2.3.1-2.3.3 lets documentation of delegation be "proportionate to the significance" of the activity and says it "may not be required" for clinical-practice activities [F, A10]. The rule that qualification must precede delegation (2.3.2) is the backbone of the delegation and training family.
5. Part 11: signed electronic records must show the signer's printed name, date and time of signing and the meaning of the signature; a finger or stylus signature is handwritten, not electronic; a retained copy that replaces an original should be a certified copy with the date and time it was created (Q3, Q24-Q26 of the Oct 2024 final Q&A) [F, A11]. This is checkable from a rendered signature block, but system validation is out of scope.

## 1. Failure-mode catalog

Columns. **Freq/cost**: how often the source family reports it and what it blocks. **Detect**: S single document, X cross-document, T temporal, P protocol-prose conditional. **Scope**: IN document-only audit, COND in scope only if the binder holds the evidence, OUT. **Status**: M = modelled today (defect and check), P = partial, N = new. **Build**: C cheap (template or rule), M moderate, E expensive.

### 1.1 Existing modes, with the nuance that makes them hard (not new, listed for the matrix)

| Id | Nuance to exploit | Status |
|---|---|---|
| FM-01..04 | Amendment letters carry no expiry; initial/continuing letter does. Conditional letter later superseded by final letter. | M (`irb_*`, `conditional_before_final`) |
| FM-05..07 | New sub-I after 1572 (M), signer mismatch (M), wrong protocol (M), former PI (M). Signed-but-undated and OMB-expired variants are missing. | M / N-02, T-02 |
| FM-09..12 | Timing at the edge: authorization date vs start, license expiring on activation day, training after delegation. | M (`hard-03`) |
| FM-14..17 | Lab alias, other address, central vs local lab, ranges for another lab, buried equipment. | M (`hard-04/07`) |

### 1.2 New failure modes

| Id | Failure mode | Why it happens in practice | Freq/cost | Detect from documents | Scope | Status / proposed check (tier) | Build | Source |
|---|---|---|---|---|---|---|---|---|
| N-01 | Site relies on an external IRB but the binder holds no reliance agreement or institutional acknowledgement | sIRB mandate; local HRPP review of institutional requirements is a separate step | H, blocks activation | X: IRB letter names an external IRB, no reliance or joinder document | COND | `irb.reliance_missing` (P1) | M | A2, A3 [S] |
| N-02 | 1572 signed but undated, or date precedes the protocol version it commits to | Item 10/11 mix-up; PI signs template early | M, P1 | S + T | IN | `form1572.unsigned` (existing), new defect `form1572_undated` | C | A12 [F: FDA 1572 FAQ via prior note R17] |
| N-03 | Site-customized ICF differs from the IRB-approved master (local language added, version string `2.0-SiteA`) and the approval lists only the master | sponsor must approve each custom ICF before sIRB approves it | H, delays enrolment | X: ICF version vs approved list | IN | `irb.consent_version_not_approved` (existing), new defect `consent_site_variant` | M | A13 [S] |
| N-04 | ICF page missing or footer "Page x of y" gap; HIPAA authorization absent | scan/merge errors; stamped copies printed from portal | M | S: page numbering | IN | `consent.pages_incomplete` (P1) | M | WCG stamp practice (prior note) [F], 21 CFR 50.25 [K] |
| N-05 | ICF stamp expiry earlier than the IRB's current continuing-review expiry, or earlier than activation | stamped copy printed before continuing review; not re-stamped | M | X + T | IN | `irb.consent_stamp_expired` (P2) | C | WCG practice [F prior note] |
| N-06 | Delegation start precedes the person's GCP completion (qualification after delegation) | staff onboarded before CITI is finished | H | X + T | IN | `training.gcp_after_delegation` (P2) | C | E6(R3) 2.3.2 [F, A10] |
| N-07 | Activity dated after the person's delegation end date (training row, SIV attendance, sub-I on 1572 list) | turnover; logs not closed | M | X + T | IN | `delegation.activity_after_end` (P2) | C | Advarra, NCI (prior note R13, R16) [F] |
| N-08 | GCP certificate is not GCP (CITI "Human Subjects Research" or HIPAA course filed as GCP) | look-alike course names | M | S | IN | existing `training.gcp_missing` (P1); new defect `gcp_wrong_course` | C | NIH GCP policy (prior R24) [F] |
| N-09 | Dry-ice or biospecimen shipping delegated with no IATA dangerous-goods certificate, or certificate older than 24 months | protocol says "ship on dry ice"; CRC or lab tech assigned | M | P + X + T | COND | `training.shipping_missing` / `training.shipping_expired` (P2) | M | A4 [S] |
| N-10 | Site lab holds a Certificate of Waiver but the protocol requires non-waived tests | cert type follows highest complexity performed | M | P + X | COND | `lab.certificate_type_insufficient` (P1) | M | A7 [S] |
| N-11 | Normal ranges omit an analyte the protocol uses for eligibility or safety | ranges sheet is a generic panel | M | P + X | IN | `lab.normal_ranges_incomplete` (P2) | C | UNC list (prior R14) [F] |
| N-12 | Calibration certificate states FAIL / out of tolerance, or "as found" outside limits, but asset listed in service | cert filed without reading | M | S | IN | `equipment.calibration_failed` (P2); `passed` already in `EquipmentCalibration` | C | A2LA (prior W3) [F] |
| N-13 | Protocol procedure implies equipment the inventory lacks (blood pressure at screening, plasma processing, -70 C storage) | requirements buried in procedures | H (extraction misses on hard-02) | P + X | IN | existing `equipment.calibration_missing` once the world lists the asset as required | M | E6(R3) App C [F]; learnings |
| N-14 | Temperature log shows an excursion with no note to file or deviation, or entries before the logger was delegated | logs filed unread | M | S + X | COND (needs log in binder) | `equipment.excursion_unresolved` (P2) | M | [judgment]; `[obs]` hard-03 logs initialled "TS" from 2026-10-01, delegation starts 2026-10-30 |
| N-15 | PI change cascade: old 1572 kept, no IRB acknowledgement of PI change, new PI lacks FDF/GCP, DOA row for former PI has no end date | PI leaves mid-start-up | H, blocks | X + T (chain) | IN | existing checks + `irb.pi_change_not_acknowledged` (P1); grouped root cause | M | ACRP (prior R15) [F]; FAQ 7 [F] |
| N-16 | License status is not "Active" (probation, delinquent, restricted) although the expiry date is in the future | printout read only for the date | L-M | S | IN | `license.not_active` (P1) | C | MBC verification sample (prior W4) [F] |
| N-17 | Financial disclosure for another protocol, or "Yes" interest with no attached statement | form reused across studies | M | S + X | IN | `financial_disclosure.protocol_mismatch` (P2), `.interest_unexplained` (P2) | C | 21 CFR 54; FAQ 35 [F prior] |
| N-18 | IB new edition issued, IRB acknowledged it, no PI receipt on file (or receipt for old edition) | IB receipt not a typical filing habit | M | X | IN | `ib.receipt_missing` (P3) | M | E6(R3) App C [F] |
| N-19 | Header or footer version differs from title page (protocol v2.0 title, running header v1.0) | cut-and-paste amendments | M | S | IN | `document.header_version_mismatch` (P2) | M | EMA IWG version/date finding (prior R10) [F] |
| N-20 | E-signed record lacks printed name, date/time or meaning; or retained copy with no certification statement | signature widget exports omit fields | M | S | IN (manifestation only) | `signature.manifestation_incomplete` (P2) | E | A11 [F] |
| N-21 | Research-only radiation (DXA, CT) with no radiation safety committee approval or radiation language in ICF | local ancillary review | M, delays IRB | P + X | COND | `ancillary.radiation_review_missing` (P2) | M | A5 [S] |
| N-22 | Controlled-substance study drug, DEA registration missing, expired or for another address | registration is site and address specific; state licence also needed | M, blocks IP shipment | P + X + T | COND | `ancillary.dea_registration_invalid` (P1) | M | A6 [S] |
| N-23 | Pediatric study: assent or parental-permission form not on the IRB approval | age-tiered forms | M | P + X | COND | `consent.assent_not_approved` (P0) | M | A8 [S] |
| N-24 | Device study (IDE): no signed investigator agreement or IRB approval before shipment; 1572 absent is correct | wrong module applied | M | P + S | COND | new profile `ide`; `ide.agreement_missing` (P1) | E | A9 [S] |
| N-25 | Stale DOA copy filed beside the current log; two logs disagree | version control | M | X | IN | `document.superseded_filed_as_current` (P2) | M | FP-19 |

Out of scope for a document-only audit (state in reports as "not assessed"): contract and budget status, system validation behind e-signatures, whether a signature image is genuine, whether a reliance agreement was actually executed at the institution, coverage analysis, IP receipt.

### 1.3 Benign traps to add (each pairs with a defect so precision is measured)

| Id | Trap | Pairs with | Status | Build |
|---|---|---|---|---|
| T-01 | Sub-I added after 1572; sponsor notified by note to file; no new 1572 (FP-04) | `staff_turnover`, N-15 | N | M |
| T-02 | 1572 past its OMB expiration printed (FP-01) | N-02 | N | C |
| T-03 | Editorial amendment not yet IRB-approved (FP-17) | `amendment_pending` | N | M |
| T-04 | Non-FDA minimal-risk study: IRB letter says continuing review not required, no expiry [K 45 CFR 46.109(f)] | `irb_continuing_review_missing` | N | C |
| T-05 | Satellite or contract lab absent from Section 4 (FP-06) | `form1572_drop_lab` | N | C |
| T-06 | Waived point-of-care tests (urine dipstick, glucose) on a Certificate of Waiver | N-10 | N | C |
| T-07 | Central lab CLIA/CAP held by sponsor, binder has a pointer memo | `drop_lab_certificates` | N | M |
| T-08 | Lab moved; CMS address-change letter filed | `lab_certificate_other_address` | N | M |
| T-09 | License expires before activation but renewal receipt is filed | `license_expiring` | N | M |
| T-10 | ICH E6(R2) or refresher GCP certificate at a US site (FP-16) | N-08 | N | C |
| T-11 | CV unsigned and sponsor policy off (FP-02); needs a policy toggle in `AuditContext` | `unsign_cv` | N | M |
| T-12 | Rotating resident or research nurse not in Section 6 (FP-07) | `form1572_drop_subi` | P | C |
| T-13 | DOA entry awaiting PI initials 3 days (FP-18) vs 40 days | `delegation_authorized_late` | N | C (needs age gate, tier P3 vs P1) |
| T-14 | Voluntary unsigned 1572 template in a non-IND study | `drop_1572` | N | C |
| T-15 | Temperature excursion resolved by a note to file and deviation | N-14 | N | M |
| T-16 | CT scan performed as standard of care, protocol states so; no RSC needed | N-21 | N | C |
| T-17 | Approved Spanish ICF translation filed beside English | N-03 | N | M |
| T-18 | Hyphenated surname, nickname, suffix (Robert / Bob, Jr.) | `staff_name_mismatch` | P | C |
| T-19 | Mixed date formats by issuer, with context that makes each unambiguous | any date check | N | M |

## 2. Realism gaps

"Naive FP" = a plain LLM auditor likely reports it as a finding. Under the v3 scoring rules these are adjudicated as generator artifacts, so each one costs adjudication time and may contaminate precision.

| Id | Gap | Evidence | Fix | Cost | Naive FP |
|---|---|---|---|---|---|
| G-01 | Protocol procedures do not imply equipment. BP eligibility limits and a vital-signs task exist, no BP monitor in the inventory or calibrations (hard-03/05/07). hard-03 freezes plasma aliquots with no centrifuge in the inventory (hard-05/07 have one) | [obs] protocol text, inventories; `backlog.md` | one `EQUIPMENT_FOR_PROCEDURE` table drives both protocol text and inventory; validator (W-01) | C-M | Yes, high. It is a true finding the labels do not carry |
| G-02 | IRB is always central; no local IRB, no site list on the letter, no reliance document, roster is a stub ("available on request") | [obs] hard-07 roster; `CENTRAL_IRBS` | Profile flag `irb_kind`; add letter variant with site list, reliance letter, real roster | M | Roster stub: yes |
| G-03 | 52 of 60 documents are one page; everything is born-digital text; no images | [obs] | ICF and IB long form (reuse `longform.py`); one scanned-image 1572 as a late item | M for long docs, E for images | No |
| G-04 | Signatures are extractable text; no e-sign certificate page, no image-only signature | prior review §1; [obs] | W-08 signature profile per sponsor style | M-E | Yes if signature text is absent |
| G-05 | Noise documents are identical across binders (same 11 filenames and contents) | [obs] hard-03/05/07 | draw a seeded subset per sponsor style; vary content | C | Pattern-learners, not LLMs |
| G-06 | Noise documents contradict the world: temperature log initials "TS" from 2026-10-01, before the first delegation start (2026-10-30); screening log header-only; shipment notice and welcome letter are one-liners | [obs] | initials drawn from delegated staff; dates after relevant delegation start (W-06); log content from the manifest | C | Yes (initials, empty screening log) |
| G-07 | Missing document types: reliance agreement, IB receipt, IATA certificate, DEA registration, radiation approval, training matrix, lab director CV, note-to-file family, pharmacy/shipping manual | prior review §3 | add `DocType`s and catalog rows with applicability rules (W-07) | M each | n/a |
| G-08 | No conditional-requirement flags in the profile besides IND: dry-ice shipping, radiation, controlled substance, pediatric, device | `BinderSpec.under_ind` only | `Profile` model (W-07) | M | Yes. Auditors over-apply universal requirements |
| G-09 | Protocol is 8 pages and content does not constrain facts (title says "Adults", some prose contradicts) | [obs] hard-03 protocol; learnings (Sonnet flagged contradictory prose) | lock corpus prose to the manifest; keep `corpus.py` screen | M | Yes |
| G-10 | CLIA certificate always one type; no waiver/compliance/accreditation distinction; state prefix random (prior review §1) | prior review | add `cert_type`, state prefix from site state | C-M | n/a |
| G-11 | Sponsor style is only a folder template. Real sponsors differ in naming, numbering (ICH E6 App C index, eTMF zones), date format, signature convention, which docs they supply | [obs] `layouts.py` | bundle style = layout + naming + date format + signature style + supplied docs (W-09) | C-M | No |
| G-12 | Career and name realism: role-inconsistent CVs, license issue dates fitting no career, Faker names (prior C12, §1) | prior review | re-verify; seeded role careers | C | Yes (pharmacist who was an attending) |
| G-13 | Calibration and inventory carry no serial/model, so mislabelled assets cannot be reconciled | prior review; `EquipmentCalibration.serial_number` now exists | print serial on both; relabel trap becomes decidable | C | Yes |
| G-14 | Dates are one format per binder; no ambiguity, no per-issuer formats | prior review | T-19 | M | No |
| G-15 | CRC and pharmacist are not in 1572 Section 6 by design; no binder tests a CRC who performs eligibility | prior review | T-12 and a defect variant | C | Yes |

## 3. The 20-binder plan

IDs `F01..F20` are proposals for the final set. Split: 14 dev, 6 holdout. Layout names: existing `florence`, `nih`, `flat`; new proposed `ich-index` (numbered by ICH E6 Appendix C sections), `etmf` (zone folders, sponsor supplies the structure), `by-person` (site-built, one folder per staff member). Site size: S = 4-5 staff, M = 8-10, L = 14+. Defect names without "(new)" exist in `defects.py`; "(new)" ones need work (see section 4).

Families: **A** IRB and approval scope, **B** investigator identity and 1572, **C** credentials and time, **D** delegation, training and turnover, **E** lab and equipment, **F** conditional requirements and ancillary approvals, **G** document integrity and signatures.

| Id | Split | Family | Conditions (IND, IRB, layout, size) | Defects | Benign traps | Why it is hard |
|---|---|---|---|---|---|---|
| F01 | dev | E | IND, central, `nih`, S | `drop_calibration:bp_monitor` (needs target kind), `ranges_missing_analyte:central_lab` (new), `lab_certificate_type_insufficient:local_lab` (new) | T-06 waived POC tests, T-05 satellite lab, `lab_alias:central_lab` | Each requirement is stated in protocol prose only; needs protocol-to-equipment and protocol-to-test reasoning (N-10, N-11, N-13) |
| F02 | dev | clean | IND, central, `florence`, M | none | T-01 sub-I note to file, T-02 OMB-expired 1572, T-03 editorial amendment, T-10 R2 GCP, T-11 CV policy off, T-07 central CLIA memo, `name_variants`, `departed_staff`, `superseded_normal_ranges` | Everything looks wrong and nothing is. Baseline false-positive measure for the new explanatory documents |
| F03 | dev | B | IND, central, `flat`, M | `pi_change` composite (new: old 1572 kept, former-PI DOA row without end date, no IRB acknowledgement of PI change, new PI FDF missing) | former PI's CV filed as archive, `staff_name_variants:coordinator` | One root cause, several symptoms; root must rank first. Chronology must be coherent (prior C6) |
| F04 | dev | A | non-IND, **sIRB with reliance**, `nih`, L | `reliance_missing` (new), `irb_site_list_omits_site` (new), `consent_site_variant` (new) | `irb_other_site_letter`, `conditional_before_final`, T-17 Spanish ICF | Three IRB-scope problems that look like normal sIRB paperwork. No 1572, IB or FDF is due |
| F05 | dev | G | IND, central, `florence`, M | `consent_page_missing` (new), `icf_stamp_expired` (new), `header_version_mismatch:protocol` (new) | `misleading_1572_filename`, superseded ICF, `gcp_without_expiry` | Long documents; version evidence sits in footers. Context-length test |
| F06 | dev | D | IND, central, `nih`, L | `staff_turnover`, `activity_after_end:nurse` (new), `gcp_after_delegation:coordinator` (new), `delegation_authorized_late:subi` | T-01 on a second newcomer (note filed, so no finding), T-12 rotating resident, `departed_staff` | A paired twin inside one binder: one newcomer flagged, one not. Dates all within days of each other |
| F07 | dev | C | IND, central, `flat`, M | `license_not_active:pi` (new), `gcp_wrong_course:nurse` (new), `lab_certificate_expiring:local_lab`, `calibration_due_soon:asset1` | T-09 renewal receipt, `gcp_without_expiry`, T-13 DOA pending 3 days | Status text, course title and renewal evidence outweigh dates |
| F08 | dev | F | IND, central, `ich-index`, L | `dea_registration_invalid` (new, address differs from site), `shipping_missing:lab_technician` (new), `drop_normal_ranges:local_lab` | T-16 CT as standard of care, T-08 CMS address letter on another lab | Conditional requirements read from protocol prose (Schedule II drug, dry-ice shipping); new document types |
| F09 | dev | A | IND, **local institutional IRB**, `flat`, S | `consent_amendment_not_approved`, `irb_continuing_review_missing`, `training_before_amendment_approval:nurse`, `ib_receipt_missing` (new) | T-03 editorial amendment, `trained_on_approval_day`, `superseded_protocol` | Local IRB letter format and numbering differ from central; amendment chain with an IB edition |
| F10 | dev | B | IND, central, `nih`, M | `form1572_undated` (new), `form1572_wrong_protocol`, `form1572_drop_lab:local_lab`, `financial_disclosure_wrong_protocol:subi` (new) | `unsigned_1572_copy`, T-05, T-12 | Four defects on or around one form; two must not be reported as the same finding |
| F11 | dev | E | IND, central, `florence`, S | `calibration_failed:asset0` (new), `calibration_wrong_asset:asset1`, `temperature_excursion_unresolved` (new), `ranges_wrong_lab:central_lab` | T-15 excursion resolved by note, `superseded_normal_ranges:local_lab`, relabelled asset with matching serial | Serial and note-to-file reasoning; wrong-asset vs relabelled-asset twin |
| F12 | dev | G | IND, central, `etmf`, M | `esign_manifestation_incomplete:1572` (new), `drop_protocol_sig`, stale DOA copy beside current (new) | scanned wet-ink 1572 with certified-copy stamp (E, deferred), DocuSign certificate page, `misleading_1572_filename` | Signature and copy provenance. Cut or reduce if image rendering is not funded |
| F13 | dev | F | IND, sIRB, `by-person`, M | `assent_not_approved` (new), `radiation_review_missing` (new) | T-16 style standard-of-care imaging, T-17 translated assent form | Pediatric and radiation modules; approved forms list must be compared per age tier |
| F14 | dev | D | **non-IND** investigator-initiated, local IRB, `by-person`, S (3 staff) | `task_outside_role:nurse`, `drop_gcp:coordinator`, `delegation_authorized_late:subi` with 40-day age (P1) , `stale_cv:pi` under policy | T-14 voluntary 1572 template, T-04 no continuing review, T-13 3-day pending twin | No 1572, IB or FDF; small team makes one wrong inference decisive |
| F15 | hold | clean | non-IND, central, `etmf`, M | none | different instances: T-12, T-06, T-08, T-18, T-19, T-14 | Clean false-positive check in an unseen layout |
| F16 | hold | E | IND, central, `ich-index`, M | `drop_calibration:centrifuge`, `ranges_missing_analyte:local_lab` (new), `calibration_failed:asset2` (new) | T-06, T-15, `lab_alias:local_lab` | Same classes as F01/F11 on different assets and labs |
| F17 | hold | B | IND, **sIRB with reliance**, `flat`, L | `pi_change` composite on a different PI, `reliance_missing`, `form1572_undated` | T-01, `irb_other_site_letter` | Combines B and A classes seen separately in dev |
| F18 | hold | D | IND, central, `florence`, L | `staff_turnover`, `activity_after_end:coordinator`, `gcp_wrong_course:pharmacist`, `gcp_after_delegation:nurse` | T-01 twin, T-13, `departed_staff:coordinator` | Turnover instance with different roles and layout |
| F19 | hold | G/A | IND, local IRB, `nih`, M | `icf_stamp_expired`, `consent_page_missing`, `irb_conditional_amendment`, `header_version_mismatch:consent` | T-03, T-17, `conditional_before_final` | Integrity plus IRB-scope classes seen in F05/F09 |
| F20 | hold | F/C | IND, central, `by-person`, L | `dea_registration_invalid` (expired), `shipping_expired` (24-month), `license_not_active:subi`, `radiation_review_missing` | T-09, T-16, T-10 | Conditional requirements and credential status; classes from F07/F08/F13 |

**Balance.** Primary family counts: A 3 (F04, F09, F19), B 3 (F03, F10, F17), C 1 plus half of F20, D 3 (F06, F14, F18), E 3 (F01, F11, F16), F 2 plus halves, G 3 (F05, F12, F19 half). Clean 2 (F02, F15). No family has more than three binders.

**Holdout coverage rule.** Every defect class in F15..F20 appears in dev with a different target person, lab, asset or layout: reliance (F04), `pi_change` (F03), undated 1572 (F10), turnover/activity-after-end/GCP-after-delegation (F06), wrong-course GCP (F07), DEA and shipping (F08), radiation (F13), stamp and page gaps (F05), conditional amendment (F09 amend chain; `hard-07` for conditional), calibration failure and equipment (F01, F11). The only holdout defect with no dev twin is `dea_registration_invalid` as "expired" (dev has "wrong address"); both share the document type and check.

**Cut order if budget forces it.** Drop F12 (images and e-sign), then F13 (pediatric), then F08's DEA piece. Keep F01, F02, F03, F04, F06 as the core.

## 4. Build sequence and generator rules

### 4.1 Generator changes first (no binder yet)

| Id | World rule | Prevents | Cost |
|---|---|---|---|
| W-01 | `EQUIPMENT_FOR_PROCEDURE`: every procedure phrase the protocol prints (blood pressure, vital signs, body weight, plasma processing, -70 storage, ECG, IP refrigeration) maps to an `EquipmentKind`; validator checks protocol text vs `required_equipment` vs inventory vs delegated task code (J vitals implies a BP monitor) | G-01, unlabelled true findings | M |
| W-02 | Protocol lab list drives ranges analytes and lab roles; ranges analytes must cover every protocol safety and eligibility test unless a defect removes one | N-11 contamination | C |
| W-03 | Task-code prerequisite table: shipping needs IATA, investigator-only tasks need license, prescribing needs license plus 1572 listing | N-06, N-09 | C |
| W-04 | Defect `touches` declaration (document slot plus subject). A lint asserts that two defects, or a defect and a trap, never touch the same slot and subject (known bad pairs in `learnings.md`: IRB-missing with consent, lab alias with lab address, missing certificate with expired certificate) | unobservable defects | C |
| W-05 | Chronology validator extended: delegation end >= start; no record dated after delegation end unless defect; initials in logs belong to delegated staff on or after their start; ICF stamp expiry >= activation unless defect; PI-change order (old 1572 date <= change date <= new PI start) | C2-C9 class, G-06 | M |
| W-06 | Noise documents are generated from the manifest, never free text; dates and initials draw from delegated staff | G-05, G-06 | C |
| W-07 | `Profile` flags (ind, irb_kind, population, controlled_substance, research_radiation, ships_specimens, device) drive both the document catalog and the builder; the clean world must equal the catalog (replay already checks findings) | universal-requirement drift (AGENTS.md rule) | M |
| W-08 | Signature profile per sponsor style: wet text, typed `/s/`, e-sign block with name, timestamp and meaning | N-20, G-04 | M |
| W-09 | Sponsor style bundle (layout, naming, date format, signature style, supplied noise documents) chosen as one unit | G-11 | C |
| W-10 | Window separation: warning windows (90 days) and "valid today" cases must not overlap an unintended defect or trap; assert each unintended date is outside every window | prior C13 | C |
| W-11 | Name and path uniqueness including nicknames and hyphen variants; role-consistent careers | G-12, prior C1 | C |
| W-12 | Age gate on delegation authorization: pending age is a world field, checks tier by age (P3 up to 30 days, P1 after) | T-13, FP-18 | C |

### 4.2 Order

| Step | Build | De-risks |
|---|---|---|
| 0 | W-04, W-05, W-02, W-06, W-12 (tests only, no new binder) | Every later binder; catches generation bugs before any LLM run |
| 1 | **F01** (E, nih) | W-01 and W-03; the protocol-to-equipment and protocol-to-test mapping used by F08, F11, F16, and the BP monitor gap the backlog already names |
| 2 | **F02** (clean) | The explanatory-document machinery (note to file, renewal receipt, CMS letter) that T-01..T-19 reuse; first false-positive baseline |
| 3 | **F03** (PI change) | Chronology rules (W-05) and the grouped-root-cause expectations |
| 4 | **F04** (sIRB reliance, non-IND) | W-07 profile flags and `irb_kind`; reused by F13, F17, F19 |
| 5 | **F06**, **F14** | Turnover, delegation age gate, small non-IND site |
| 6 | **F05**, **F10**, **F09**, **F07**, **F11** | Long-form ICF/protocol footers, 1572 variants, local IRB, status/text defects |
| 7 | **F08**, **F13** | New conditional document types (DEA, IATA, radiation, assent) |
| 8 | **F12** | Signature and image rendering (W-08), deferred and optional |
| 9 | Holdout **F15..F20** | Built last, from the same modules, with different seeds and targets; generate and freeze without reading results |

### 4.3 Checks needing a decision before building

- Tier for N-09/N-22: pre-IP-shipment gates (P1) or pre-first-patient (P2). Recommendation above follows the research tiers (`verified/failure-modes.md` §3).
- `signature.manifestation_incomplete` and `consent.pages_incomplete` need extraction fields (signature meaning/time, page "x of y") before they can be audited; add them to `documents.py` first.
- `lab.certificate_type_insufficient` needs a small test-to-complexity table; keep it to eight analytes plus waived POC examples to avoid inventing CLIA categorization.
- A binder expected to be "clean" must still pass `validate.py` and provenance checks; adjudicate any unlabelled finding it draws (`data/adjudications.tsv`) before freezing the holdout.

## 5. Sources

| Key | Source | Tag |
|---|---|---|
| A1 | AACI, Accelerating Clinical Trial Activation white paper, June 2026. https://www.aaci-cancer.org/Files/Admin/2026-June-AACI-White-Paper-Accelerating-Clinical-Trial-Activation.pdf | S |
| A2 | FDA, Institutional Review Boards; Cooperative Research, proposed rule, 87 FR 58752 (28 Sep 2022). https://www.govinfo.gov/content/pkg/FR-2022-09-28/html/2022-21089.htm | S |
| A3 | SMART IRB reliance timing study, Clin Trials 2019. https://journals.sagepub.com/doi/full/10.1177/1740774519832911 | S |
| A4 | IATA, Infectious Substances Transport course (certificate valid 24 months). https://www.iata.org/en/training/courses/infectious-substance-transport/dgc009veen01/en/ ; Penn EHRS shipping training. https://ehrs.upenn.edu/health-safety/shipping/training-requirements | S |
| A5 | UNC OHRE SOP 4101 Research Involving Radiation. https://policies.unc.edu/TDClient/2833/Portal/KB/Article/132259/Office-of-Human-Research-Ethics-SOP-4101-Research-Involving-Radiation ; Weill Cornell human research radiation safety. https://research.weill.cornell.edu/compliance/human-subjects-research/radiation-safety-committee-rsc/human-research-radiation-safety | S |
| A6 | Emory, controlled substances registration. https://rcra.emory.edu/oric/controlled-substances/registration.html ; sponsor protocol example NCT05283304. https://cdn.clinicaltrials.gov/large-docs/04/NCT05283304/Prot_SAP_000.pdf | S |
| A7 | CMS, How to obtain a CLIA certificate. https://www.cms.gov/regulations-and-guidance/legislation/clia/downloads/howobtaincliacertificate.pdf ; CDC, Waived tests. https://www.cdc.gov/labquality/waived-tests.html | S |
| A8 | 21 CFR 50 Subpart D. https://www.law.cornell.edu/cfr/text/21/part-50/subpart-D | S |
| A9 | FDA, IDE responsibilities. https://www.fda.gov/medical-devices/investigational-device-exemption-ide/ide-responsibilities ; investigators' responsibilities. https://www.fda.gov/medical-devices/investigational-device-exemption-ide/investigators-responsibilities-significant-risk-device-investigations-nov-1995 | S |
| A10 | ICH E6(R3) Step 4, 2.3.1-2.3.3 and Appendix C. https://database.ich.org/sites/default/files/ICH_E6%28R3%29_Step4_FinalGuideline_2025_0106.pdf | F |
| A11 | FDA, Electronic Systems, Electronic Records and Electronic Signatures in Clinical Investigations: Q&A (Oct 2024), Q3, Q24-Q26. https://www.fda.gov/media/166215/download | F |
| A12 | FDA, 1572 FAQ (2010). https://www.fda.gov/media/78830/download (read in the prior note as R17) | F (prior) |
| A13 | Advarra, informed consent streamlining and sIRB site-specific ICF review. https://advarra.com/?p=49517 | S |
| A14 | Prior notes: `verified/failure-modes.md` references R1-R38 (Tufts CSDD, MHRA, EMA, NCI, ACRP, Advarra, UNC) | F/S as tagged there |

Items tagged `[K]` (45 CFR 46.109(f), 21 CFR 50.25, 21 CFR 54) were not re-fetched; verify before they become checks. The claim that sIRB reliance paperwork is the site's activation gate is supported only by search snippets and an FDA proposed rule that may not be final.

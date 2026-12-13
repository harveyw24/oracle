# Binder complexity research (2026-12-13)

Purpose: material to make the benchmark harder in realistic ways. Part A: candidate binder issues. Part B: trial-type matrix. Part C: realism pass from public binder templates. Near-miss traps follow Part B.

Evidence labels:
- **[F]** the primary text was fetched and read this session (eCFR API renderer, or a PDF/DOCX opened and text-extracted).
- **[S]** only a web-search snippet was seen. Treat as a lead.
- **UNVERIFIED** a claim from general knowledge, or a pinpoint I could not confirm against a primary source.

Already in the repo, so not re-proposed (from `definitions.py`, `synth/defects.py`): CV missing/unsigned/stale; license missing/expired/wrong state; financial disclosure missing; GCP and protocol training (missing, expired, outdated version, before delegation, before IRB approval); delegation log missing, PI authorization missing, authorized late, task outside role; 1572 missing/unsigned/former PI/missing sub-I/missing lab/wrong IRB/wrong protocol/signer mismatch; IRB approval missing/expired/wrong site/old protocol version/consent version/conditional/amendment pending; lab CLIA certificate and normal ranges (missing, incomplete, wrong lab, superseded); equipment calibration; IB missing; protocol/signature missing; staff name mismatch; start-up records (Appendix C).

Not yet covered anywhere in the repo: IB version acknowledgement, DOT/IATA shipping training, IP accountability (DARF) logic, temperature excursions, units in reference ranges, sIRB reliance, financial-disclosure content or timing, any non-IND trial type, and severity grading of late delegation.

---

## Part A. Ranked candidate issues

Difficulty is the estimated difficulty for an LLM auditor (1 = easy, 5 = hard). Applies-to codes: IND = IND drug, IDE-SR = significant-risk device, IDE-NSR = nonsignificant-risk device, EXM = IND-exempt drug, NIH = NIH-funded/Common Rule, ALL = any.

| # | Issue | Concrete violation | Evidence documents | Subtlety | Applies to | Citation | Diff. |
|---|---|---|---|---|---|---|---|
| 1 | DOT/IATA shipping training lapsed for a specimen shipper | A staff member delegated "specimen processing/shipping" has hazmat training older than the recurrence interval on the activation date, or has a record with no test/certification line. | Delegation log (shipping task), training log or certificate, shipping SOP, date arithmetic | Conditional on task. Recurrence is 3 years under 49 CFR but 24 months under IATA for air shipments (IATA 24 months is UNVERIFIED here). Staff who never ship are exempt. Training record must carry a "trained and tested" certification. | ALL with shipped specimens | 49 CFR 172.704(c)(2), (d) [F]: https://www.ecfr.gov/current/title-49/part-172/section-172.704 | 4 |
| 2 | IB version not acknowledged by the PI | Sponsor issued IB v5; the file holds a PI acknowledgement or signature page for v4 only, or the IB tab has v5 with no acknowledgement. | IB (version/date), IB signature page, sponsor transmittal | Cross-document version reasoning. Marketed-drug studies may use a package insert instead (not a violation). The IB has no single dated acknowledgement rule in the CFR. | IND (not EXM-marketed, not device) | NCCIH tab guidance [F]: amended IB or package insert must be filed (https://files.nccih.nih.gov/s3fs-public/CR-Toolbox/Regulatory_Binder_Guidance_and_Tabs_ver2_07-17-2015.pdf). Sponsor duty to update investigators: 21 CFR 312.55(b) UNVERIFIED pinpoint. | 3 |
| 3 | Task delegated to a role that the sponsor/network matrix does not allow | RN or CRC assigned "Eligibility Assessments", "Toxicity Assessment" or "Agent/Intervention Prescribing". These tasks are limited to investigator-level registrants. Prescribing by a nurse practitioner is allowed only if state law and institutional policy allow it. | Delegation log, CV/license, role on 1572, sponsor task matrix | Conditional on sponsor task-by-role matrix. A new near-miss: NPIVR prescribing is permitted when qualified under state law and institutional policy. Extends the existing `task_outside_role` with a sponsor-specific matrix. | IND, NCI network | NCI DCP DTL master task list [F]: https://www.prevention.cancer.gov/sites/default/files/2023-02/CP-CTNet-Delegation-Tasks-Log.docx | 3 |
| 4 | Delegation gap graded by duration (severity) | Person performs study tasks while delegation is unapproved. NCI auditing guidelines grade it **Major if more than 30 calendar days**, **Lesser if 30 days or fewer**. | Delegation log (start date, PI initials/date), first documented activity (training, screening, consent, DARF entry) | Same rule yields two severities depending on the gap. The generator currently has a single tier for `delegation.authorized_after_start`. | ALL (NCI-style audit) | CTMB auditing guideline changes, 25 Aug 2025, item 21 (5.2.5) [F]: https://dctd.cancer.gov/research/ctep-trials/for-sites/quality-assurance/nctn-auditing-guidelines-changes.pdf | 3 |
| 5 | Investigational product accountability record inconsistent | Dispensed or returned quantity exceeds received; DARF is for the wrong protocol or agent; dispensing entry by someone not on the delegation log with the IP task. | DARF/accountability log, shipment receipt, delegation log (IP accountability task), protocol | Three-way arithmetic and identity check. A DARF is an inventory log, so participant returns are not entered on the standard form. Some sites keep DARFs in pharmacy, with a note to file in the binder (not a violation). | IND, IDE (device accountability), not EXM | CTMB guidelines [F] (DARF must be protocol- and study-agent-specific; completely and correctly filled out). FDA FY24 Form 483 theme 312.62(a) [F, in `failure-modes.md`]. | 4 |
| 6 | Temperature excursion without documentation | IP or specimen storage log has out-of-range readings with no excursion note, sponsor disposition, or quarantine. Or thermometer calibration certificate is missing or overdue (the repo covers calibration only). | Temperature log, calibration certificate, note to file, sponsor correspondence, protocol/pharmacy manual range | Range lives in a third document (pharmacy manual). Excursion that was reported to the sponsor and cleared is not a violation. No warning-letter example found. | IND, IDE, any with IP/samples | Source for the range and handling is sponsor-defined. ICH E6(R3) record-keeping 2.12 / Appendix C [S]. UNVERIFIED regulatory pinpoint. | 4 |
| 7 | Lab reference ranges in different units from protocol thresholds | Normal-range sheet reports creatinine in umol/L while the protocol eligibility cut-off is in mg/dL, or two lab versions report an analyte in different units without conversion. | Normal range sheet(s), protocol eligibility table, CLIA certificate | Numerical and unit reasoning across documents. A superseded sheet in different units is not a defect if replaced before use. | ALL with local lab | Regulatory basis for reference intervals on reports: 42 CFR 493.1291 UNVERIFIED. NCCIH tab: reference ranges required when not on the lab form [F]. | 4 |
| 8 | sIRB reliance without local context | Site relies on a single IRB. Missing or unsigned reliance agreement, site not on the sIRB roster, or no local-context/ancillary review (institutional policy, state law, local consent language). The 1572 lists the sIRB, which is correct. | Reliance agreement, sIRB approval letter (lists sites), 1572 section 4, site approval/ancillary review | Existing `form1572_wrong_irb` and `irb.site_mismatch` must NOT fire for a valid sIRB. Reliance may be documented without a rule that dictates format. | NIH-funded or FDA multi-site, Common Rule | 45 CFR 46.114(b)(1)-(2) [F]: https://www.ecfr.gov/current/title-45/part-46/section-46.114. Documentation format is not specified in the text read [F]. | 5 |
| 9 | Financial disclosure content, not just presence | Disclosure form dated before the person was added to the 1572, form discloses a reportable interest (equity, proprietary interest, significant payments) with no sponsor-side 3455/mitigation, or no update after relevant change. Disclosure must be updated through 1 year after study completion. | FD form, 1572 (revision dates), sponsor 3455 or certification, delegation start | Existing check is presence only. Timing and content are new. A disclosure of "none" is valid. | IND, IDE-SR (812.43(c)(5)) | 21 CFR 54.4(a)(3), (b) [F]: https://www.ecfr.gov/current/title-21/part-54/section-54.4; 812.43(c) [F]. | 3 |
| 10 | Work before IRB approval of an amendment, or during lapse | Screening log or consent log shows a subject consented (or a new procedure used) before the amendment approval date, or between expiry and renewal. | Screening/enrollment log, signed consent dates, IRB approval letters, amendment | Needs participant-level records. Only counts if the activity occurs after the amendment procedure applies. Pre-approval of changes necessary to eliminate immediate hazard is allowed. | ALL | FDA warning letter example (2025, enrollment before IRB approval of modified criteria) [S]: https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/ralph-defronzo-md-716773-09172025. 21 CFR 312.66 UNVERIFIED pinpoint (cited as 483 theme in `failure-modes.md`). | 4 |
| 11 | Wrong investigator document set for the trial type | Device study with a 1572 requested, or IND study with only an investigator agreement. Audit must demand the right set. Device: signed investigator agreement with CV, experience, commitments and financial disclosure info. | Study type (IND/IDE/NSR), investigator agreement, 1572, IDE letter | Conditional applicability. A 1572 is not used for devices. | IDE-SR, IDE-NSR vs IND | 21 CFR 812.43(c) [F]: https://www.ecfr.gov/current/title-21/part-812/section-812.43 | 3 |
| 12 | Schedule I research registration | Study uses a Schedule I substance. Missing DEA Schedule I researcher registration, registration address does not match site, or protocol not registered. | DEA registration certificate, protocol, pharmacy/storage plan | Conditional on drug schedule. Registration must be for the site's address and the substance. Schedule II-V use practitioner registration. | IND with CS | 21 CFR 1301.13, 1301.18 [S]: https://www.law.cornell.edu/cfr/text/21/1301.18 | 4 |
| 13 | IBC approval missing or stale for gene transfer | Human gene transfer, no IBC approval letter from the site, or IBC approval predates a protocol version change. Enrollment (starting with consent) may not start before IBC approval. | IBC approval letter, IRB approval, protocol version, reliance | Separate committee, separate dates. IBC approval is per institution administering the vector. | IND gene therapy, NIH-funded or institutions that follow NIH Guidelines | NIH Guidelines Sec. III-C; NIH IBC slides [S]: https://irbo.nih.gov/documents/575/IBC_combined_slides.pdf; Appendix M text UNVERIFIED. | 4 |
| 14 | Pediatric consent: assent and parental permission | Enrolled minors with no assent documentation or waiver rationale; parental permission from one parent when the risk category requires both. | Consent/assent forms (age bands), IRB approval letter listing risk category (50.51/52/53/54), protocol | Category-dependent (one vs two parents). Assent forms by age band. | IND, IDE, EXM, NIH | 21 CFR 50 Subpart D (50.55) UNVERIFIED, not fetched. | 4 |
| 15 | CTEP/NCI registration currency | RCR registration lapsed (annual renewal), GCP training older than 3 years for IVR/NPIVR/AP, 1572 and FD missing for an IVR. | RCR roster export, 1572, FD form, GCP certificate, DTL (CTEP Person ID column) | Sponsor-specific rules (network) that differ from FDA. CV may be optional in NCI RCR (UNVERIFIED, 2017 slide). | NCI cooperative group/CTEP | https://dctd.cancer.gov/research/ctep-trials/for-sites/registration [S] | 3 |

Additional lower-ranked items (not in the table): VA studies need R&D Committee approval before study start and Without-Compensation appointments for non-VA staff, with VA Form 10-0493 as the HIPAA authorization [S: https://irb.wisc.edu/manual/investigator-manual/conducting-human-participant-research/conducting-va-research/va-requirements]; RDRC approvals (see matrix).

---

## Part B. Trial-type matrix

Legend: Y = required, N = not applicable, C = conditional, "-" = not covered by the source I read.

| Document / requirement | IND drug | IND-exempt drug (312.2(b)) | IDE significant risk | IDE nonsignificant risk | Sponsor-investigator IND | RDRC (361.1) | Gene transfer | Controlled substance | Pediatric | EFIC 50.24 | NCI/CTEP | VA / DoD | Common Rule minimal risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FDA 1572 | Y | N (no IND) | N | N | Y (and 1571) | N | Y if IND | as base | as base | Y (separate IND) | Y for IVR | as base | N |
| Investigator agreement (812.43(c)) | N | N | Y | Y (abbreviated; 812.2(b)(1)) - investigator must still obtain consent, keep records | N | N | N | N | N | Y if IDE | N | N | N |
| FDA IND/IDE letter | Y | N | Y (IDE approval) | N (treated as approved; IRB must agree NSR) | Y | N (RDRC, not IND) | Y | as base | as base | Y, separate IND/IDE | Y | as base | N |
| IRB approval | Y | Y | Y | Y (incl. NSR brief explanation) | Y | Y (361.1(d)(9)) | Y | Y | Y + risk category | Y (must make 50.24 findings) | Y | Y + VA R&D committee | Y or exempt determination |
| Financial disclosure (54) | Y | C (only if covered clinical study submitted to FDA; UNVERIFIED) | Y (812.43(c)(5)) | UNVERIFIED | Y | N | Y | as base | as base | Y | Y (FD form for IVR) | as base | N |
| IB | Y (unless marketed: package insert) | N (package insert) | device brochure equivalent: investigational plan | N | Y | N | Y | as base | as base | Y | Y | as base | N |
| RDRC approval and membership (at least 5, with nuclear medicine physician, formulator, radiation safety) | N | N | N | N | N | Y | N | N | N | N | N | N | N |
| IBC approval | N | N | N | N | C | N | Y | N | N | N | C | C | N |
| DEA registration | C | C | C | C | C | C | C | Y if scheduled | as base | as base | C | C | N |
| Assent / permission | C | C | C | C | C | N (subjects 18+ generally) | C | C | Y | N (waiver) | C | C | C |
| Community consultation and public disclosure | N | N | N | N | N | N | N | N | N | Y | N | N | N |
| Independent DMC | N | N | N | N | N | N | N | N | N | Y | C | N | N |
| sIRB reliance | C | C | C | C | C | C | C | C | C | C | C (NCI CIRB) | VA central IRB possible | C (46.114) |
| HIPAA authorization | C | C | C | C | C | C | C | C | C | waiver likely | C | VA 10-0493 [S] | C |

Sources for the matrix:

- 1572 versus investigator agreement: 21 CFR 812.43(c) [F]; NCCIH tab lists "1572 for IND studies; 1571 for investigator-initiated IND" [F]. IDE-SR/NSR: 812.2(b)(1) [F] (abbreviated requirements: NSR device is treated as having an approved IDE; sponsor labels, IRB approval with a brief explanation of why NSR, consent, monitoring, records and reports).
- IND exemption: 21 CFR 312.2(b)(1) [F] (five conditions: not supporting a new indication or labeling change; no significant advertising change; no route/dose/population that significantly raises risk; compliance with Parts 56 and 50; compliance with 312.7). Exempt does not mean exempt from IRB or consent.
- 812.2(c) [F]: exempted device investigations (for example, noninvasive diagnostic tests under 809.10(c), consumer preference testing, custom devices) are outside Part 812 (except 812.119).
- RDRC: 21 CFR 361.1(c) (at least five members), dose limits (adult single-dose 3 rem whole body/blood-forming organs/lens/gonads and 5 rem other organs; annual and total commitment 5 and 15 rem), (d)(5) consent under Part 50, subjects generally 18 or older, (d)(9) IRB approval [F]. RDRC must meet quarterly; member may not vote on own protocol; the RDRC itself must be approved by CDER [F].
- EFIC: 21 CFR 50.24(a)(1)-(7), (d) separate IND/IDE, no use of amendment to an existing IND, (e) IRB disapproval handling [F]: https://www.ecfr.gov/current/title-21/part-50/section-50.24
- sIRB: 45 CFR 46.114(b)(1)-(2) [F]; exceptions for law requiring more than one IRB review and for agency determination; paragraph (c) permits joint review or reliance for non-covered research [F].
- Gene transfer: NIH Guidelines Sec. III-C requires IBC and IRB review before enrollment; enrollment begins with consent; IBC approval from each institution administering vector [S].
- DEA Schedule I: protocol content, researcher qualifications including CV, Form 225 [S].
- VA: VHA Directive 1200.05 (replaces Handbook 1200.05), R&D Committee approval, WOC appointments, VA Form 10-0493 [S].
- Pediatrics: 21 CFR 50.51-50.55. UNVERIFIED (not fetched).
- Common Rule exempt categories (46.104): UNVERIFIED (not fetched).
- HIPAA authorization/waiver (45 CFR 164.508, 164.512(i)): UNVERIFIED (not fetched).
- Sponsor-investigator duties (312.3, 312.50): UNVERIFIED (not fetched).

---

## Five near-miss traps (look like violations, are not)

1. **Marketed-drug study with no IND and no 1572.** Under 312.2(b)(1) an IND is not required if all five conditions hold [F]. A "1572 missing" or "no IND letter" finding would be wrong. The IRB approval and consent are still required (condition 4). The IB tab may hold a package insert (NCCIH tab permits package insert) [F].
2. **Device study with an investigator agreement and no 1572.** 812.43(c) agreement is the correct investigator document [F]. An NSR study has no IDE letter because it is treated as approved under 812.2(b)(1) [F], but IRB records must include the brief NSR explanation.
3. **sIRB approval letter from another institution.** 46.114(b)(1) says institutions rely on a single IRB [F]. An approval letter naming a different institution, and a 1572 section 4 listing that IRB, are valid when a reliance agreement is on file. Do not fire `irb.site_mismatch` or `form1572.irb_mismatch` in that case.
4. **Expired CV or license kept in the binder alongside a current one.** The NCCIH tab guidance says not to remove expired CVs and licenses, because they show qualification across the study [F]. Only the latest should be tested for currency. Related: a CV that is dated and unsigned is not an FDA requirement. "Signed/dated within 2 years" is guidance from that toolkit [F], not a regulation, so it is a sponsor/institution convention.
5. **Hazmat training 2 to 3 years old for a ground shipper, or for staff never delegated shipping.** 49 CFR 172.704(c)(2) sets 3 years [F]. Training older than 24 months is a violation only under IATA air rules (UNVERIFIED here), and only for staff who ship. Staff with no shipping task are exempt.

Other traps worth generating: study-site DARFs kept in pharmacy with a binder note to file; an NPIVR prescribing where state law and institutional policy allow it [F, DCP]; a minimal-risk study approved under the 2018 Common Rule with no continuing review expiry (46.109(f), UNVERIFIED); a PI-initiated reduction in risk done before IRB approval to eliminate an immediate hazard (UNVERIFIED pinpoint).

---

## Part C. Realism pass: what real binders and templates look like

Only pages I opened and read (text extracted) are described. Items marked "lead (not opened)" were seen only in search results and are listed without claims.

### Opened

**1. NCCIH "Essential Regulatory Documents Guidance and Binder Tabs", v2.0, 40 pages**
https://files.nccih.nih.gov/s3fs-public/CR-Toolbox/Regulatory_Binder_Guidance_and_Tabs_ver2_07-17-2015.pdf [F]

- Structure: one cover page per tab stating "Required for both observational and interventional studies", "Required for clinical studies regulated by FDA under IND or IDE", or "As needed". Tabs: Protocol and Amendments; IRB-Approved Consent Documents; IRB Documentation (FWA number, IRB registration, roster); IRB Approvals and Correspondence; Investigator Qualification Documentation; Clinical Investigator's Brochure; FDA Documents (1572, 1571, labels, FDA correspondence log); Financial Disclosure Forms; Study Communication; Delegation of Authority Log; Clinical Research and Study Training; Screening/Enrollment Log; Signed Consent Documents; Study Product Records; Local Clinical Lab Certificates/Reference Ranges; Specimen Tracking Log; SAE/UP; Protocol Deviations; Monitoring Visits; Sponsor Correspondence; DSMB documents; Other.
- Formatting rules to mimic: reverse chronological filing (newest first); a "Log of Protocol Changes" and a "Log of Informed Consent Versions"; every consent carries a version number and date; IRB-stamped consents; if a protocol was not IRB-approved, a Note to File signed and dated by the PI; paper placeholders pointing to electronic-only documents; "Do not remove expired CVs/licenses"; licenses filed behind the matching CV; license name must match the CV and 1572; CV/biosketch "signed/dated within 2 years"; amended IB or package insert must be filed; study product records may be "memo as to where records are located (e.g., research pharmacy)"; lab tab accepts a memo stating the lab maintains CLIA certification instead of the certificate, plus CAP/CLIA/state certificate.
- The text I extracted did not show strike-through/initial correction conventions or handwritten entries (a grep for "strike", "late entry", "N/A" found nothing). UNVERIFIED for those.

Generator changes suggested:
- Add tab cover sheets with "Required for ..." banners, and sometimes leave a banner-only tab (legitimately empty) when conditional requirements do not apply.
- Add a "Log of Consent Versions" and "Log of Protocol Changes" document; use them as evidence for or against version defects, and let them disagree with the actual IRB letters in a hard defect.
- Add placeholder/note-to-file pages for documents kept elsewhere (pharmacy, electronic system). A missing IP log with a valid note to file is a trap; a note to file naming a location with no responsible person is a weaker trap.
- Keep several CV and license versions per person (expired plus current), filed newest first, and test only the latest.
- Lab tab alternate form: a memo stating CLIA certification instead of the certificate (decide whether that satisfies `lab.certificate_missing`; the `clia-certificate-types.md` note governs).

**2. NCI DCP CP-CTNet "Delegation of Tasks Log" template (DOCX)**
https://www.prevention.cancer.gov/sites/default/files/2023-02/CP-CTNet-Delegation-Tasks-Log.docx [F]

- Fields: Staff Member Name, CTEP Person ID, Role, Task Code(s), Staff Member Signature, Start Date, End Date, "Principal Investigator Initials & Date". First row is the site PI. "Make additional copies of this page as required." Many blank rows.
- 21 numbered task codes with role eligibility: for example, Agent/Intervention Prescribing (NPIVR, IVR only); Consenting Person (AP, NPIVR, IVR); Eligibility Assessments, End Point Assessments, History and Physical, Toxicity Assessment (NPIVR, IVR only); Investigation Product Accountability (A, AP, NPIVR, IVR); Patient Screening/Recruiting; Study-related Interventions; "Other (specify)". Footnote: NPIVR can prescribe if qualified under institutional policy and state law. "Assignment minimum" of tasks must be met.
- Registration types: Investigator (MD/DO), Non-Physician Investigator, Associate Plus, Associate.

Generator changes suggested:
- Replace free-text task names with numbered task codes and a role-eligibility table; generate `task_outside_role` from the table (RN assigned task 5 or 19).
- Add the CTEP Person ID column and a signature-versus-PI-initials-and-date pair (the PI initial date, not the staff signature date, is the authorization date, which matches the existing `authorized_after_start` logic).
- Continuation pages, blank rows, and an end-date column left blank for active staff, with filled end dates for departed staff.

**3. CTMB Auditing Guidelines, summary of changes (25 Aug 2025)**
https://dctd.cancer.gov/research/ctep-trials/for-sites/quality-assurance/nctn-auditing-guidelines-changes.pdf [F]

- Audit components: regulatory (DTL, IRB, consents), pharmacy (DARFs completely and correctly filled out, protocol- and study-agent-specific, kept as the primary transaction record), patient-level case review.
- Deficiency tiers: critical, major, lesser. Component ratings: Acceptable, Acceptable needs follow-up, Unacceptable, Limited review. DTL gap rule: major over 30 calendar days, lesser 30 days or fewer. Major deficiencies must be cited even when the rating is Acceptable, with a CAPA plan.
- DARF variants: paper NCI DARF, NCI Oral DARF, eDARF (AURORA). A DARF is an inventory log; participant returns are not entered on the standard DARF.

Generator changes suggested:
- Add a severity layer (critical/major/lesser) with duration-dependent rules (30-day gap) instead of one tier per check.
- Add DARF documents in three formats, with an arithmetic invariant (received - dispensed - returned - destroyed = on hand) and a defect that breaks it.

**4. UCSD Neurosciences SOG-009 "Investigator Site File"**
https://neurosciences.ucsd.edu/faculty/UCSDSOG_009--Investigator-Site-File-ISF-Regulatory-File-Organization-V1_20MAY2025.pdf [F]

- 3 pages. Binder may be paper or 21 CFR Part 11 electronic system. If documents are stored elsewhere, a signed and dated Note-To-File must state location, responsible individual and retention period. Superseded, expired or obsolete documents are retained and clearly labeled, never discarded. Spine labeling: sponsor, protocol/IRB number, site number, investigator. Multi-binder labeling ("Binder 1 of 3"). Drug records may live in a separate pharmacy binder. Sponsor-investigator studies may have a combined Master Regulatory File and ISF.

Generator changes suggested:
- Render folder names that vary by layout (the repo already has layouts) with "Binder n of m" and spine-label cover pages.
- Add "SUPERSEDED" labeled copies of older IRB approvals, protocols and consents, which the extractor must not treat as current (the repo has `superseded_normal_ranges`; extend to protocol and consent).

### Leads (not opened; no claims made)
- NIAID SCORE essential documents (fetch failed on certificate error): https://www.niaid.nih.gov/sites/default/files/score-essential-documents.pdf
- CTEP regulatory document review worksheet (fetch redirected, not followed): https://ctep.cancer.gov/branches/ctmb/clinicaltrials/docs/Regulatory_Doc_Review_Worksheet.docx
- Regulatory binder guides and checklists: Virginia Tech HRPP https://www.research.vt.edu/content/dam/research_vt_edu/hrpp/files/guides/regulatory-binder-checklist.pdf; UT Arlington toolkit https://resources.uta.edu/research/regulatory-services/human-subjects/GCP%20Toolkit%20-%20Essential%20Documents%20and%20the%20Regulatory%20Binder.pdf; NIH IRBO https://irbo.nih.gov/conducting-your-study/regulatory-binder/; NIDCR essential documents storage location table template https://www.nidcr.nih.gov/sites/default/files/2017-12/essential-documents-storage-location-table-template.docx; NCI CCR https://ccrod.cancer.gov/confluence/download/attachments/71041052/Regulatory_Binder.pdf
- 1572 FAQ guidance: https://www.fda.gov/regulatory-information/search-fda-guidance-documents/frequently-asked-questions-statement-investigator-form-fda-1572 (search snippet: coordinators are usually listed in Section 6; title alone does not decide listing; all individuals contributing directly to study procedures and data should be listed).
- No public de-identified example binder, blank CLIA/CAP certificate sample, or IP accountability/temperature log template was found in the searches. Gaps for realism: handwritten entries and strike-through/initial/date corrections, which I could not confirm from an opened source.

### Cross-cutting realism suggestions
1. Make the checks sponsor-aware. NCI-style rules (30-day DTL severity, GCP every 3 years, RCR annual renewal) differ from FDA-only rules; generate a per-binder "sponsor policy" document (the repo already has `sponsor_stricter_cv`) and ground more checks in it.
2. Add study-type as a binder attribute (IND, EXM, IDE-SR, IDE-NSR, sponsor-investigator) beyond `under_ind`, with the matrix above driving which documents are expected and which near-misses fire.
3. Add a document class for logs that need arithmetic (DARF, temperature log, screening log) so that cross-document and date-arithmetic defects exist beyond single-field expiry dates.

---

## Search and fetch counts

- Part A/B: 7 searches, 8 fetches (eCFR: 812.2, 812.43, 312.2, 54.4, 361.1, 49 CFR 172.704, 50.24, 46.114).
- Part C: 2 searches, 6 fetch attempts (4 read successfully, 1 certificate error, 1 redirect not followed).
- Totals: 9 searches, 14 fetch attempts (12 read).

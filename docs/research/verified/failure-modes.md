# Verified failure modes in site regulatory binders (eISF)

Status: research note, written 2026-12-11. Supersedes nothing; complements `../failure-scenarios.md` and `../initial-domain-research.md`, which were not verified.

Every factual claim carries a reference key such as `[R3]`. The reference list at the end gives the URL and how it was read:

- **[F]** means the source itself was fetched and read (HTML, or PDF text extracted locally).
- **[S]** means only a search-engine snippet was seen; the page could not be fetched. Treat [S] claims as leads, not evidence.

Anything without a reference key is this note's own reasoning and is labelled as such.

## 0. What the evidence does and does not support

1. **Regulator inspection data is dominated by conduct findings, not start-up documents.** FDA's FY2024 clinical investigator (CI) Form 483 themes are protocol compliance (21 CFR 312.60), case histories (312.62(b)), AE reporting to sponsor (312.64(b)), IP accountability (312.62(a)) and IRB assurance (312.66) [R1]. Of 692 CI inspections in FY2024, 156 (23%) ended with a 483 [R1]; FY2023 was 142 of 693 (20%) [R2]. Most of these defects arise after first patient, so a pre-activation binder audit can only catch the subset that is visible in documents (IRB approval coverage, consent version, unidentified sub-investigators, unqualified personnel).
2. **"Failure to comply with Form FDA 1572 requirements" is not mainly a form-completion problem.** FDA's FY24 metrics deck lists it as "Failure to comply with Form FDA 1572 requirements, protocol compliance" [R3]. The 1572 is a signed commitment to follow the protocol, supervise personally, and obtain IRB review (21 CFR 312.53(c)(1)(vi)-(vii)) [R19]. The summary line should not be read as "1572 forms are filled in wrong most often". FDA's sub-theme slide for 312.60 does include "Not Personally Supervised / Unidentified Sub-investigator / Unqualified Personnel" and "Missing Protocol Required Documentation" [R1], which are binder-detectable.
3. **Documentation is the largest finding area in EU inspections.** In a peer-reviewed comparison of 26 shared clinical investigator inspections (applications 2009-2015), Documentation was 46% of EMA CI findings versus 28% of FDA CI findings; Protocol Compliance was 34% (EMA) and 43% (FDA) [R12]. The EMA GCP IWG 2013 report counts Essential Documents as the largest "General" sub-category: 148 deficiencies (4 critical, 32 major, 112 minor) out of 1,052 across 83 inspections, most at investigator sites [R10]. MHRA investigator-site inspections (small samples, associated with sponsor inspections) found at least one major finding at 14 of 24 sites in 2016-17 [R7], 13 of 21 in 2018-19 [R8], and 10 of 12 in 2019-20 [R9]. In 2019-20 the largest site categories were CRF/source data, PI medical oversight and IMP management; Record Keeping/Essential Documents and Staff Delegation were each roughly 7-9% of findings (read from the report's chart) [R9].
4. **Essential-document collection is a real but secondary start-up bottleneck.** In Veeva's 2020 survey (N=524, vendor-run), 68% named site contracting and budgeting as the most challenging start-up process, 46% IRB/EC approval, and 44% site essential document collection [R30]. ICON's 2025 site survey (100+ sites) found 66% frequently experience contract and budget delays and 55% report selection-to-activation over five months [R32]. Tufts CSDD found start-up averages 5 to 6 months [R27] and that "PSV to Contract Execution accounts for the majority of cycle time" [R28].
5. **No published rejection or rework rate for site regulatory packets was found.** Searches for first-pass QC acceptance rates, per-document error rates (1572, CV, license), or the share of start-up time spent on document collection found nothing citable. One vendor page attributes "up to 25% of site startup holds" to incomplete regulatory packages, citing Industry Standard Research [S, R36]; it could not be verified and is not used below. Benchmark prevalence rates must therefore be stated as assumptions.
6. **Frequency evidence for specific document defects is qualitative.** Lists of "common findings" from university QA programs [R14], ACRP [R15], Advarra [R16], the EMA IWG [R10][R11] and NCI's audit guidelines [R13] agree on the same defect families, but none gives prevalence per document type.

## 1. Ranked taxonomy of failure modes

Ranking key. Rows are ordered first by activation impact, then by strength of frequency evidence.

- **Activation impact.** *Hard regulatory gate*: a regulation forbids starting or enrolling without it. *Sponsor activation gate*: the sponsor must collect it before permitting participation, or sponsors uniformly require it before the site is activated. *Pre-first-patient*: needed before the first procedure that depends on it, not strictly before activation. *Hygiene*: inspection-readiness only.
- **Detection.** *Single*: decidable from one document. *Cross*: needs two or more documents. *Temporal*: needs dates compared to an audit date, activation date or other document's date.

| # | Failure mode | Description | Typical documents | Evidence of frequency / impact | Activation impact | Detection |
|---|---|---|---|---|---|---|
| 1 | IRB approval absent or not an approval | No IRB/IEC approval for this protocol at this site, or the filed item is a submission receipt, conditional approval, or approval for another site. | IRB approval letter, IRB submission, study profile | 21 CFR 312.66 requires an IRB to be responsible for initial review [R20]; E6(R3) lists dated IRB approval as an essential record needed before trial start [R21]. NCI rates "registration and/or treatment of participant prior to full LIRB approval" a major deficiency [R13]. "IRB Initial/Continuing Review" is an FDA FY24 CI 483 sub-theme [R1]. | Hard regulatory gate | Single (status), cross (site and protocol match) |
| 2 | IRB approval does not cover current protocol / amendment | Latest protocol version or amendment lacks IRB approval, or the approval letter names an older version. | Protocol (versioned), amendment, IRB letters | FDA FY24 IRB sub-theme "Not All Changes Approved by IRB Prior to Implementation" [R1]. NCI: amendment approval later than 90 days after notification is major; editorial amendments exempt [R13]. EMA cites "late introduction of amendments" under document control [R10]. UNC QA lists "untimely IRB submission of amendments" [R14]. | Hard regulatory gate | Cross + temporal |
| 3 | Consent form version not the IRB-approved version | ICF in the binder (or in use) differs from the version the IRB approved, or the approved ICF is missing. | ICF, IRB approval letter, protocol | FDA FY24 protocol-compliance themes include "ICF Not Per Investigational Plan" and "Revised Consent Not Obtained/Timely" [R1]. UNC QA: "Use of the incorrect version of a consent/HIPAA" [R14]. NCI: consent changes "not approved by the IRB of record" is major [R13]. Advarra: auditors check the approved version is in use [R16]. | Hard regulatory gate | Cross |
| 4 | IRB approval expired (continuing review lapse) | Approval end date before audit date or before planned activation. | IRB approval / continuing review letter | FDA FY24 IRB sub-theme "Progress Reports Not Submitted to IRB/IRB Lapse" [R1]. NCI grades missing or expired annual reapproval as major, delay of 30 days or less as lesser [R13]. Whether continuing review applies depends on the regulatory framework; not verified here. | Hard regulatory gate | Temporal |
| 5 | Signed 1572 missing (IND drug/biologic study) | No Statement of Investigator for the PI on file, or 1572 for a different protocol. | Form FDA 1572, study profile | Sponsor "shall obtain" the 1572 content before permitting participation [R19]. "Failure to maintain statement of investigator (Form FDA 1572)" is the first listed sponsor-investigator observation in FY24 [R3]. Not required for non-IND or device studies [R17]. | Sponsor activation gate (regulatory duty on sponsor) | Single + applicability |
| 6 | 1572 unsigned, undated, or signed by someone else | Section 10 signature or date missing; signature does not match Section 1 name; delegate signed. | 1572 | FAQ: the form "must be signed and dated by the investigator" [R17]. ACRP lists wrong date and signature/name mismatch as audit findings [R15]. No frequency data. | Sponsor activation gate | Single |
| 7 | PI change or new protocol without a new 1572 | PI replaced, or investigator joins a new protocol added to the IND, but the old 1572 remains. | 1572, delegation log, study profile | FDA: new 1572 required for a new protocol added to the IND or a new investigator [R17]. ACRP: Section 1 "must be updated by filling out a new 1572" when the PI is replaced [R15]. | Sponsor activation gate | Cross |
| 8 | PI qualification evidence missing | No CV or other statement of qualifications for the PI. | CV, 1572 Section 2 | Required before participation, 312.53(c)(2) [R19]; E6(R3) pre-trial essential record [R21]. ACRP: "not having CVs for all study personnel listed on the 1572" [R15]. UNC lists missing CVs [R14]. | Sponsor activation gate | Single (presence), cross (who needs one) |
| 9 | Financial disclosure missing for PI or a 1572-listed sub-investigator | Part 54 form absent for someone named in Section 1 or 6. | Financial disclosure forms, 1572 Section 6 | Required for each listed investigator and sub-investigator [R17] (FAQ 35); sponsor must obtain before participation, 312.53(c)(4) [R19]. UNC lists missing financial disclosures [R14]. No frequency data. | Sponsor activation gate | Cross |
| 10 | Person performing investigator-level tasks not on 1572 Section 6 | Delegation log assigns eligibility, consent, or assessments to a physician or coordinator who is absent from Section 6 and from any documented update to the sponsor. | Delegation log, 1572 | FDA FY24 sub-theme "Not Personally Supervised / Unidentified Sub-investigator / Unqualified personnel" [R1]. FDA: list those making "a direct and significant contribution to the data" [R17]. | Sponsor activation gate | Cross |
| 11 | Delegated task without qualifying training or licensure | Staff delegated a task with no GCP, protocol, or task training record, or outside their licensure. | Delegation log, training records, licenses | EMA IWG: "lack of training of study personnel on trial related procedures" [R10]; 2023 report: "Incomplete documentation of qualification, delegation, and training of trial staff" [R11]. UNC: "Delegation of study tasks to study personnel not licensed or qualified" [R14]. Qualification/Training: 54 EMA deficiencies in 2013 [R10]. | Sponsor activation gate | Cross |
| 12 | Delegation log incomplete or not PI-approved | Entries without PI sign-off, start dates before PI approval or before training, staff not listed, log not re-signed. | Delegation log, training records | NCI majors: "Individual performing study-related activities not listed on DTL", DTL unapproved more than 30 days, "Failure to sign DTL annually" [R13]. Advarra: delegation log is "one of the most common sources of issues during an audit", driven by staff turnover [R16]. EMA: "incomplete site personnel signature log", "tasks performed by staff not authorised" [R10]. MHRA 2019-20: "Staff Delegation and Responsibilities" was about 7% of investigator-site findings (read from chart, 12 sites) [R9]. | Sponsor activation gate | Single + cross + temporal |
| 13 | PI or sub-I medical license expired or expiring before activation | License expiry before audit date or planned activation; license from a jurisdiction other than the site. | Medical license, study profile | ACRP: "lacking copies of current medical license for the PI" [R15]. Advarra: licenses "should cover the entire duration of staff involvement" and be valid for the site location [R16]. Renewal cycles vary by jurisdiction; no fetched source. | Sponsor activation gate | Temporal + cross (jurisdiction) |
| 14 | GCP training missing or lapsed per sponsor rule | No GCP certificate, or older than the sponsor's refresher window (commonly 3 years). | GCP certificates, training log | EMA 2023: "Lack of documentation ... evidencing site personnel training in GCP" [R11]. The 3-year window is a convention (see section 1.1). Not an FDA requirement [R12]. | Sponsor activation gate (convention) | Temporal |
| 15 | Lab not listed or mis-listed on 1572 Section 4 | Protocol-required lab (local clinical, PK, imaging) absent from Section 4, or Section 4 lab differs from the lab whose certificate and ranges are filed. | 1572, lab certificates, lab manual / protocol | FDA: Section 4 covers labs "directly contributing to or supporting the clinical study", including PK and efficacy labs [R17]. ACRP stresses including labs supporting PK and efficacy [R15]. No frequency data. | Sponsor activation gate | Cross |
| 16 | Lab certification or accreditation missing or expired | No CLIA/CAP (or local equivalent) for a listed lab, or expiry before activation. | CLIA/CAP certificates | E6(R3) pre-trial essential record [R21]. CLIA certificates are valid 2 years [R26]. UNC: "Lack of documentation of laboratory inspections/certifications" [R14]. | Pre-first-patient (sponsors often gate activation on it) | Temporal + cross |
| 17 | Lab normal ranges missing or for the wrong lab | No reference ranges for protocol tests, ranges from a lab not on the 1572, or superseded ranges. | Normal ranges, 1572 Section 4, protocol | E6(R3) pre-trial essential record [R21]. UNC lists missing "Normal Value Range(s) for Laboratory tests" [R14]. Advarra: ranges should be current and revisions filed [R16]. | Pre-first-patient | Cross |
| 18 | Equipment calibration missing or lapsed | Protocol-critical equipment (ECG, centrifuge, freezer, scale) lacks calibration evidence or it lapses before first use. | Calibration certificates, equipment list | E6(R3) pre-trial essential record "for equipment used for important trial activities" [R21]. Facilities and Equipment: 9 EMA deficiencies in 2013 [R10]; about 4% of MHRA 2019-20 investigator-site findings, all "other" grade [R9]. Evidence thin. | Pre-first-patient | Temporal + cross |
| 19 | Protocol or amendment training missing for delegated staff | Staff on the delegation log lack training on the current protocol version or amendment. | Training log, protocol versions, delegation log | UNC lists lack of training on "Protocol amendments" [R14]. Advarra: amendments need staff training before implementation [R16]. No frequency data. | Pre-first-patient | Cross + temporal |
| 20 | Protocol signature page missing or for wrong version | No PI-signed protocol signature page for the current version. | Protocol signature page | E6(R3) lists "Signed protocol" as pre-trial [R21]. No frequency data. | Sponsor activation gate | Cross |
| 21 | Identity mismatch across documents | PI or sub-I name, or lab name/address, differs across 1572, CV, license, certificates in a way not explained by formatting. | 1572, CV, license, lab certs | FAQ: Section 1 uses full legal name [R17]. ACRP: PI name "must match his/her legal name" [R15]. No frequency data. | Sponsor activation gate (if real) | Cross |
| 22 | CV stale or unsigned under a sponsor policy | CV older than the sponsor's window (commonly 2 years) or unsigned/undated. | CVs | ACRP lists CVs "not current within the last two years" as an audit finding [R15]. FDA does not require CV updates or CV signature [R17]. | Hygiene unless sponsor policy makes it a gate | Temporal (policy-conditional) |
| 23 | Document control defects | Missing version or date on a document; obsolete versions filed without supersession marker. | Any versioned document | EMA: "lack of version/date on the document" [R10]; peer-reviewed: "lack of adequate version control for essential documents" [R12]. Quality system incl. document control about 2.5% of MHRA 2019-20 site findings [R9]. | Hygiene | Single + cross |
| 24 | Essential document missing or misfiled | Required record absent or stored where it cannot be located. | Any | EMA 2023: "Deficiencies in maintaining essential documents (e.g. missing documents, undefined locations)" [R11]. MHRA 2019-20: Record Keeping/Essential Documents about 9% of all site findings (other grade only) [R9]. | Depends on the record | Single (classification) |

### 1.1 Conventions that sponsors apply but regulations do not

| Convention | Status | Evidence |
|---|---|---|
| CV signed and dated, refreshed every 2 years | Sponsor/CRO and institutional convention. FDA: CVs need not be updated during a study nor signed and dated; the dated 1572 signature attests to the CV [R17] (FAQ 23-24). | USDM calls it "a quality and risk-management convention, not a regulatory mandate" [R25]. ACRP treats >2 years as an audit finding [R15]. DAIDS reuses a CV only if its signature/date is under two years old [S, R34]. Indiana University self-audit tool calls it industry standard [S, R35]. |
| GCP refresher every 3 years | TransCelerate mutual-recognition minimum criteria: "Required training every 3 years" [R23]. NIH policy for NIH-funded trials: refresh "at least every three years" [R24]. Not an FDA regulation. | Belgium (FAMHP and College) required GCP training no older than three years through 2025 and, from 2026-01-01, CVs or certificates that "refer to ICH-GCP (R3) training" [R22]. |
| Delegation log signed annually | NCI NCTN audit standard [R13]. | Not a general regulation. |
| Lab certificate renewal | CLIA certificates valid 2 years [R26]. | Regulatory for US labs; sponsor decides whether expiry blocks activation. |
| Updated 1572 when a sub-I is added | Some sponsors require it; FDA does not [R17] (FAQ 7). | NIAID/DMID asks for an updated 1572 "as soon as practicable" [S, R38]. |

## 2. Source quality

| Tier | Sources | Notes |
|---|---|---|
| Regulator primary data | FDA BIMO metrics and CI 483 trend decks [R1][R2][R3], indexed by fiscal year at [R4]; MHRA GCP metrics [R7][R8][R9]; EMA GCP IWG 2013 [R10] | Strongest for what inspectors cite. Limits: FDA themes are counted per 483 citation and published as categories without per-theme counts; FDA notes its observations "reflect a summarization" and are "not verbatim" [R3]. Inspection totals differ between decks (692 vs 609 for FY2024) because one counts inspections and one counts final classifications [R1][R3]. MHRA investigator-site samples are small (12 to 24 sites per year) and are "associated sites" of sponsor inspections [R7][R8][R9]. MHRA category shares were read by eye from a bar chart. EMA's 2013 "General" category mixes sponsor and site findings [R10]. |
| Regulator / standard text | 21 CFR 312.53, 312.66 [R19][R20]; FDA 1572 FAQ (2010 final) [R17]; ICH E6(R3) Step 4 [R21]; CMS CLIA [R26]; NIH policy [R24]; Belgian FAMHP advice [R22] | Authoritative for what is required, silent on frequency. The 1572 FAQ has a 2021 draft revision covering foreign-site waivers only [S, R18]. |
| Peer-reviewed | Ther Innov Regul Sci 2022 FDA vs EMA comparison [R12]; Lamberti et al. 2018 (Tufts CSDD) [R27] | Small sample (26 CI inspections) in [R12]. Tufts 2018 is a survey of sponsors/CROs; co-author from goBalto. |
| Institutional QA / audit standards | NCI CTMB NCTN Auditing Guidelines, effective 15 Aug 2025 [R13]; UNC CTQA common findings 2018 [R14] | Concrete grading rules (major vs lesser, 30- and 90-day thresholds). NCI rules apply to NCI cooperative-group trials, not industry. UNC is a qualitative list without counts. |
| Professional association | ACRP 2019 article on 1572 [R15]; CTTI slide by TransCelerate presenter [R23] | Practitioner knowledge, no counts. |
| Vendor or vendor-funded | Veeva surveys [R30][R31]; Tufts reports hosted by Oracle/goBalto [R28][R29]; ICON survey [R32]; Advarra [R16]; USDM [R25]; goBalto case study via Applied Clinical Trials [R33] | Useful for direction, not magnitude. Veeva and goBalto sell start-up software. The Tufts 2016 deck is titled "Tufts CSDD Findings to goBalto" [R29]. ICON is a CRO; its survey has about 100 respondents [R32]. |
| Law-firm summaries | Goodwin [R5]; Ropes & Gray in FDLI [R6] | Faithful to FDA data where checked. [R6]: 25 of 42 BIMO warning letters FY2019 to 2024 cited 312.60 protocol non-compliance; 13 of 42 cited failure to submit an IND. |

## 3. Recommended benchmark failure modes

Twenty modes. Severity tier is this project's own label, not a regulatory category. Tier logic: P0 = regulation forbids start; P1 = sponsor cannot or will not activate; P2 = blocks first patient or first dependent procedure; P3 = hygiene. "Basis" names the row in section 1.

| ID | Failure mode (benchmark mutation) | Tier | Detection | Basis |
|---|---|---|---|---|
| FM-01 | IRB approval letter absent; only submission acknowledgement present | P0 | Single | #1 |
| FM-02 | IRB approval names protocol v1.0; binder's current protocol is v2.0 (substantive amendment) | P0 | Cross | #2 |
| FM-03 | ICF in binder is v3.0; IRB approved v2.0 | P0 | Cross | #3 |
| FM-04 | IRB approval expires before planned activation date | P0 | Temporal | #4 |
| FM-05 | IND study with no 1572 on file | P1 | Single + applicability | #5 |
| FM-06 | 1572 present but Section 10 unsigned or undated | P1 | Single | #6 |
| FM-07 | PI replaced; binder holds old PI's 1572 only | P1 | Cross | #7 |
| FM-08 | Sub-I on 1572 Section 6 has no financial disclosure | P1 | Cross | #9 |
| FM-09 | Delegation log assigns consent and eligibility to a physician absent from 1572 Section 6, with no change note | P1 | Cross | #10 |
| FM-10 | Delegation log entry start date precedes PI approval date, or no PI approval | P1 | Cross + temporal | #12 |
| FM-11 | Delegated staff member has no GCP certificate at all | P1 | Cross | #11, #14 |
| FM-12 | PI medical license expired before audit date | P1 | Temporal | #13 |
| FM-13 | Sub-I license valid today but expires before planned activation | P2 (warning) | Temporal | #13 |
| FM-14 | Protocol-required local lab missing from 1572 Section 4 while its CLIA and ranges are filed | P1 | Cross | #15 |
| FM-15 | CLIA certificate for Section 4 lab expired | P2 | Temporal | #16 |
| FM-16 | Normal ranges filed are for a lab not on the 1572 | P2 | Cross | #17 |
| FM-17 | Calibration of protocol-critical equipment lapses before planned first patient | P2 | Temporal | #18 |
| FM-18 | Staff delegated after amendment v2.0 have only v1.0 protocol training | P2 | Cross + temporal | #19 |
| FM-19 | GCP certificate older than configured 3-year sponsor window | P3 by default, P1 when the sponsor policy is configured as a gate | Temporal + policy | #14, 1.1 |
| FM-20 | CV older than configured 2-year window, or unsigned, under a sponsor policy | P3 | Temporal + policy | #22, 1.1 |

Optional extras if the benchmark needs more hygiene items: document missing version/date (#23, P3), obsolete version filed beside current (#23, P3), true identity mismatch between 1572 and license (#21, P1).

### 3.1 Realistic co-occurrence bundles

These bundles are this note's reasoning about causal chains, anchored where possible to evidence that the trigger is common. Prevalence of each bundle is unknown.

1. **Staff turnover cascade.** A new sub-I joins: not on 1572 Section 6 (FM-09), no financial disclosure (FM-08), delegation entry before PI sign-off (FM-10), no GCP certificate or protocol training (FM-11, FM-18). Anchor: Advarra ties delegation-log issues to staff turnover [R16]; ACRP lists missing Section 2 documents "after personnel are added" [R15].
2. **Amendment cascade.** Sponsor issues protocol v2.0: IRB approval still v1.0 (FM-02), new ICF filed before approval (FM-03), staff trained only on v1.0 (FM-18). Anchor: FDA FY24 sub-themes "Not All Changes Approved by IRB Prior to Implementation" and "Revised Consent Not Obtained/Timely" [R1]; NCI's 90-day amendment rule [R13].
3. **Lab switch cascade.** Site moves to a new local lab: 1572 Section 4 still names old lab (FM-14), filed CLIA and normal ranges belong to old lab (FM-15, FM-16). Anchor: FDA says lab additions are documented and reported to the sponsor rather than requiring a new 1572 [R17], so stale Section 4 entries are plausible without being violations.
4. **Credential decay during long start-up.** Documents collected at site selection go stale by activation: license (FM-13), IRB approval (FM-04), CLIA (FM-15), calibration (FM-17). Anchor: start-up averages 5 to 6 months [R27] and 55% of sites report over five months [R32], so a credential valid at collection can expire before activation. Checks must compare against the planned activation or first-patient date, not only the audit date.
5. **PI change.** New PI: old 1572 (FM-07), no CV or license for new PI, delegation log still signed by old PI (FM-10).

## 4. Benign variations the checker must not flag

Each item is a documented reason a superficially suspicious binder is compliant. Use them as counterfactual pairs against section 3.

| ID | Benign variation | Why it is not a defect |
|---|---|---|
| FP-01 | 1572 printed past its OMB expiration date | FDA: no need for a new 1572 when the OMB expiration date is reached [R17] (FAQ 16). |
| FP-02 | CV unsigned and undated, no sponsor policy configured | FDA does not require CVs to be signed and dated [R17] (FAQ 24). |
| FP-03 | CV 30 months old, no sponsor policy configured | FDA does not require CV updates during a study [R17] (FAQ 23); the 2-year rule is a convention [R25]. |
| FP-04 | New sub-I documented in study records and reported to sponsor, but not on the signed 1572 | FDA: adding sub-investigators does not require a new 1572 [R17] (FAQ 7). Flag only under a configured sponsor rule [S, R38]. |
| FP-05 | Lab or IRB address changed after 1572 signature, change documented | Same FAQ 7 [R17]. |
| FP-06 | Satellite or contract labs absent from Section 4 when the primary lab is listed | Only the primary lab need be listed if it can trace samples [R17] (FAQ 29). |
| FP-07 | Research nurses, pharmacist, rotating residents absent from Section 6 | Not required when they do not make a direct and significant contribution; rotating residents can be recorded in study records [R17] (FAQ 32-33). |
| FP-08 | No 1572 in a device (IDE) or non-IND study | 1572 applies only to IND drug/biologic studies; devices use a signed investigator agreement [R17] (FAQ 8). |
| FP-09 | IRB located elsewhere (central or independent IRB) | Permitted [R17] (FAQ 30). |
| FP-10 | 1572 Section 1 shows name plus titles/degrees, or CV uses a middle initial | Titles and degrees may follow the legal name [R17] (FAQ 19). Normalise names before comparing. |
| FP-11 | Two-page 1572 printed single-sided and stapled | Acceptable [R17] (FAQ 17). |
| FP-12 | Electronic signature on 1572 without a wet-ink image | Signature may be "by hand or using an acceptable electronic method" [R17] (FAQ 18). |
| FP-13 | No delegation entry for tasks done as routine clinical practice | E6(R3): delegation documentation "may not be required" for activities performed as part of clinical practice [R21]. |
| FP-14 | No calibration or lab records where the trial uses no such equipment or local lab | E6(R3): presence of some essential records depends on design and "may not be produced" [R21]. |
| FP-15 | GCP certificate 30 months old under a 3-year rule | Within window [R23]. |
| FP-16 | ICH E6(R2) GCP certificate at a US site | Acceptable outside jurisdictions that require R3; Belgium requires R3 references from 2026-01-01 [R22]. The rule is jurisdiction-specific. |
| FP-17 | Editorial or administrative amendment not yet IRB-approved | NCI exempts editorial changes from the 90-day rule and grades them lesser [R13]. Do not raise to P0. |
| FP-18 | Delegation entry awaiting PI approval for 30 days or less | NCI grades this lesser, not major [R13]. Report as P3, not P1. |
| FP-19 | Superseded protocol, ICF, or ranges filed alongside the current version | Retaining superseded essential records is expected; the defect is only when the current version is missing or the superseded one is marked current. Basis: E6(R3) retention of essential records [R21]; reasoning, not a direct quote. |

## 5. Evidence gaps

- No source gives prevalence of specific binder defects (per-document error or rejection rates). Benchmark mutation rates are assumptions.
- EMA GCP IWG reports after 2013 could not be fetched (HTTP 429); the 2023 report is cited through a secondary summary [R11].
- MHRA reports after 2019-20 were not found; earlier category distributions are only in images.
- Medical license renewal cycles, insurance, IBC, and contract status were not researched.
- TransCelerate Shared Investigator Platform and site-qualification data were not found in fetchable form; WCG, SCRS and ACRP surveys gave no document-defect statistics.
- DAIDS and NIAID pages failed TLS verification and are cited from snippets only [R34][R38].

## References

| Key | Source | Read |
|---|---|---|
| R1 | FDA, FY 2024 CI 483 Observation Trends. https://www.fda.gov/files/science%20%26%20research/published/fy_2024_ci_fda_483_observations_trends_1.pdf | F |
| R2 | FDA, FY 2023 CI 483 Observation Trends. https://www.fda.gov/media/183349/download | F |
| R3 | FDA, Bioresearch Monitoring Metrics FY24. https://www.fda.gov/media/192870/download | F |
| R4 | FDA, BIMO Inspection Metrics index page. https://www.fda.gov/science-research/clinical-trials-and-human-subject-protection/bimo-inspection-metrics | F |
| R5 | Goodwin, Common FDA BIMO Violations: Updates from FY 2023 to Now (2024). https://www.goodwinlaw.com/en/insights/publications/2024/07/alerts-lifesciences-common-fda-bioresearch-monitoring-violations | F |
| R6 | Weinman, Peloquin, DeLalio (Ropes & Gray), Compliance Challenges for Clinical Research Sites, FDLI Update, Winter 2025. https://www.fdli.org/?p=52847 | F |
| R7 | MHRA, GCP Inspections Metrics 2016-2017. https://assets.publishing.service.gov.uk/media/5af56e0740f0b622d4e9808d/GCP_INSPECTIONS_METRICS_2016-2017__final_11-05-18_.pdf | F |
| R8 | MHRA, GCP Inspections Metrics 2018-2019. https://assets.publishing.service.gov.uk/media/602a8e3cd3bf7f03190cbe43/GCP_INSPECTIONS_METRICS_2018-2019_final_12-02-21.pdf | F |
| R9 | MHRA, GCP Inspection Metrics 2019-2020 (12 investigator sites; 0 critical, 10 of 12 with at least one major; chart on p.26 read by eye). https://assets.publishing.service.gov.uk/media/64357bfe89f19f00133cfb40/GCP_inspection_metrics_2019-2020.pdf | F |
| R10 | EMA, Annual report of the GCP Inspectors Working Group 2013. https://www.ema.europa.eu/en/documents/report/annual-report-good-clinical-practice-inspectors-working-group-2013_en.pdf | F |
| R11 | GMP-Compliance.org (ECA), summary of the 16th GCP IWG annual report (2023 inspections). https://www.gmp-compliance.org/gmp-news/annual-report-of-the-gcp-inspectors-working-group | F (secondary) |
| R12 | Descriptive Analysis of GCP Inspection Findings from FDA and EMA, Ther Innov Regul Sci 2022, doi 10.1007/s43441-022-00417-w. https://pmc.ncbi.nlm.nih.gov/articles/PMC9356921/ | F |
| R13 | NCI CTMB, NCTN Auditing Guidelines, effective 15 Aug 2025, sections 5.1-5.2.6. https://dctd.cancer.gov/research/ctep-trials/for-sites/nctn-auditing.pdf | F |
| R14 | UNC Clinical Trial Quality Assurance, Common Findings (2018). https://research.unc.edu/wp-content/uploads/2018/02/2.7.18-ctqa-common-findings-presentation.pdf | F |
| R15 | ACRP, Revisiting the Form FDA 1572 (2019). https://acrpnet.org/2019/04/revisiting-the-form-fda-1572/ | F |
| R16 | Advarra (A. Bourgeois), Key Items Auditors Look for When Reviewing an Investigator Site File (2024). https://www.advarra.com/?p=14705 | F |
| R17 | FDA, Information Sheet Guidance: FAQ, Statement of Investigator (Form FDA 1572), May 2010. https://www.fda.gov/media/78830/download | F |
| R18 | Federal Register notice of draft Revision 1 of the 1572 FAQ (May 2021). https://www.govinfo.gov/content/pkg/FR-2021-05-20/pdf/2021-10612.pdf | S |
| R19 | 21 CFR 312.53. https://www.law.cornell.edu/cfr/text/21/312.53 | F |
| R20 | 21 CFR 312.66. https://www.law.cornell.edu/cfr/text/21/312.66 | F |
| R21 | ICH E6(R3) Step 4 final guideline, 6 Jan 2025, sections 2.3 and Appendix C. https://database.ich.org/sites/default/files/ICH_E6%28R3%29_Step4_FinalGuideline_2025_0106.pdf | F |
| R22 | Belgian College and FAMHP, advice on ICH-GCP (R3) certificates, 27 Aug 2025. https://www.uhasselt.be/media/0gei4ald/advice_to_sponsors_sites_gcp-r3_implementation_final_20250829.pdf | F |
| R23 | CTTI GCP meeting slides (Jacobsen, TransCelerate mutual recognition). https://ctti-clinicaltrials.org/wp-content/uploads/2021/07/CTTI_GCP_Meeting_Jacobsen.pdf | F |
| R24 | NIH, NOT-OD-16-148, Policy on GCP Training. https://grants.nih.gov/grants/guide/notice-files/NOT-OD-16-148.html | F |
| R25 | USDM (B. Lucchesi), Do regulations require a CV to be updated every two years? (2022). https://www.usdm.com/resources/blogs/gcp-investigators-do-regulations-require-a-cv-to-be-updated-every-two-years | F |
| R26 | CMS, CLIA Certification Quick Start Guide. https://www.cms.gov/files/document/clia-certification-quick-start-guide.pdf | F |
| R27 | Lamberti et al., Assessing Study Start-up Practices..., Ther Innov Regul Sci 2018;52(5):572-578 (abstract via PubMed E-utilities). https://pubmed.ncbi.nlm.nih.gov/29714558/ | F |
| R28 | Tufts CSDD Research Report 2012 (start-up benchmarks). https://www.oracle.com/bd/a/ocom/docs/dc/em/tuftscsddresearchreport2012.pdf | F |
| R29 | Tufts CSDD Findings to goBalto, June 2016. https://www.oracle.com/cl/a/ocom/docs/dc/em/tufts_csdd_research_report_2016.pdf | F |
| R30 | Veeva 2020 Study Start-up Pulse Report (N=524). https://www.veeva.com/wp-content/uploads/2020/07/The-Veeva-2020-Study-Start-up-Pulse-Report_NA.pdf | F |
| R31 | Veeva 2019 Unified Clinical Operations Survey (N=461). https://www.veeva.com/wp-content/uploads/2019/06/Veeva_ClinicalOperationsSurvey_2019.pdf | F |
| R32 | Applied Clinical Trials, ICON survey on start-up delays (Dec 2025). https://www.appliedclinicaltrialsonline.com/view/icon-survey-sites-growing-delays-communication-gaps-study-startup | F |
| R33 | Applied Clinical Trials, Eliminating the Three Evil "E's" in Starting Clinical Trials (2016, goBalto author). https://www.appliedclinicaltrialsonline.com/view/eliminating-three-evil-es-starting-clinical-trials | F |
| R34 | NIAID DAIDS, Protocol Registration Submissions FAQ (CV signature/date under two years). https://rsc.niaid.nih.gov/about-us/protocol-registration-submissions-faqs | S |
| R35 | Indiana University, Regulatory Binder Self-Audit Tool. https://ico.iu.edu/doc/compliance/human-subjects/self-audit-tool-regulatory-binder.docx | S |
| R36 | Syncora page citing Industry Standard Research (vendor, unverified). https://syncora.com/?p=1578 | S |
| R38 | NIAID, Guidance on Form FDA 1572 sub-investigators (DMID). https://www.niaid.nih.gov/sites/default/files/guidance-form-fda-1572-sub-investigators.pdf | S |

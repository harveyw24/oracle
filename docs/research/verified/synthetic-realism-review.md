# Synthetic binder realism and coherence review

**Prepared:** 2026-12-11. **Scope:** the generator in `src/oracle/synth/` (world, build, defects, layouts, render, dataset), the typed facts in `src/oracle/documents.py`, the check tiers in `src/oracle/findings.py`, and the 17 binders under `data/` as generated on 2026-12-11.

**Evidence tags.** Each claim carries one tag.
- `[cited: X]`: a source. `S#` and `R#` keys point to `ebinder-structure.md` and `failure-modes.md`. A URL means I read that source in this session.
- `[obs: path]`: seen in generated data, relative to `data/`, or in generator code at `file:function`.
- `[judgment]`: my own reasoning.

**Sources read this session.**
- W1. Form FDA 1572 (11/26), https://www.fda.gov/media/71816/download. PDF text extracted.
- W2. NIDCR Delegation of Responsibilities Log v5.0, https://www.nidcr.nih.gov/sites/default/files/2026-05/delegation-responsibilities-log.docx. DOCX XML read.
- W3. A2LA, "Common calibration certificate findings", https://a2la.org/common-calibration-certificate-findings/. Page read.
- W4. Medical Board of California license verification sample, https://www.mbc.ca.gov/License-Verification/License-Verification-Sample.aspx. Page read.
- W5. WCG IRB Guide, "The Review Process: Board Actions", https://www.wcgclinical.com/guides/wcg-irb-guide-for-researchers/the-review-process-board-actions/. Page read.

**Not read.** Two exemplars failed to load: a WCG Certificate of Action sample (omb.report, HTTP 403) and the EVMS CITI completion report (TLS error). CITI field claims below therefore rest on S33, which is search-only.

**Corpus measurement.** `data/` holds 663 PDFs. 644 have one page and 19 (the protocols) have two. The largest holds 1,694 characters, and no PDF contains an image. The whole 17-binder corpus is about 294k characters `[obs: data/**/*.pdf, pymupdf scan]`.

---

## 0. Headline

The generator models the right entities: people, labs, assets, protocol versions and the IRB. The data are typed and seeded, and the rendered text agrees with `truth.json`. Four problems weaken the benchmark as an evaluation of an auditor.

1. **Ground truth is corrupted in one holdout binder.** File-name collisions overwrite documents `[obs: holdout/hold-04]`.
2. **Several defects create impossible timelines that are not the intended defect.** An auditor can then be right for the wrong reason, or be marked wrong for spotting a second real problem.
3. **Several expected tiers disagree with the verified research.** The most important cases are "expires before activation" graded as "expired", and a pending delegation sign-off of 5 days or less graded P1.
4. **Every document is a clean, born-digital, one-page text PDF.** Nothing exercises extraction, long context, or prose that explains away an apparent gap. Most of the false-positive traps in `failure-modes.md` §4 are absent.

---

## 1. Realism gaps per document type

| Doc type | What real documents carry | What the generator renders | Tag |
|---|---|---|---|
| **Form FDA 1572** | 2 pages. NOTE header ("No investigator may participate…"). Item 1 split into Address 1/2, City, State, Country, ZIP. Item 2 offers two checkboxes (CV / Other Statement). Items 3–6 have continuation pages. Item 8 offers two checkboxes (Phase 1 outline / Phase 2 or 3 outline). Item 9 holds about 9 "I agree" commitments, including "I have read and understand the information in the investigator's brochure". **Item 10 is "DATE (mm/dd/yyyy)" and Item 11 is "SIGNATURE OF INVESTIGATOR"**, plus the Title 18 §1001 warning. Footer reads "PREVIOUS EDITION IS OBSOLETE. Page 1 of 2". | 1 page. One key-value table. Item 9 is paraphrased into 4 of the commitments. The signature is labelled "10. Signature of Investigator" and the date is unnumbered. The date follows the binder-wide style (for example "June 30, 2026"), not mm/dd/yyyy. No checkboxes and no NOTE. | [cited: W1] [obs: dev/dev-10/binder/05_Regulatory_Forms/FDA_1572_Jones.pdf] |
| 1572 Section 6 | FDA: a research coordinator "should usually be listed in Section #6". Everyone in Section 6 owes financial disclosure. | Only sub-Is are listed. No CRC appears and there is no CRC financial disclosure. | [cited: S3 Q33, Q35] [obs: build.py:build] |
| 1572 medium | Commonly a fillable PDF whose field values sit in AcroForm widgets, not in the page text layer. Signed by hand or by an acceptable electronic method. | Flat ReportLab text. | [judgment] [cited: S3 Q18] |
| **IRB approval** | A central IRB issues a Certificate of Action. It lists Board Action date, approval date, expiration, approved research location and PI, and the documents reviewed. Board actions are Approve, Approve with conditions, Disapprove, Defer and Pull. The letter carries IRB registration (`IRB0000xxxx`, `IORG`) and an IRB study number. FDA-regulated research needs continuing review at least yearly. Amendment approvals list the documents changed. | A one-page "NOTICE OF IRB APPROVAL" listing only the protocol and ICF versions. No IB, no ads, no IRB registration number, no IRB study number, no site address. The signer is the literal string "IRB Chair". Every amendment approval carries a fresh 364-day expiry (see §2). The only negative example is a submission acknowledgement. There is no "approve with conditions", "defer" or other-site approval. | [cited: W5, S16, S17, S9 56.109(f)] [obs: dev/dev-10/binder/03_IRB/Approval_Letter_2026-06-25.pdf] |
| **Stamped ICF** | WCG stamps the approval date in the upper right of every page. The footer carries version, date and "Page x of y". The ICF runs many pages and includes HIPAA authorisation. An expiry stamp is "preferable". | A one-page stub. One stamp line sits at the top as body text, with no per-page stamp or footer. | [cited: S16, S22] [obs: dev/dev-10/binder/04_Informed_Consent/ICF_v2.0.pdf] |
| **Protocol** | Typically dozens to 100+ pages. Title page carries number, version, date, IND, sponsor and phase. Includes an amendment summary or version history. Lab tests appear in the SoA and lab manual, and equipment needs are scattered through procedures. Every page has a header or footer with version and date. | 2 pages. One sentence states the required equipment outright ("Site equipment required for protocol procedures: centrifuge, freezer…"), which hands the auditor the answer. No list of local tests, no history, no running header. | [cited: S37] [obs: dev/dev-10/binder/01_Protocol/Protocol_CVB-266-07_v2.0.pdf] [judgment on length] |
| Protocol signature page | One PI-signed page per version, including amendments. | One page for the current version only. With the `superseded_protocol` trap there is no v1.0 signature page beside the v1.0 protocol. | [cited: S19, S22, S27] [obs: dev/dev-02] |
| **IB** | 50–200+ pages, plus an IB acknowledgement/receipt signed by the PI. | A 1-page stub. There is no IB acknowledgement document type. | [cited: S24, S27] [obs: IB_Edition_6.pdf] |
| **CV** | Education (school, degree, year), training, licensure and board certification, often with license number. Institutional title such as "Assistant Professor". Optional signature and date footer (about 60% in the research's suggested mix). | No education section. Title is the study role ("Sub Investigator, Durham Clinical Research Center"). Career history is random per role: a pharmacist was an "Attending Physician"; a PI went "Staff Nurse 2002-2008" and then "Resident 2007-2009"; a lab technician has 52 publications. Every CV is signed unless a defect removes the signature. | [cited: ebinder-structure §3.3] [obs: dev/dev-10/binder/06_Staff/Chaney_Michael/CV_Chaney.pdf, .../Jones_Joshua/CV_Jones.pdf, .../Ellis_Sarah/CV_Ellis.pdf] |
| **License verification** | CA primary-source printout fields: Name, License Type, Primary Status, Secondary Status, School Name, Graduation Year, Address of Record, Issuance Date, Expiration Date, Current Date/Time. The license number is 6 digits, unique only with the type. Renewal cycles vary by state. | Clean fields, but "Original Issue Date" is always expiry minus 6 years. Physicians whose CVs show 2005-era attending posts therefore have in-state licenses first issued in 2021–2022. The board name is always "STATE OF XX — BOARD OF MEDICINE". Real NJ uses "Board of Medical Examiners"; that is cosmetic. | [cited: W4, S35] [obs: dev/dev-10/binder/06_Staff/Hernandez_Lisa/Medical_License_Hernandez.pdf] |
| **GCP (CITI)** | Completion report with Institution Affiliation, Curriculum Group, Course Learner Group, Stage (Basic or Refresher), Record ID, Completion and Expiration dates, and score. TransCelerate recognition statement. Course names distinguish ICH E6(R2) from (R3). | Name, course, provider, dates, Record ID. Course is always "Good Clinical Practice (ICH E6) - Basic". There are no Refresher stages, no R2/R3 distinction and no scores. | [cited: S29, S33 search-only] [obs: .../GCP_Certificate_Chaney.pdf] |
| **CLIA** | Five certificate types: Waiver, PPM, Registration, Compliance, Accreditation. The number's first two digits are a state code, as observed on `45D` Texas and `52D` Wisconsin. The certificate lists specialties with codes (e.g. "HEMATOLOGY (400)"), validity text, and a CMS signer. | Always "Certificate of Accreditation", including central labs that have no accreditor document. The state prefix is random, so a Maryland lab gets `48D` and a North Carolina lab gets `12D`. No specialty table. The lab director is a fresh Faker name drawn at render time and is not in the facts. | [cited: S11, S12, S14] [obs: dev/dev-12 truth: Baltimore lab 48D4962972; dev/dev-03: Covalent NC 12D4777941; render.py:lab_certificate] |
| **CAP** | Lab name and city, director with credentials, `CAP#` and `CLIA#`, "Reinspection should occur prior to <date>", and "Accreditation does not automatically survive a change in director…". There is no begin date field. | Prints "Accreditation Period Begins" (a field the exemplar lacks). No CLIA#, no director. | [cited: S14] [obs: .../Durham_Regional_Clinical_Laboratory/CAP_Certificate.pdf] |
| **Normal ranges** | Lab name, address and CLIA number. Effective or revision date. Director signature. Per-analyte units, sex and age strata, method. | Name and effective date only. The central lab lists "PK plasma concentration: assay LLOQ 0.5" and "Anti-drug antibodies: titer negative", which are assay limits, not reference ranges. | [cited: S27, ebinder-structure §3.15] [obs: dev/dev-10/binder/08_Laboratory/Covalent_Central_Laboratories/Normal_Ranges.pdf] |
| **Delegation log (NIDCR)** | Header: Site Investigator Name, Protocol Number, Site Name. Columns: Staff Name, Role on Study, Responsibilities (legend codes), Staff Initials, Staff Signature, Start Date, (Start) PI Initials/Date, End Date, (End) PI Initials/Date. Footer: version, page number, "Check if final page of log". PI signs at study end. Staff sign "following study-specific and/or task-specific training". | Close in shape, but has no Staff Initials column and no End-date PI initials column. The PI initials date always equals the start date, so the "approved after start" variant (FM-10) cannot be expressed. Staff signature is the typed name. The legend is custom, not NIDCR's. | [cited: W2] [obs: dev/dev-10/binder/07_Delegation_and_Training/Delegation_Log.pdf] |
| **Training log (NIDCR)** | Columns: Printed Name, Signature, Training method (Self/Guided), Training Topic, Date. Header gives site and PI. | Trainee, Topic, Date, Signature (typed name). Everyone is trained on the SIV date. No method, no trainer, no amendment-training rows. | [cited: S21] [obs: .../Protocol_Training_Log.pdf] |
| **Calibration** | ISO/IEC 17025 §7.8: date of calibration **and** date of issue, method, "results only relate to the items…", expanded uncertainty, traceability statement, as-found/as-left when adjusted, decision rule. Freezers and fridges are evidenced by probe calibration plus temperature logs. | Calibration date, next due, PASS, "NIST-traceable", technician name. No issue date, uncertainty, as-found/as-left, model or signature. A -80 °C freezer gets a PASS certificate and has no temperature log. | [cited: W3, S41, S42] [obs: dev/dev-10/binder/09_Equipment/Calibration_FRZ-796.pdf] |
| **Equipment inventory** | Asset ID, make/model, **serial**, location, calibration due. | No serial, so a calibration certificate with a wrong asset ID cannot be reconciled by serial number, which is how a human would resolve it. | [obs: .../Equipment_Inventory.pdf] [judgment] |
| **Financial disclosure** | Sponsor FDF with about 5 Yes/No questions covering self, spouse and dependent children. A statement must be attached if any answer is Yes. | One Yes/No line. `has_disclosable_interest` is always False. | [cited: S8, S22] [obs: build.py] |
| **Distractors** | Real "Other" items: IRB roster (an asterisked ICH record), sponsor letters, notes-to-file, SIV sign-in, monitoring visit log. | Four two-line stubs. The roster stub says "available on request". | [cited: S1 row 4] [obs: dev/dev-10/binder/10_Correspondence/*] |

**Cross-cutting rendering gaps.**
- One date style applies to a whole binder (`world.date_style`). Real binders mix formats by issuer: the 1572 uses mm/dd/yyyy, CMS uses mm/dd/yyyy, and NIDCR logs use `18Jul2024`. There are no ambiguous dd/mm dates. [cited: W1, W2, S12] [obs: world.py:generate]
- Every "wet" signature is extractable text in an italic font, so in extracted text it is identical to a printed name (the dev-10 1572 shows "Regina Werner"). A real wet-ink signature is an image with no text, so a text-only auditor would read it as a blank line. The benchmark never exercises the hardest signature question. [obs: render.py:Renderer.signature] [judgment]
- Indication capitalisation yields "Adults with Chronic migraine". The Faker street names ("747 Norton Rapid") and company names ("Lee Group Hospital") read as synthetic. [obs: dev/dev-10] [judgment, cosmetic]

---

## 2. Coherence issues that are not intended defects

The truth-file scan and the targeted reads found the following. Each binder below also carries an intended defect, so these extra problems contaminate the scoring.

| # | Binder / file | Issue | Root cause | Tag |
|---|---|---|---|---|
| C1 | `holdout/hold-04/binder/Harris_cv.pdf`, `Harris_gcp_cert.pdf` | **Ground-truth corruption.** The pharmacist Jeremy M. Harris and the lab technician Shari S. Harris share a last name. The flat layout path `{last}_cv.pdf` collides, so Shari's PDFs overwrite Jeremy's. Truth lists 2 CVs and 2 GCP certificates. The binder holds 1 of each. A correct auditor flags `training.gcp_missing` for Jeremy Harris (P1) and is scored as a false positive. | `layouts.py` flat uses `{last}` only; `dataset.write` never asserts unique paths. | [obs: truth scan "PATH COLLISION x2"; PDF text shows only Shari] |
| C2 | `holdout/hold-02/binder/03_IRB/Approval_Letter_2026-07-10.pdf` | The letter approves **protocol v2.0 on 05-Jan-2026**, but v2.0 is dated 2026-06-20. The chair signature is dated 10-Jul-2026, six months after the letter date, and the filename still says 2026-07-10. The ICF stamp (2026-07-10) matches no letter. | `defects.py:irb_expired` moves `approval_date` and `letter_date` to activation−360 but leaves the signature date, path and ICF stamp alone. Approval predates the version it approves. | [obs: truth + PDF text] |
| C3 | `holdout/hold-04/binder/irb_Approval_Letter_2026-07-02.pdf` | Same pattern: approves v2.0 on 2026-01-10, but v2.0 is dated 2026-06-08. The ICF stamp 2026-07-02 matches no letter. | `irb_expiring`, same mechanism. | [obs: truth scan] |
| C4 | `dev/dev-03/binder/irb_Approval_Letter_2026-08-19.pdf` | The IRB approves **protocol v1.0 and ICF v2.0** on 2026-08-19, a month after protocol v2.0 (2026-07-20) existed. ICF v2.0 is written for amendment 1, so approving it with protocol v1.0 is incoherent. The realistic shape is an approval of v1.0 + ICF v1.0 dated before v2.0, with no amendment approval on file. | `irb_old_protocol` edits only the protocol version. | [obs: truth] |
| C5 | `holdout/hold-03/.../Investigator Signature Page v2.0.pdf` | The file is named v2.0 but the page reads "Protocol Version 1.0", signed November 21, 2026, months after v2.0 superseded v1.0. A PI does not sign an obsolete version after the amendment. The realistic shape is a v1.0 page signed near the v1.0 date and no v2.0 page. | `protocol_sig_old_version` changes the version and keeps the SIV−3 signature date. | [obs: PDF text] |
| C6 | `dev/dev-10/.../FDA_1572_Jones.pdf`; `holdout/hold-03` | The "former PI" 1572 (Regina Werner) is signed **June 30, 2026**, five days *after* the IRB approved Joshua Jones as PI (June 25). The former PI appears nowhere else: no ended delegation-log row, no CV, no PI-change IRB approval. FM-07's causal story (PI replaced, old 1572 left behind) needs the old 1572 to predate the change. | `form1572_former_pi` rewrites only the name. | [obs: PDF text] [cited: R17 FAQ 7, R15] |
| C7 | `dev/dev-07/.../Protocol_Training_Log.pdf` | The coordinator's training is dated 2026-11-27, one day **after** the audit date (as_of 2026-11-26). A future-dated record is a separate anomaly an auditor could legitimately flag. | `training_after_delegation` sets start+9 days while as_of is SIV+5..20. | [obs: truth scan "FUTURE"] |
| C8 | `dev/dev-11` (pharmacist Kathleen J. Carroll), `holdout/hold-01` (nurse Heather J. Evans) | The delegation **end date 2026-11-18 precedes the start date 2026-11-19**. In a "clean" trap binder, hold-01, this is a real log defect that ground truth says is absent. | `departed_staff` sets end = SIV+1 while start = SIV+0..2. | [obs: truth scan] |
| C9 | `dev/dev-09/binder/icf_v2.0.pdf`; `holdout/hold-05` ICF | The ICF carries "BAYVIEW … APPROVED 2026-08-30" while the only IRB letter dated 2026-08-30 is a submission acknowledgement (dev-09), or no letter exists (hold-05). The stamp is evidence of an approval, so the expected P0 `irb.approval_missing` sits on contradictory evidence. | `irb_ack_only` and `drop_irb_approval` leave `irb_approval_stamp_date` set. | [obs: PDF text, truth scan] |
| C10 | `dev/dev-02` (superseded_protocol trap) | The initial approval (2026-01-22) expires 2027-01-21. The amendment approval (2026-08-17) carries a new expiry of 2027-08-16. Under WCG and Advarra practice the IRB sets continuing review at initial approval, and amendment approvals do not reset it. With activation on 2027-01-07, a realistic reading yields `irb.approval_expiring_soon` (P3) in a binder labelled clean. The checker takes the latest letter's expiry, so the generator and the checker share the same wrong model. | `superseded_protocol` gives each letter its own +364 days. | [cited: S17 "IRB sets continuing-review frequency at initial approval"; S9 56.109(f)] [judgment on non-reset] |
| C11 | `dev/dev-12/binder/1572_Walker.pdf` | `form1572_wrong_irb` names "St. Anne's Hospital Baltimore Institutional Review Board" but keeps the central IRB's Columbia, MD street address. The mismatch is half-applied. | Only `.irb.name` is changed. | [obs: truth] |
| C12 | `dev/dev-02/.../CVs/Cathy Williamson CV.pdf` | The `name_variants` trap renders "Cathy Patrick Williamson, MD, PhD" while the same CV's Degrees field says "MD". The careers also regress (Attending 2012–18, then Resident 2018–20). | Trap edits `person_name` only; `render.py:cv` draws random history. | [obs: PDF text] |
| C13 | Latent, all binders | Central-lab normal ranges are effective at `clia_effective + 120` days, and `clia_effective` can be as late as as_of−100. About 5% of seeds produce a **future-dated** ranges document. None appears in the current 17. | `build.py` normals effective date. | [obs: code arithmetic] |
| C14 | `dev/dev-10/.../Calibration_CFG-210.pdf` | The filename says CFG-210 while the content says CFG-627. That is realistic for mislabelling, but because the inventory has no serial numbers, the auditor cannot tell a typo from a different asset. | Intended defect; see §1 inventory. | [obs] [judgment] |

**Timelines that hold up.** These orderings hold in every binder `[obs: truth scan, code]`. Protocol v1 < v2 < IRB approval < 1572 signature < FDF signature. GCP completion < SIV ≤ delegation start ≤ as_of < activation. Clean-path expiries all fall outside the 90-day warning window.

---

## 3. Missing document types and real-world messiness

**Missing document types that change an auditor's verdict.** Each is cited where a source names it.

- IRB roster or composition (ICH asterisked row 4) and IRB registration with IORG/IRB numbers [cited: S1, S16, S19].
- Continuing-review approvals and amendment approvals as separate letters. IRB acknowledgement of a PI change or new sub-I [cited: S22, failure-modes §3.1 bundles].
- IB acknowledgement/receipt [cited: S24, S27]. Site signature log separate from the delegation log [cited: S24 §6.2].
- Sponsor correspondence and notes-to-file that explain an apparent gap: "sub-I added, sponsor notified, no new 1572" (FP-04), lab address change (FP-05), "central lab CLIA held in central binder" memo [cited: S22, S24 §4.9, R17 FAQ 7].
- Lab director CV, the central-lab manual (which holds central ranges), IP pharmacy manual and shipping records, IP and freezer temperature logs, emergency unblinding procedure (the study is double-blind), sample CRF, eCRF/IRT manuals, SIV attendance log, monitoring visit log, and the PI-signed storage-location table/TOC [cited: S1 rows 6, 18, 19, 21, 23; S19; S41].
- Protocol amendment summary or redline, and superseded ICF versions filed beside current ones (FP-19) [cited: S24, R21].

**Missing messiness.** All tagged `[judgment]` unless cited.

- **Scanned or image-only pages**, skew, OCR noise, rotated landscape logs. There are zero images in 663 PDFs `[obs]`. This is the main reason extraction looks easy.
- **Wet-ink signatures as images** with no text layer, initials-only PI sign-offs, and DocuSign certificate pages appended at the end [cited: R17 FAQ 18 for e-sign].
- **Multi-document PDFs**: a "Start-up packet" holding 1572 + CV + license + FDF, or all CVs merged into one file. **One document split across files**: 1572 page 1 and page 2 or continuation [cited: S3 Q17 stapling].
- **Long documents**: a 100-page protocol and IB where the version, IND and lab tests sit on different pages. The full corpus is about 294k characters, so one binder fits trivially in context `[obs]`. Context-length and retrieval failure modes are untested.
- **Mixed and ambiguous date formats** within one binder, such as 03/04/2026, 2026-03-04, 04Mar2026 and "4 March 2026" [cited: W1, W2].
- **Misfiled and duplicate documents**: a CV in the IRB folder, the same GCP certificate filed twice, uninformative filenames ("scan_0034.pdf"). The generator always files by type and names by content, so filenames are a strong oracle. Only `misleading_1572_filename` and `unsign_1572` break that `[obs: layouts.py]`.
- **DRAFT or SUPERSEDED watermarks and redlines**. `misleading_1572_filename` only touches the filename `[obs: defects.py]`.
- **IRB-stamped consent on every page** with an expiry stamp, and consent addenda and translations [cited: S16, S22].
- **Sub-I added after the 1572**, with or without sponsor notification, and a CRC in Section 6 [cited: R17 FAQ 7, Q33; R38 search-only].
- **Central-lab versus local-lab distinction**: central certificates held by the sponsor, a "see central resources binder" placeholder, primary lab listed and satellite labs omitted (FP-06) [cited: S24 §4.9, R17 FAQ 29].
- **Name realism**: legal names with suffixes, hyphenated or maiden names, nicknames (Robert/Bob), and middle names in some documents only. Only 3 binders exercise `name_variants`, and every other document uses the same `formal` string, so identity matching is mostly exact `[obs: build.py, dataset.SPECS]`.
- **Policy variation per sponsor**: CV signature required or not, a 2-year CV window, GCP as a hard gate. `AuditContext` has CV and GCP windows but no CV-signature toggle, so FP-02 cannot be expressed `[obs: context.py]` [cited: R17 FAQ 23–24, R25].

---

## 4. Failure-mode coverage

### 4.1 Recommended modes (failure-modes.md §3)

| FM | Covered by | Status |
|---|---|---|
| FM-01 IRB ack only | `irb_ack_only` (dev-09) | Covered. Contaminated by the ICF stamp (C9). |
| FM-02 IRB approves old protocol | `irb_old_protocol` (dev-03) | Covered. Incoherent dating (C4). |
| FM-03 ICF v3 unapproved | `consent_unapproved` (dev-12) | Covered. |
| FM-04 IRB lapses before activation | `irb_expired` (hold-02) | Covered. Impossible dating (C2). |
| FM-05 No 1572 | `drop_1572` (dev-05) | Covered. |
| FM-06 1572 unsigned **or undated, or signed by someone else** | `unsign_1572` | Only the fully-unsigned variant. Not covered: signed but undated, or signer ≠ Section 1 name. |
| FM-07 PI replaced, old 1572 only | `form1572_former_pi` | Partial. No PI-change history (C6). |
| FM-08 Sub-I FDF missing | `drop_financial_disclosure:subi` | Covered. |
| FM-09 Delegated physician absent from Section 6 | `form1572_drop_subi` (dev-07) | Covered. |
| FM-10 Start precedes PI approval, or no approval | `delegation_unauthorized` | Only "no approval". "PI initials dated after start" cannot be rendered (§1). |
| FM-11 No GCP | `drop_gcp` | Covered. |
| **FM-12 PI license expired before audit date** | none | **Uncovered.** `license_expired` sets activation−6, which is always after as_of (as_of = activation−14..45). The printout says "Active". |
| FM-13 License valid today, lapses before activation | `license_expired` (dev-06) | Generated, but under the wrong name and tier (§4.3). |
| **FM-14 Local lab missing from 1572 Section 4 while its CLIA and ranges are filed** | none | **Uncovered.** The checker iterates only 1572 labs, so it cannot fire either. |
| FM-15 CLIA expired | `lab_certificate_expired` | Covered. Same "valid today" pattern as FM-13. |
| **FM-16 Ranges for a lab not on the 1572** | none | **Uncovered.** `drop_normal_ranges` is a different mode. |
| FM-17 Calibration lapses before first patient | `calibration_overdue` | Covered. |
| FM-18 Trained on old version | `training_old_version` (hold-04) | Covered. |
| FM-19 GCP outside window | `gcp_expired` | Covered (tier, §4.3). |
| FM-20 CV stale or unsigned | `stale_cv`, `unsign_cv` | Covered. |
| Extras: missing version or date; obsolete marked current; true 1572/license identity mismatch | none | Uncovered. |
| **§3.1 co-occurrence bundles** (staff turnover, amendment, lab switch, credential decay, PI change) | none | **Uncovered.** Defects apply independently. dev-10 stacks 7 unrelated defects with no causal story. The truth has no grouping, so an auditor that explains a cascade as one root cause is not credited. |

### 4.2 Benign traps (failure-modes.md §4)

| FP | Status |
|---|---|
| FP-01 1572 past OMB expiry | **Uncovered.** The OMB expiry is hard-coded to 2029. |
| FP-02/03 CV unsigned or old with no policy | **Uncovered.** No policy-off binder exists, and the context has no CV-signature toggle. |
| FP-04 Sub-I reported to sponsor, not on 1572 | **Uncovered.** This is the direct counterpart of FM-09 and the most important missing pair. |
| FP-05 Lab or IRB address changed, documented | **Uncovered.** `lab_certificate_other_address` is always scored a defect and has no documented twin. |
| FP-06 Satellite labs omitted | **Uncovered.** |
| FP-07 Nurse or pharmacist not in Section 6 | Implicitly present in every binder. Never stressed with a "Research Physician" or a resident on the delegation log. |
| FP-08 Non-IND, no 1572 | Covered (dev-11). |
| FP-09 Central IRB | Always present. There is never a local IRB, so the contrast is untested. |
| FP-10 Name and degree variants | Covered in 3 binders (`name_variants`). |
| FP-11 Two-page 1572 single-sided | n/a (the 1572 is one page). |
| FP-12 Electronic signature | Covered by rendering styles. |
| FP-13 No delegation for clinical-practice tasks | **Uncovered.** |
| FP-14 No calibration when the protocol needs no equipment | **Uncovered.** Every protocol requires 3–4 assets. |
| FP-15 GCP 30 months under a 3-year rule | Covered (`gcp_without_expiry`, dev-02). |
| FP-16 E6(R2) certificate at a US site | **Uncovered.** The course name is never versioned. |
| FP-17 Editorial amendment not yet approved | **Uncovered.** |
| FP-18 Delegation awaiting PI 30 days or less | **Uncovered as a trap, and contradicted.** See §4.3. |
| FP-19 Superseded docs beside current | Protocol and IRB letter covered (`superseded_protocol`). ICF and ranges uncovered. |

### 4.3 Tier disagreements with the research

`findings.py` holds the tiers. The research tiers come from failure-modes.md §3 and the corrections in ebinder-structure.md §5.

| Check (defect) | Benchmark | Research | Reasoning |
|---|---|---|---|
| `license.expired` from `license_expired` | P1 | **P2** (FM-13) | The generated license is valid at as_of, with printout status "Active", and lapses 8–39 days later, before activation. Research separates FM-12 (already expired, P1) from FM-13 (lapses before activation, P2 warning). Rename the defect, add a true FM-12 defect, and split the check. [cited: failure-modes §3] [obs: dev-06 expires 2026-11-20, as_of 2026-11-11] |
| `lab.certificate_expired` | P1 | **P2** (FM-15) | Research tiers lab certification as pre-first-patient. The generated CLIA is also valid at as_of. [cited: FM-15, §1 #16] |
| `lab.certificate_missing` for a **central** lab (hold-03) | P1 | **P2 or benign** | Central-lab CLIA/CAP usually live with the central lab or sponsor. Sites may hold a pointer or memo, and C5 calls a Tier-1 "missing lab_cert" overstated. For a central lab with no pointer, P2 at most. [cited: ebinder-structure §4, C5; S24 §4.9; S22] |
| `form1572.missing` | P0 | **P1** (FM-05) | The duty falls on the sponsor before permitting participation, which makes it an activation gate, not "trial cannot start". [cited: FM-05; C8; R19] |
| `form1572.unsigned` | P0 | **P1** (FM-06) | Same reasoning. [cited: FM-06] |
| `delegation.pi_authorization_missing` (`delegation_unauthorized`) | P1 | **P3** (FP-18) as generated | The generated row starts SIV+0..2, so it has been pending 3–22 days at as_of (dev-10: 5 days). NCI grades 30 days or less as lesser, and the research says "Report as P3, not P1". It becomes P1 only past 30 days. Add the age to the defect. [cited: FP-18, R13] [obs: dev-10 start 2026-11-12, as_of 2026-11-17] |
| `training.gcp_expired` | P2 | **P3** by default, **P1** if configured as a gate (FM-19) | P2 matches neither. Tie the tier to a policy flag in `AuditContext`. [cited: FM-19, §1.1] |
| `license.missing` for a **sub-I** (hold-05) | P1 | **P2** (judgment) | C4/C5: license is an IRB or sponsor requirement ("when appropriate"), and sub-I qualifications are not regulatory. Keep P1 for the PI under a configured policy. [cited: C4, C5, S17] |
| `cv.unsigned` | P3 | **Not a finding** unless a policy is configured (FP-02) | There is no policy toggle, so this is always a finding. [cited: FP-02, R17 FAQ 24] |
| `ib.missing` | P2 | Unranked in research | 1572 Item 9 commits the PI to having read the IB, and ICH row 1 is asterisked. I would grade it P1 for an IND study. [judgment] [cited: W1, S1] |
| `irb.protocol_version_not_approved` | P0 | P0, except FP-17 | Correct for the substantive amendment generated. Needs an editorial-amendment twin. |

---

## 5. Top 10 generator changes, prioritized

| # | Change | Effort | Why it matters for evaluating an auditor |
|---|---|---|---|
| 1 | **Make the ground truth self-verifying.** In `dataset.write`, assert unique `doc.path` and assert the on-disk count equals the truth count. Add `{first}` to flat-layout person filenames. Port the truth scanner used for this review into a test that fails on future-dated records, approval before the approved version date, end before start, an ICF stamp with no matching approval, and letter or signature date drift. Regenerate holdout. | S | hold-04 currently penalises a correct `training.gcp_missing` (C1). Every other coherence bug in §2 would be caught on regeneration. |
| 2 | **Rewrite date-shifting defects as causal stories.** `irb_expired`/`irb_expiring`: keep the amendment approval, move the *initial* approval and continuing-review date. `irb_old_protocol`: approval dated before v2.0 with ICF v1.0. `protocol_sig_old_version`: v1.0 page signed at the v1 date. `form1572_former_pi`: old PI's 1572 dated before the PI change, plus an ended delegation row and a PI-change approval. `training_after_delegation` stays ≤ as_of. `departed_staff` end ≥ start. `irb_ack_only`/`drop_irb_approval` remove the ICF stamp. | M | These fix C2–C9. Today an auditor can be "right" from the wrong evidence, or be marked wrong for flagging a real second anomaly. Holdout scores are not trustworthy until this lands. |
| 3 | **Align tiers and split checks with the research.** Split `license.expired` into expired-at-audit (P1) and lapses-before-activation (P2), and do the same for lab certificates. Make 1572 missing or unsigned P1. Age-gate delegation authorisation at 30 days. Policy-flag GCP, CV signature and CV age. Downgrade central-lab certificates. Add a true FM-12 defect. | S | Tier-weighted scores currently reward the wrong severities (§4.3). A tier mistake directly misranks findings for the user. |
| 4 | **IRB history model.** Initial approval, continuing review and amendment approvals as separate Certificates of Action. Expiry anchored to continuing review. Approved-documents lists include IB and ads. IRB registration numbers, a named chair, and "approve with conditions" and "defer" negatives. Roster document. | M | IRB coverage is the only P0 family (FM-01..04). The current one-letter model teaches the wrong rule, which the checker shares (C10). |
| 5 | **Explanatory-document traps (counterfactual pairs).** Notes-to-file and sponsor correspondence for FP-04 (sub-I reported, not on 1572), FP-05 (lab or IRB address change), FP-17 (editorial amendment), a central-lab "see central binder" memo, CRC listed in Section 6, FP-01 (OMB date passed), FP-13/14/16. Emit each as a pair with the corresponding defect binder. | M | Precision on prose exceptions is exactly where an LLM auditor beats a rules engine, and the benchmark measures none of it (§4.2). Pairs isolate whether the auditor read the explanation. |
| 6 | **Noise and rendering layer.** Per-issuer date formats, including ambiguous dd/mm. Image-only scanned pages with skew and an OCR-able noise level. Wet signatures and initials as images with no text. Fillable 1572 field values in AcroForm widgets. Multi-document PDFs and split 1572s. Misfiled and duplicate files and uninformative filenames. Keep these as a seeded per-binder "messiness profile" so clean and noisy versions of the same world can be compared. | L | Extraction is currently trivial: 0 images in 663 PDFs, and filenames match content. Real failure is dominated by reading signatures and scanned forms. Paired clean and noisy worlds separate extraction error from reasoning error. |
| 7 | **Form fidelity for the high-stakes forms.** A 1572 that follows W1 (2 pages, items 1–11, Item 10 DATE mm/dd/yyyy, Item 11 signature, 9 commitments, checkboxes, "Page 1 of 2"). CITI-style completion report with Stage and Refresher and R2/R3 course names. CLIA with type, specialty table and a state-consistent prefix. CAP with CLIA# and director. License printout with CA-style fields. ISO 17025 calibration fields plus temperature logs. NIDCR DoR and training columns, including PI-initials dates distinct from start dates. | M | Field placement and label conventions are what an extractor must learn: "Reinspection should occur prior to" as expiry, Item 10 as the date. The FM-10 and FM-06 variants cannot be expressed without these columns. |
| 8 | **Uncovered failure modes and bundles.** FM-12, FM-14 (checker extension needed), FM-16, FM-06 variants (undated; signed by delegate), FM-10 (approved after start), version or date missing, obsolete marked current. Add the five §3.1 cascades as composite defects whose truth groups the findings under one root cause. | M | These cover 6 of the 20 recommended modes and all of the realistic co-occurrence. A grouping lets evaluation credit root-cause explanations, not only finding counts. |
| 9 | **Long-context documents.** Protocols of 60–150 pages with a running header (version and date), amendment summary, SoA, a lab-test list naming local and central tests, and equipment buried in procedures (delete the giveaway equipment sentence). IB of 50+ pages with an acknowledgement page. ICF of 10+ pages with per-page stamps. | M | Retrieval and context-window failures are untested. The corpus is about 294k characters in total. The protocol currently hands over `required_equipment` verbatim. |
| 10 | **Person realism and scale.** Role-consistent career histories, education, and licenses listed on CVs. Institutional titles. License issue dates consistent with career. Name variants on by default (nicknames, suffixes, maiden names) at a seeded rate, not in 3 binders. More binders per defect: most defects appear once, and holdout has 5 binders. | S–M | Identity resolution (FM-21, FP-10) is a top real-world error source. With one instance per defect, a single extraction miss swings the metric. Random careers create LLM-detectable red herrings, such as a pharmacist who was an attending physician. |


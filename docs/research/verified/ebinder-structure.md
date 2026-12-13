# Verified: eBinder Structure and Document Field Exemplars (US single-site IND drug study)

**Prepared:** 2026-12-11. **Scope:** site-held eISF / regulatory binder for a US, single-site, IND drug study.
**Method:** every primary PDF/DOCX below was downloaded and text-extracted, or fetched as a web page, this session. Items marked *(search only)* were seen only in a web-search result summary; the page itself was not read, so treat them as lower confidence.

**Source-type tags:** `REG` regulation or official government form. `GUID` regulator/ICH guidance (non-binding). `TMPL` NIH or institutional template. `VEND` vendor or commercial IRB material. `INF` my inference, not stated by a source.

## 0. Source register

| ID | Source | Type | Access |
|---|---|---|---|
| S1 | ICH E6(R3) consolidated Step 4, adopted 16 June 2026. https://ich.org/wp-content/uploads/2026/10/ICH-E6R3_Step4_FinalConsolidatedGuideline_2026_0616_.pdf (byte-identical to the database.ich.org copy cited in `ebinder-spec.md`) | GUID | PDF read |
| S2 | Form FDA 1572. https://www.fda.gov/media/71816/download | REG | PDF read |
| S3 | FDA Information Sheet "FAQ – Statement of Investigator (Form FDA 1572)", cover dated May 2010. https://www.fda.gov/media/78830/download | GUID | PDF read |
| S4 | FDA 1572 FAQ landing page (lists June 2010, Final). https://www.fda.gov/regulatory-information/search-fda-guidance-documents/frequently-asked-questions-statement-investigator-form-fda-1572 | GUID | page read |
| S5 | Federal Register, 20 May 2021, draft Rev. 1 of the 1572 FAQ (signature waivers). https://www.govinfo.gov/content/pkg/FR-2021-05-20/pdf/2021-10612.pdf | GUID | *(search only)* |
| S6 | Form FDA 3455. https://www.fda.gov/media/69872/download | REG | PDF read |
| S7 | Form FDA 3454. https://www.fda.gov/media/70465/download | REG | PDF read |
| S8 | FDA guidance "Financial Disclosure by Clinical Investigators" (Feb 2013). https://www.fda.gov/media/85293/download | GUID | PDF read |
| S9 | 21 CFR 312.53, 312.62; 21 CFR 56.106, 56.109, 56.115; 45 CFR 46.109; 42 CFR 493.1291. Read via the eCFR versioner API (date 2026-12-01), e.g. https://www.ecfr.gov/api/versioner/v1/full/2026-12-01/title-21.xml?part=56&section=56.109. The WebFetch route to ecfr.gov is bot-blocked. | REG | XML read |
| S10 | CMS "CLIA Certification Quick Start Guide" (Nov 2026). https://www.cms.gov/files/document/clia-certification-quick-start-guide.pdf | REG/GUID | PDF read |
| S11 | CMS "How to Obtain a CLIA Certificate". https://www.cms.gov/regulations-and-guidance/legislation/clia/downloads/howobtaincliacertificate.pdf | GUID | PDF read |
| S12 | CMS-issued CLIA Certificate of Accreditation (Texas DSHS lab, 08/03/2026 to 08/02/2028). https://www.dshs.texas.gov/sites/default/files/LAB-Tests/docs/Accreditation/clia-certificate-08032026-08022028.pdf | REG (real exemplar) | PDF read |
| S13 | CLIA number structure. HL7 THO https://terminology.hl7.org/NamingSystem-CLIA.html and AHCA/NCAL blog | GUID | *(search only)* |
| S14 | CAP Certificate of Accreditation (Wisconsin State Lab of Hygiene, 2025–2027). https://www.slh.wisc.edu/wp-content/uploads/2025/12/CAP-Accreditation-Certificate_Henry-Mall_2025-2027.pdf | VEND (real exemplar) | PDF read |
| S15 | CAP two-year inspection cycle. https://documents.cap.org/documents/2018-guide-to-accreditation.pdf | VEND | *(search only)* |
| S16 | WCG IRB "Information about your WCG IRB documents" initial-approval packet sheet (12 Oct 2020). https://catalogues.ema.europa.eu/sites/default/files/document_files/InitialReviewNotice_37742718.pdf | VEND | PDF read |
| S17 | Advarra IRB Handbook v6 (July 2024). https://northmemorial.com/wp-content/uploads/2025/09/Advarra-IRB-Handbook-v.6-July-30-2024.pdf | VEND | PDF read |
| S18 | OHRP IORG/IRB/FWA number examples. https://uthsc.edu/research/regulatory-support/irb/about/fwa-and-registration.php and https://www.hhs.gov/ohrp/register-irbs-and-obtain-fwas/forms/irb-registration-form/index.html | GUID | *(search only)* |
| S19 | NIDCR "Essential Documents Storage Location Table Template" v2.0, 21May2026. https://www.nidcr.nih.gov/sites/default/files/2026-07/essential-documents-storage-location-table-template.docx | TMPL | DOCX read |
| S20 | NIDCR "Delegation of Responsibilities (DoR) Log" v5.0, 18Jul2024. https://www.nidcr.nih.gov/sites/default/files/2026-05/delegation-responsibilities-log.docx | TMPL | DOCX read |
| S21 | NIDCR "Training Log" v5.0, 27Aug2021. https://www.nidcr.nih.gov/sites/default/files/2021-10/Training-Log-v5-102021.docx | TMPL | DOCX read |
| S22 | NCCIH (NIH) "Essential Regulatory Documents Guidance and Binder Tabs" v2.0, 24Apr2013. https://files.nccih.nih.gov/s3fs-public/CR-Toolbox/Regulatory_Binder_Guidance_and_Tabs_ver2_07-17-2015.pdf | TMPL | PDF read |
| S23 | Penn Medicine "Essential Documents". https://www.med.upenn.edu/clinicalresearch/essential-documents.html | TMPL | page read |
| S24 | Medical College of Wisconsin "Basic Study Binder Footprint" (MCW's Florence eBinders template). https://train.mcw.edu/ResearchTraining/comms/ebinders/Basic-Study-Binder-Footprint.pdf | TMPL/VEND | PDF read |
| S25 | Veeva SiteVault help, "Site eBinder". https://sites.veevavault.help/gr/sitevault/eisf-ebinder/site-ebinder-about/ | VEND | page read |
| S26 | Veeva, "eISF Reference Model: The Case for Standardization". https://sites.veeva.com/resources/eisf-reference-model-the-case-for-standardization/ | VEND | page read |
| S27 | CDISC TMF Reference Model controlled terminology (NCI EVS). https://evs.nci.nih.gov/ftp1/CDISC/TMF/TMF%20Terminology.txt | GUID (standard) | TXT read |
| S28 | DIA "TMF Reference Model" overview presentation (v3.1 era). https://www.DIAGlobal.org/en/-/media/diaglobal/files/resources/areas-of-interest/data-and-data-standards/tmf-reference-model-presentation.pdf | GUID (standard) | PDF read |
| S29 | CITI Program GCP series page. https://about.citiprogram.org/series/good-clinical-practice-gcp | VEND | page read |
| S30 | NIH NOT-OD-16-148 (GCP training policy). https://grants.nih.gov/grants/guide/notice-files/NOT-OD-16-148.html | GUID (NIH policy) | page read |
| S31 | NIDA GCP Training SOP v1.1 (eff. 01.01.17). https://nida.nih.gov/sites/default/files/nida_gcp_training_sop_final_1.3.17.pdf | TMPL (NIH policy) | PDF read |
| S32 | TransCelerate mutual recognition, CTTI slides. https://ctti-clinicaltrials.org/wp-content/uploads/2021/07/CTTI_GCP_Meeting_Jacobsen.pdf | VEND | *(search only)* |
| S33 | CITI completion-report field labels: EVMS template and Stanford IRB CITI page https://irb.stanford.edu/education-compliance/training/citi | TMPL | *(search only)* |
| S34 | NCI CTEP Registration and Credential Repository (RCR). https://www.ctg.queensu.ca/docs/public/rcr_notification/IntroductiontoRCR_20170828.pdf | GUID (NCI) | *(search only)* |
| S35 | Medical Board of California, license verification sample. https://www.mbc.ca.gov/License-Verification/License-Verification-Sample.aspx | REG (state) | page read |
| S36 | Other state board lookups (GA, TX, AK, MD). e.g. https://medicalboard.georgia.gov/look-licensee | REG (state) | *(search only)* |
| S37 | NIH-FDA Phase 2/3 IND/IDE Protocol Template v1.0 (7 Apr 2017). https://si.biostat.washington.edu/sites/default/files/modules/Protocol-Template-Version-1.0-040717.pdf | TMPL | PDF read |
| S38 | FDA E6(R3) guidance page (Sept 2025, Final Level 1). https://www.fda.gov/regulatory-information/search-fda-guidance-documents/e6r3-good-clinical-practice-gcp and Annex 2 page (Dec 2026, Final Level 1, docket FDA-2024-D-5601). https://www.fda.gov/regulatory-information/search-fda-guidance-documents/e6r3-good-clinical-practice-annex-2 | GUID | pages read |
| S39 | FDA "IND Renumbering". http://www.fda.gov/drugs/investigational-new-drug-application-ind/investigational-new-drug-ind-renumbering | GUID | page read |
| S40 | FDA document at https://www.fda.gov/media/128252/download (IND numbers padded to six digits with leading zeros on forms). The PDF is image-only, so I could not extract text. | GUID | *(search only)* |
| S41 | Freezer temperature logs. Univ. of Leicester SOP S-1042 App. 1b https://le.ac.uk/-/media/uol/docs/research/regi/sop/s1042/s1042appendix-1b-freezer-temperature--log20240501v12.pdf ; USF min/max log https://usf.edu/research-innovation/research-support/comparative-medicine/documents/cmdc/c020-refrigerator-temperature-log.pdf | TMPL | *(search only)* |
| S42 | ISO/IEC 17025:2017 §7.8 calibration-certificate content. A2LA https://a2la.org/common-calibration-certificate-findings/ and NIST 7.8 crosswalk https://www.nist.gov/document/7-8-17025-crosswalk-reporting-results-20180201pdf | GUID (standard) | *(search only)* |

**Not reachable or not public.** UMN CTSI Florence single-site template PDF returned 404. The Florence page that search results described as hosting an eISF Reference Model (https://www.florencehc.com/?p=8545) contained only marketing copy when fetched. I found no public Complion or Advarra eISF folder taxonomy. I found no Duke, Johns Hopkins or UCSF binder tab set in search. No NIA-hosted tab set surfaced: the NIH "Clinical Research Toolbox" binder tabs that search returned are NCCIH's (S22). For NCI CTEP I found RCR credential requirements (S34), not binder tabs. Penn's drug-study binder template DOCX sits under a `/secure/` path and was not fetched.

---

## 1. ICH E6(R3) Appendix C: pre-start (asterisked) essential records

**Framing (S1, GUID).**
- Appendix C begins on guideline p.75 (PDF p.83). The Essential Records Table is on pp.79–81.
- The table header reads: "If these trial records are produced, they are considered essential and should be retained".
- The table note reads: "An asterisk (*) identifies those essential records that should generally be in place prior to the start of the trial (see section C2.5)."
- C.3.2 says the table "is not an exhaustive list". C.3.3 says some records' "presence and nature are dependent on the trial design, trial conduct and risk proportionate management of the trial and may not be produced."
- C.2.3 names the investigator's repository: it "may also be referred to as the investigator site file (ISF)".
- C.2.10 says some records are kept "only by the sponsor (e.g., those related solely to sponsor activities such as data analysis) or only by the investigator/institution (e.g., those that contain confidential participant information)".
- C.2.12 allows non-trial-specific records to be "retained outside the trial-specific repositories (e.g., Investigator's Brochure, master services agreements, standard operating procedures, validation records)".
- **Important.** Unlike the location columns familiar from the R2 table, the R3 table as extracted has no per-party location column (S1). Whether a record belongs in the ISF is therefore an interpretation (INF).

**Asterisked rows, quoted exactly (S1).** "Site?" is my inference about the usual holder (INF) unless another source is cited.

| # | Exact record name (asterisk placement as printed) | Site? |
|---|---|---|
| 1 | Investigator's Brochure or basic product information brochure (e.g., summary of product characteristics, package leaflet or labelling)* | Yes, shared with sponsor (Penn lists IB as shared, S23) |
| 2 | Signed protocol* and subsequent amendments during the trial | Yes, shared (S23) |
| 3 | Dated, documented approval/favourable opinion of IRB/IEC of information provided to the IRB/IEC* | Yes |
| 4 | IRB/IEC composition* | Yes, or a link to the IRB's online roster (S16, S17) |
| 5 | Regulatory authority(ies) authorisation, approval and/or notification of the protocol* and of subsequent amendments during the trial (where required) | Usually sponsor; the site typically gets a sponsor "approval to initiate" letter (S22 "Sponsor Correspondence") |
| 6 | Sample of data acquisition tools (e.g., case report forms (CRFs), diaries, clinical outcome assessments, including patient-reported outcomes) that are provided to the investigator and/or IRB/IEC* | Yes ("Case Report Form Sample", S23) |
| 7 | Sample of information given to trial participants*, comprising "Informed consent materials (including all applicable translations)", "Any other documented information (e.g., instructions for use of an investigational product or a device)", and "Advertisement for participant recruitment" | Yes |
| 8 | Arrangement between parties on the financial aspects of the trial* | Contracts office (see §4) |
| 9 | Insurance statement* | Contracts office or sponsor (see §4) |
| 10 | Signed agreement between involved parties,* for example: Investigator/institution and sponsor; Investigator/institution and service providers; Sponsor and service providers; Sponsor and IDMC and/or adjudication committee members | Contracts office (see §4) |
| 11 | Documentation of selection, assessment* and oversight of service providers conducting important trial-related activities | Mostly sponsor |
| 12 | Relevant documents evidencing qualifications of investigator(s) and sub-investigator(s) (e.g., curriculum vitae) involved in conducting the trial* | Yes |
| 13 | Trial-specific training records* | Yes |
| 14 | Documentation of delegation of trial-related activities by the investigator* | Yes |
| 15 | Signature sheet documenting signatures and initials, unless only electronic signatures are used (of investigator and individuals delegated by the investigator)* (can be combined with documentation of delegation above) | Yes |
| 16 | Normal value(s)/range(s) for medical/laboratory/technical procedure(s) and/or test(s) included in the protocol* | Yes, if local lab |
| 17 | Certification or accreditation or other documentation including of validation (where required) to confirm the suitability of medical/laboratory/technical procedures/tests used during the trial conduct* | Yes, or a central-resources link (S24) or a memo (S22) |
| 18 | Instructions for handling of investigational product(s) and trial-related materials (if not included in protocol or Investigator's Brochure), for example, pharmacy manual* | Yes, or pharmacy |
| 19 | Shipping records for investigational product(s) and trial-related materials* | Yes, or pharmacy |
| 20 | Certificate(s) of analysis of investigational product(s) shipped* | Sponsor TMF only (S23) |
| 21 | Emergency decoding procedures for blinded trials* | Yes, if blinded |
| 22 | Master randomisation list* | Sponsor (INF) |
| 23 | Instructions for use of important trial-specific systems (e.g., interactive response technologies (IRTs) user manual, electronic CRF (eCRF) manual)* | Yes |
| 24 | Records demonstrating fitness for purpose (e.g., maintenance and calibration) for equipment used for important trial activities* | Yes |
| 25 | Site monitoring reports (including site selection,* initiation,* routine and close-out) | Sponsor writes them. The site usually holds visit logs, confirmation letters and follow-up letters (S24 §3.1). |
| 26 | Documentation of trial-specific computerised system validation (e.g., specifications, testing, validation report, change control)* | Sponsor |
| 27 | Documentation of the assessment of fitness for purpose for non-trial-specific computerised systems used in the trial (e.g., clinical practice computerised systems)* | Site-relevant, e.g. EHR (MCW files "Facility Standards (EPIC, Part 11 Compliance, etc.)", S24) |
| 28 | Documentation relating to the statistical considerations and analysis (e.g., sample size calculations,* …) | Sponsor |
| 29 | Trial-specific plans (e.g., risk management,* monitoring,* safety,* data management,* data validation* and statistical analysis) and procedures | Sponsor |
| 30 | Procedures,* meeting minutes and submissions to the IDMC/adjudication committee(s) | Sponsor |

**Re-check against the consolidated PDF (2026-12-12).** Fetched https://database.ich.org/sites/default/files/ICH%20E6(R3)_Step4_FinalConsolidatedGuideline_2026_0616_.pdf (HTTP 200, 99 pages) and extracted the text. Appendix C starts on printed p.75 (PDF p.83). The Essential Records Table runs over printed pp.79-81 (PDF pp.87-89). All 30 asterisked rows above match the table word for word, including the partial asterisks in rows 25, 28, 29 and 30. No differences in names or asterisk placement. Two additions: (a) the table has 53 rows in all, so 23 rows are not asterisked, and the list below names only the site-relevant ones; the rest are sponsor-held or post-start (specimen handling and storage, IP label sample, IP storage, relabelling and destruction, treatment allocation and decoding, centralised monitoring, communications and meetings, audit certificate, data finalisation, interim and final trial reports, data in the acquisition tools); (b) row 7 has three sub-items and `src/oracle/graph/essential_records.py` records them as 15a to 15c. The registry has 55 Appendix C rows on that basis, and two US rows (1572, financial disclosure) that are not in Appendix C.

**Not asterisked but site-relevant (S1).** Completed signed and dated informed consent forms. Completed participant identification code list and enrolment log. Safety notifications. Source records. Investigational product(s) accountability at investigator site. Documentation of investigational product storage conditions. Completed participants screening log. Records and reports of noncompliance including protocol deviations and corrective and preventative actions. These accrue after start, so an activation audit should not demand them (INF).

**Annex 1 text the auditor relies on (S1).**
- §2.3.3: "Documentation of delegation should be proportionate … In situations where the activities are performed as part of clinical practice, delegation documentation may not be required."
- §2.4.2: "Before initiating a trial, the investigator/institution should have a documented and dated approval/favourable opinion from the IRB/IEC for the trial protocol, informed consent materials, participant recruitment procedures (e.g., advertisements) and any other trial-related information to be provided to participants."
- §2.5.1: "The investigator/institution should sign the protocol or an alternative contract to confirm agreement with the sponsor."
- **No mention of licenses.** E6(R3) never names a medical license. Licensure comes from state law and from IRB, sponsor or institutional policy (S17 §2.4, S22).

**US status.** FDA lists E6(R3) (Principles + Annex 1) as "Final Level 1 Guidance", September 2025. It lists Annex 2 as "Final Level 1 Guidance", December 2026, published combined with Principles and Annex 1 (S38). Both are GUID.

---

## 2. Folder conventions

### 2.1 What published conventions look like

| Convention | Top-level structure (exact names where read) | Source |
|---|---|---|
| CDISC/DIA TMF Reference Model | 11 zones, in this order: Trial Management; Central Trial Documents; Regulatory; IRB or IEC and other Approvals; Site Management; IP and Trial Supplies; Safety Reporting; Central and Local Testing; Third Parties; Data Management; Statistics. Numbering 01–11 follows this order (INF). | S28 (list); S27 (codelist names) |
| TMF-RM, site-relevant artifacts (Site Management Zone) | Acceptance of Investigator Brochure; Form FDA 1572; Financial Disclosure Form; Principal Investigator Curriculum Vitae; Sub-Investigator Curriculum Vitae; Other Curriculum Vitae; Site Staff Qualification Supporting Information; Site Evidence of Training; Site Training Material; Site Signature Sheet; Protocol Signature Page; Protocol Amendment Signature Page; Clinical Trial Agreement; Confidentiality Agreement; Indemnity; Investigator Regulatory Agreement; Investigators Agreement (Device); Site Contact Details; Trial Initiation Monitoring Report; Monitoring Visit Report; Visit Log; Subject Identification Log; Protocol Deviations; Notification to Investigators of Safety Information; Filenote. TMF-RM has no separate delegation-log artifact: "Site Signature Sheet" is defined as "Documentation tracking the task delegation made by the principal investigator to the site personnel". | S27 |
| TMF-RM, IRB zone | IRB or IEC Submission; IRB or IEC Decision; IRB or IEC Composition; IRB or IEC Compliance Documentation; IRB or IEC Progress Report; Other Approvals | S27 |
| TMF-RM, Central and Local Testing | Normal Ranges ("acceptable limits for a measurement"); Certification or Accreditation; Head of Facility Curriculum Vitae; Laboratory Validation Documentation; Sample Storage Condition Log; Record of Retained Samples | S27 |
| Veeva SiteVault | Site eBinder only: "SOPs & Policies Folder". Site and Study eBinders: "Staff Folder" (CV, Medical License, Signature & Initials, Training Evidence); "Partner Organizations Folder" with "IRBs/IECs Folder" (IRB/IEC Compliance, IRB/IEC Composition) and "Labs Folder" (Lab Certification, Lab Director Qualifications, Lab Normal Ranges). Veeva says one document may sit in several folders at once. The full study-eBinder tree was not on the page. | S25, S26 |
| Florence eBinders (MCW enterprise template) | 1.0 Study Subject Information; 2.0 IRB and Safety Committee Reviews; 3.0 External Monitoring and Auditing; 4.0 Sponsor Documents; 5.0 Communications; 6.0 General Regulatory and Personnel Management; 7.0 Feasibility and Qualification; 8.0 Contracts and Financials (access "only granted to Investigator & Coordinator roles"). Florence has no single vendor-wide default; institutions configure their own. | S24 |
| NIDCR (NIH) | Tabs in order: Protocol and Amendments; IRB-Approved Consent Documents; IRB Documentation; IRB Approvals and Correspondence; Investigator Qualification Documentation; Investigator's Brochure; FDA Form 1572 and 1571; Financial Disclosure Forms; Study Communication; Delegation of Responsibilities (DoR) Log; Clinical Research and Study Training; Screening/Enrollment Log; Signed Consent Documents; Study Product Records; Local Clinical Lab Certificates / Reference Ranges; Specimen Tracking Log; Unanticipated Problems; Serious Adverse Events (SAEs); Protocol Deviations; Clinical Site Monitoring Visits; Other. A PI-signed storage-location table at the front "will serve as the Table of Contents". | S19 |
| NCCIH (NIH) | Same family as NIDCR, plus "FDA Documents", "Sponsor Correspondence" and "Data Safety and Monitoring Documents". "Store items in reverse chronological order." Each tab carries an applicability note, e.g. "Required for clinical studies regulated by the FDA under … (IND) and … (IDE) procedures". | S22 |
| Penn Medicine | Correspondence (IRB, Penn Reviewing Entities, Sponsor/CRO, General). Study Documents (Protocol/Protocol Amendments …; Informed Consent & HIPAA Authorization; Case Report Form Sample; Investigator's Brochure/Device Manual; FDA Forms as applicable; Lab Documents (CLIA/CAP)). Study Tracking Logs. Research Personnel (CV, licenses, training; Delegation of Authority Log). Other. | S23 |

### 2.2 Recommended canonical layout (layout `CANON`)

This layout is my synthesis (INF). Each folder maps to the sources above. Use two-digit prefixes so the order survives in file systems.

```
00_Binder_Admin/            storage-location table / TOC (S19), notes-to-file index
01_Protocol/                protocol vN.N (title page), protocol signature page per version,
                            amendment summaries/signature pages, protocol version log (S22)
02_Investigators_Brochure/  IB edition/version, IB acknowledgement/receipt (S24, S27)
03_IRB/
   03.1_Approvals/          initial approval letter or Certificate of Action, amendment approvals,
                            continuing-review approvals (S16, S22)
   03.2_Approved_Consent/   IRB-stamped ICF versions, consent version log (S16, S22)
   03.3_Participant_Materials/  ads, diaries, other approved materials (S1 row 7)
   03.4_IRB_Documentation/  roster/composition, IRB registration (IORG/IRB no.), FWA if applicable (S19, S22)
   03.5_Correspondence_Submissions/
04_FDA_and_Sponsor_Regulatory/
   04.1_Form_FDA_1572/      signed 1572(s) (S2)
   04.2_Financial_Disclosure/  sponsor FDF per person listed on the 1572 (S19, S22)
   04.3_Sponsor_Correspondence/  sponsor approval-to-initiate, IND acknowledgement copy if provided (S22)
05_Personnel/
   05.1_<Lastname_Firstname>/  CV, license + verification printout, GCP certificate, HSP certificate
   05.2_Delegation_Log/     DoA/DoR log (S20)
   05.3_Signature_Log/      site signature sheet, if separate from DoA (S1 row 15, S24 §6.2)
   05.4_Protocol_Training/  protocol-specific training log, SIV attendance (S19, S21)
06_Laboratory/
   06.1_<Lab_Name>/         CLIA certificate, CAP certificate, normal ranges, lab director CV (S22, S25, S27)
07_Equipment/
   07.1_<Asset_ID>/         calibration certificate(s), maintenance log, temperature logs (S1 row 24, S24 §4.8)
08_Investigational_Product/ pharmacy manual, shipping records, temperature logs (S1 rows 18–19)
09_Study_Systems/           eCRF/IRT manuals, sample CRFs (S1 rows 6, 23)
10_Monitoring/              monitoring visit log, SIV confirmation/follow-up letters (S24 §3)
11_Safety/                  IND safety reports, SAE (post-start; empty at activation)
12_Subject_Logs/            screening/enrollment/ID code logs (post-start; empty at activation)
99_Other/                   certificates of confidentiality, notes to file
```

Contracts, budgets and insurance are deliberately absent (see §4).

### 2.3 Alternative realistic layouts

**`ALT_FLORENCE` (MCW-style numbered sections, S24).** Use dotted numbering and subject-first ordering. Put CLIA and CAP in a separate "Central Resources" binder, referenced by a placeholder file. The 1572, DoA, signature log and FDF sit together under "General Regulatory".
```
1.0 Study Subject Information/   1.1 Individual Subject Folders  1.2 Logs  1.4 Decoding Procedures  1.5 Example Blank Source Worksheets
2.0 IRB and Safety Committee Reviews/  2.1 Initial IRB Protocol (IRB Approval; Informed Consent or Assent; IRB Correspondence;
                                       IRB Roster at date of Initial and Final Review)  2.2 Protocol Amendments  2.3 Continuing Progress Reports
3.0 External Monitoring and Auditing/  3.1 Site Initiation Visit  3.4 Monitor Visit Log
4.0 Sponsor Documents/  4.1 Protocols (Sponsor Protocol; Redline Version; Signature Page)  4.2 Investigator Brochure (… ; Acknowledgement Receipt)
                        4.3 Informed Consent or Assent  4.6 Sample Case Report Forms  4.7 Operations Manuals
                        4.8 MCW Equipment Maintenance Records (Calibration Records; Temperature Log Maintenance)
                        4.9 Local Laboratory Documents (Lab Normal Reference; CLIA -> "See Central Resources Binder"; CAP -> same)
                        4.10 Pharmacy
5.0 Communications/
6.0 General Regulatory and Personnel Management/  6.2 Regulatory Documents (Delegation of Authority Log; Site Signature Log; FDA 1572;
                        Financial Disclosure Forms)  6.3 Notes to File  6.4 Staff Qualifications & Training (folder per team member)
```

**`ALT_NIH` (NIDCR/NCCIH tab style, S19, S22).** Use flat named tabs with no numbering, or "Tab 1..N". Files run in reverse chronological order. A signed storage-location table at the front. Licenses are filed behind each investigator's CV (S22).
```
Storage_Location_Table_signed.pdf
Protocol and Amendments/  IRB-Approved Consent Documents/  IRB Documentation/  IRB Approvals and Correspondence/
Investigator Qualification Documentation/  Investigator's Brochure/  FDA Form 1572 and 1571/  Financial Disclosure Forms/
Study Communication/  Delegation of Responsibilities (DoR) Log/  Clinical Research and Study Training/
Screening-Enrollment Log/  Signed Consent Documents/  Study Product Records/
Local Clinical Lab Certificates - Reference Ranges/  Specimen Tracking Log/  Serious Adverse Events (SAEs)/
Protocol Deviations/  Clinical Site Monitoring Visits/  Other/
```

**Variation knobs for the generator (INF).**
- Staff documents grouped per person (CANON, Florence) or per document type (NIH).
- Lab credentials in the binder, a placeholder "see central binder" note (S24), or a memo that the lab "maintains CLIA certification" (S22).
- Signature log separate (S24) or combined with the DoA (S1 row 15, S27).
- Equipment under its own folder (CANON) or under Sponsor Documents (Florence). The NIH layout has no equipment tab; equipment goes under "Other".

---

## 3. Field-level exemplars

Formats marked "synthetic" are my recommendations for generated data (INF). Everything else is cited.

### 3.1 Form FDA 1572 (S2 = form; S3 = FAQ; S9 = 312.53(c))

| Element | Exact form content |
|---|---|
| Header | "STATEMENT OF INVESTIGATOR (TITLE 21, CODE OF FEDERAL REGULATIONS (CFR) PART 312)". "Form Approved: OMB No. 0910-0014 Expiration Date: September 30, 2029". "NOTE: No investigator may participate in an investigation until he/she provides the sponsor with a completed, signed Statement of Investigator, Form FDA 1572 (21 CFR 312.53(c))." |
| Footer / edition | "FORM FDA 1572 (11/26) PREVIOUS EDITION IS OBSOLETE. Page 1 of __" |
| 1 | NAME AND ADDRESS OF INVESTIGATOR: Name of Clinical Investigator; Address 1; Address 2; City; State/Province/Region; Country; ZIP or Postal Code |
| 2 | EDUCATION, TRAINING, AND EXPERIENCE THAT QUALIFY THE INVESTIGATOR … Checkbox: "Curriculum Vitae" or "Other Statement of Qualifications" |
| 3 | NAME AND ADDRESS OF ANY MEDICAL SCHOOL, HOSPITAL, OR OTHER RESEARCH FACILITY WHERE THE CLINICAL INVESTIGATION(S) WILL BE CONDUCTED (same address fields; continuation page available) |
| 4 | NAME AND ADDRESS OF ANY CLINICAL LABORATORY FACILITIES TO BE USED IN THE STUDY (continuation page) |
| 5 | NAME AND ADDRESS OF THE INSTITUTIONAL REVIEW BOARD (IRB) THAT IS RESPONSIBLE FOR REVIEW AND APPROVAL OF THE STUDY(IES) (continuation page) |
| 6 | NAMES OF SUBINVESTIGATORS (If not applicable, enter "None") (continuation page) |
| 7 | NAME AND CODE NUMBER, IF ANY, OF THE PROTOCOL(S) IN THE IND FOR THE STUDY(IES) TO BE CONDUCTED BY THE INVESTIGATOR |
| 8 | PROVIDE THE FOLLOWING CLINICAL PROTOCOL INFORMATION (select one): Phase 1 general outline, or Phase 2/3 outline |
| 9 | COMMITMENTS: 9 printed "I agree …" statements, including "I have read and understand the information in the investigator's brochure" and the 21 CFR 312.62 and 312.68 record commitments |
| 10 / 11 | "10. DATE (mm/dd/yyyy)" and "11. SIGNATURE OF INVESTIGATOR". Warning: "A willfully false statement is a criminal offense. U.S.C. Title 18, Sec. 1001." |

**Rules from the FAQ (S3).**
- **Name.** Section #1 should contain the "full legal name". Degrees may follow it (Q19).
- **New form.** A new 1572 is needed only "when an investigator is participating in a new protocol that has been added to the IND and when a new investigator is added to the study". Other changes ("IRB address change, the addition of new subinvestigators, the addition of a clinical research lab") are documented and sent to the sponsor; "a new 1572 need not be completed" (Q7).
- **OMB expiry.** There is no need to re-sign when the OMB expiration date passes (Q16).
- **Signing.** Signed "either by hand or using an acceptable electronic method" (Q18). Two-page printouts should be stapled (Q17).
- **Coordinators.** A research coordinator "should usually be listed in Section #6" (Q33). A pharmacist is generally not listed (Q33).
- **Sub-I qualifications.** A qualifications statement for sub-Is is "No[t]" required (Q34).
- **Financial disclosure.** People listed in Section #6 must give financial disclosure to the sponsor (Q35).
- **Labs.** Only the primary lab needs listing if it can trace samples to its contract labs (Q29).

**Draft revision.** A May 2021 draft Rev. 1 addresses 1572 signature waivers (S5, search only). The FDA landing page still shows the 2010 final (S4).

**Synthetic.**
- One signed 1572 per PI. It carries the same protocol number as the protocol title page.
- Item 4 holds the local lab and/or the central lab.
- Item 6 lists sub-Is and the CRC.
- Sign date falls before the activation date.

### 3.2 Financial disclosure (S6, S7, S8, S19, S22)

**Forms 3454 and 3455 are applicant forms, not site forms.**
- Both are headed "TO BE COMPLETED BY APPLICANT" (S6, S7).
- 3454 header: "CERTIFICATION: FINANCIAL INTERESTS AND ARRANGEMENTS OF CLINICAL INVESTIGATORS". Edition "FORM FDA 3454 (2/26)". OMB 0910-0396, expiration July 31, 2028. Three checkbox options: (1) sponsor certifies no arrangements; (2) applicant certifies, based on sponsor or investigator information; (3) due diligence, information not obtainable. Signature block: NAME, TITLE, FIRM/ORGANIZATION, SIGNATURE, DATE (mm/dd/yyyy) (S7).
- 3455 header: "DISCLOSURE: FINANCIAL INTERESTS AND ARRANGEMENTS OF CLINICAL INVESTIGATORS". Edition "FORM FDA 3455 (4/26)". Same OMB number and expiry. Four checkboxes (outcome-linked compensation; significant payments "made on or after February 2, 1999"; proprietary interest; significant equity interest). Same signature block (S6).
- FDA: "FORM FDA 3455 was designed for applicants to use to report financial information they collected from clinical investigators to FDA." Sponsors collecting from investigators should "develop forms suited to that purpose" (S8).

**What the site binder holds instead.** A sponsor-specific Financial Disclosure Form (FDF), signed by each person listed on the 1572 (TMF "Financial Disclosure Form", S27).
- NIDCR: "Signed Financial Disclosure Forms (FDFs) for PI and sub-Is on 1572" (S19).
- NCCIH: names "should match the names listed on Form 1572", protocol title and number should match, and "If any of the five financial interest questions are checked Yes, a statement … must be attached" (S22).
- Validity: no expiry. Investigators must update "if any relevant changes occur during the study and for one year following its completion" (S8, 21 CFR 54.4(b)).
- Synthetic fields: investigator name; protocol number and title; sponsor; Yes/No answers to about five questions covering self, spouse and dependent children (S8 Q D.6, S3 Q35); signature; date.

### 3.3 Investigator CV

- **FDA position.** "FDA regulations do not require a CV to be signed and dated. The investigator's dated signature on the 1572 is sufficient" (S3 Q24). CVs need not be updated during a study (S3 Q23).
- **Template convention.** "Current curriculum vitae … for all investigators (signed/dated within 2 years)". "Do not remove expired CVs" (S22, TMPL). Treat the two-year rule as `policy_configured`.
- **Synthetic fields (INF).** Name with degrees; current title and affiliation; education with years; training; licensure and board certification, often with license number and state; research experience and publications; a footer "Signature ____ Date ____" on about 60% of CVs.

### 3.4 State medical license and verification printout

- **California primary-source verification (S35).** Header "LICENSING DETAILS FOR: <number>". Name; License Type; Primary Status; Secondary Status; School Name; Graduation Year; Address of Record; Issuance Date; Expiration Date; Current Date/Time; then the public-record action fields.
- **Other states (S36, search only).** GA treats license number, status, first-issue date and expiration as primary-source data. TX shows Issuance Date, Expiration Date and Current Status (e.g. Active, Delinquent, Suspended). AK shows First Issue Date and Current Issue Date.
- **Who requires it.** NCCIH: "The investigators must be actively licensed in the state in which the study is conducted", and the license name must match the CV and 1572 (S22, TMPL). Advarra requires an active license "when appropriate" and collects the license number at submission. It states "Advarra is not responsible for monitoring the expiration date of an investigator's medical license" (S17, VEND). No federal regulation read this session requires a license document in the ISF (INF).
- **Synthetic.** Fields `license_number` (state-specific; avoid real formats), `license_type` "Physician and Surgeon", `status` "Active" or "Current", `issue_date`, `expiration_date` (renewal period differs by state; use 2 years as synthetic default, INF), and the printout timestamp `Current Date/Time`.

### 3.5 IRB approval (central IRB)

- **Regulation (S9).** 21 CFR 56.109(e): the IRB "shall notify investigators and the institution in writing of its decision". 56.109(f): continuing review "at intervals appropriate to the degree of risk, but not less than once per year". The FDA rule has no expedited-review exception.
- **Common Rule (S9).** 45 CFR 46.109(f)(1) (2018 rule): "Unless an IRB determines otherwise, continuing review of research is not required" for expedited-eligible research, limited IRB review, or data-analysis-only stages.
- **Combined studies.** For an FDA-regulated IND study, the FDA annual rule governs. Advarra applies "the FDA regulations to FDA-regulated research" (S17). An IND binder should therefore show an approval period of 1 year or less, or a continuing-review due date (INF from S9 and S17).
- **WCG packet (S16, VEND).** "Certificate of Action is the Investigator's documentation of WCG IRB approval". The consent form "has a dated approval stamp in the upper right corner of each page". A board member list "should be kept in your study files". WCG IRB number IRB00000533, IORG0000432.
- **Advarra (S17, VEND).** The IRB sets continuing-review frequency at initial approval. "If the IRB has not reviewed and approved continuation … by the expiration date, the research must stop".
- **Synthetic letter fields (INF, guided by S16, S17, S22).**
  - IRB name, address, IRB registration number.
  - Letter or certificate ID, IRB study/protocol number, sponsor protocol number, protocol title.
  - PI name, site name and address.
  - Board action (Approved / Approved with modifications / Deferred / Disapproved), meeting or approval date.
  - "Approved documents" list: protocol version and date, ICF version and date, IB edition, ads.
  - Approval expiration or next continuing-review date (≤ approval date + 365 days).
  - Signer (chair or designee).
  - Negative examples: submission acknowledgement, conditional approval.

### 3.6 Stamped ICF

- Each consent document carries "A version number and date". "An expiration date of the consent document on the actual document is preferable" (S22, TMPL). WCG stamps each page with a dated approval stamp (S16).
- **Synthetic.** A stamp block "APPROVED <IRB name> <dd-Mon-yyyy>", optionally "Expires <date>". Footer "Version 2.0, 01Oct2026, Page x of y".

### 3.7 Protocol title page and investigator signature page

- **Title page.** The NIH-FDA template header is "<Protocol Title> Version <x.x> Protocol <#> <DD Month YYYY>" (S37). Typical title-page fields (INF): sponsor protocol number, IND number, version and date, sponsor name, phase.
- **Signature page.** NCCIH files a "Signed principal investigator (PI) protocol signature page" for the original and for each amendment (S22). NIDCR lists "Protocol Signature Pages (Including Original and Amendments)" (S19). TMF artifacts: "Protocol Signature Page" and "Protocol Amendment Signature Page" (S27). Basis: E6(R3) Annex 1 §2.5.1 (S1).
- **Synthetic page.** "I have read protocol <#> version <x.x> dated <date> and agree to conduct the trial in accordance with it, ICH GCP and applicable regulations". PI printed name, signature, date, site name. The wording is my synthesis: I did not read the exact signature-page wording of a public template (INF).

### 3.8 Investigator's Brochure acknowledgement

- TMF "Acceptance of Investigator Brochure" (S27). MCW "Investigator Brochure / Acknowledgement Receipt / Redline Version" (S24).
- 1572 Item 9 also commits the investigator: "I have read and understand the information in the investigator's brochure" (S2).
- **Synthetic.** IB compound name, IB edition or version number and date, statement of receipt, PI signature and date.

### 3.9 GCP training certificate

- **NIH policy.** Applies to "NIH-funded investigators and clinical trial site staff". "GCP training should be refreshed at least every three years". Effective January 1, 2017 (S30).
- **NIDA SOP.** An existing certificate is usable if "it is within 3 years from the date of training". Accepted evidence includes certificates (NIAID or NIDA courses), ACRP or SOCRA certification, or a transcript. Training records list "trainee name(s), date of training, name/affiliation of trainer or training module, and course title" (S31).
- **CITI.** "There is no uniform standard regarding how frequently GCP training should occur … most organizations select a three-year period of retraining". "Five of CITI Program's GCP courses are mutually recognized" by TransCelerate. The recognition statement appears on the certificate or transcript (S29).
- **TransCelerate.** Minimum criteria require training "every 3 years" (S32, search only; primary page 404 at transcelerate.org).
- **NCI CTEP.** RCR requires GCP certificates for IVR, NPIVR and AP person types (S34, search only).
- **CITI report labels (S33, search only).** Name; Institution Affiliation; Curriculum Group; Course Learner Group; Stage (e.g. "Basic Course" or "Refresher"); Record ID; Completion Date; Expiration Date; Minimum Passing; Reported Score. The verification link format was not confirmed.
- **Synthetic.** Expiration = completion + 3 years when the certificate prints one. Some certificates print no expiration date, and the policy then applies.

### 3.10 Protocol-specific training log (NIDCR v5.0, S21)

- Header: Site Investigator Name, Protocol Number, Site Name.
- Columns: Printed Name | Signature | Training method (Self/Guided) | Training Topic | Date of Training.
- Footer: version, page number, "Check if final page of log".
- The trainee signs. The log is "reviewed regularly by the Principal Investigator and/or clinical monitor". Training documented by certificate need not be logged.

### 3.11 Delegation of authority log (NIDCR DoR v5.0, S20)

- Header: Site Investigator Name, Protocol Number, Site Name.
- Columns: Staff Name | Role on Study | Responsibilities (legend codes) | Staff Initials | Staff Signature | Start Date | (Start Date) PI Initials/Date | End Date | (End Date) PI Initials/Date.
- Role examples: PI, SC, RN, SI, AI, Pharm, DM.
- Responsibilities legend: Administer Consent; Screen Subjects; Obtain Medical History; Perform Physical Exam; Determine Eligibility; Assess Adverse Events; Complete Source Documents; Complete Study Forms; Provide Discharge Instructions; Follow-up Activities; Query Management; Quality Management; Maintenance of ISF; Communication with IRB; Electronic Data Entry Completion; Randomize Subjects*; Dispense Study Drug*; Drug Accountability*; Processing Lab Samples*.
- PI signature at the bottom "required at the conclusion of the study". PI initials each start date "as entries are recorded". A staff member should be "added to the protocol and approved by the IRB prior to assignment … when applicable".

### 3.12 Site signature log

- E6(R3) row 15: signatures and initials of the investigator and delegated individuals, "unless only electronic signatures are used". It "can be combined with documentation of delegation" (S1).
- MCW keeps a separate "Site Signature Log" that "only includes signatures, not roles" (S24).
- **Synthetic columns (INF).** Printed Name | Role | Signature | Initials | Date.

### 3.13 CLIA certificate

- **Exemplar (S12).** Header "CENTERS FOR MEDICARE & MEDICAID SERVICES / CLINICAL LABORATORY IMPROVEMENT AMENDMENTS" and certificate type "CERTIFICATE OF ACCREDITATION". Fields: LABORATORY NAME AND ADDRESS; CLIA ID NUMBER (e.g. `45D0660644`); EFFECTIVE DATE (08/03/2026); EXPIRATION DATE (08/02/2028); LABORATORY DIRECTOR.
- **Exemplar text (S12).** "This certificate shall be valid until the expiration date above, but is subject to revocation, suspension, limitation…". A table of "LAB CERTIFICATION (CODE)" with "EFFECTIVE DATE", e.g. "HEMATOLOGY (400)", "CHEMISTRY - ROUTINE CHEMISTRY (310)", "MICROBIOLOGY - BACTERIOLOGY (110)". The signer is a CMS division director.
- **Types (S11).** Certificate of Waiver; Certificate for Provider-Performed Microscopy Procedures (PPM); Certificate of Registration; Certificate of Compliance; Certificate of Accreditation.
- **Validity.** "All certificate types are effective for two years" (S11). "all CLIA certificates are valid for 2 years" (S10). A Certificate of Registration lasts until the initial survey (S11). The exemplar runs 2 years minus 1 day (S12).
- **Number format.** 10 characters: 2-digit state code, the letter `D`, 7 digits (S13, search only). Observed: `45D…` (Texas, S12), `52D…` (Wisconsin, S14).
- **Basis.** Labs "are generally required to have the appropriate certificate before they can begin testing" (S10). Reference intervals "as determined by the laboratory performing the tests, must be available" to the ordering person (42 CFR 493.1291(d), S9).

### 3.14 CAP accreditation certificate (S14, S15)

- **Exemplar (S14).** Lab name and city; laboratory director name with credentials; `CAP#: 1783801` (7 digits observed); `CLIA#: 52D0669558`. Text: "hereby accredited by the College of American Pathologists' Laboratory Accreditation Program. Reinspection should occur prior to November 16, 2027 to maintain accreditation." and "Accreditation does not automatically survive a change in director, ownership, or location". Signed by the Chair, Accreditation Committee and the President, CAP.
- **Extraction trap.** The certificate has no field labelled "Expiration Date". The validity end is the "Reinspection should occur prior to" date.
- **Cycle.** On-site inspection every two years, with self-inspection in between (S15, search only).

### 3.15 Laboratory normal ranges

- TMF definition: "Documentation defining the acceptable limits for a measurement assessed for the clinical trial" (S27).
- NCCIH files "Lab reference ranges if the reference range is not included on the lab form" (S22).
- **Synthetic fields (INF).** Lab name and address (matching 1572 Item 4 and CLIA); CLIA number; document effective or revision date; lab director signature and date; one row per analyte with test name, units, sex and age stratum, low and high values, and method or instrument. No intrinsic expiry: newer versions supersede older ones (INF).

### 3.16 Equipment calibration and maintenance

- **Basis.** E6(R3) row 24 covers only "equipment used for important trial activities" (S1). MCW files "Biomedical Evaluation of Sponsor Provided Equipment; Calibration Records; Temperature Log Maintenance" (S24). NIDCR lists "IP Temperature Monitoring logs" and "Temperature Excursion/IP Complaint Forms" (S19).
- **Calibration certificate (S42, search only).** Under ISO/IEC 17025 §7.8 the certificate carries the date of calibration and, separately, the date of issue. It also carries conditions, measurement uncertainty, and a conformity statement with decision rule where relevant. It should not recommend a calibration interval unless the customer asked for one.
- **Synthetic certificate (INF).** Cert no.; customer; instrument description, manufacturer, model, serial number, asset ID; calibration date; issue date; "next due" date (client-requested); as-found and as-left results; reference standards with traceability; technician and approver signatures.
- **Freezer or fridge log (S41, search only).** Freezer type and range (e.g. -80), asset ID, location, month/year, date and time, current, min and max temperature, initials, reviewer, comments.
- **Typical intervals (INF).** Centrifuge, ECG, scale and thermometer: annual or per manufacturer. Treat the interval as policy-configured.

### 3.17 IRB roster, registration and identifier formats

- **Roster (21 CFR 56.115(a)(5), S9).** Members "identified by name; earned degrees; representative capacity; indications of experience such as board certifications, licenses, etc. …; and any employment or other relationship between each member and the institution".
- **Registration (21 CFR 56.106(c), S9).** "Each IRB must renew its registration every 3 years."
- **Identifier formats.**
  - `IRB` + 8 digits (`IRB00000533`, S16).
  - `IORG` + 7 digits (`IORG0000432`, S16).
  - `FWA` + 8 digits (`FWA00002301`, S18, search only).
- **Binder placement.** NIDCR files "Federalwide Assurance (FWA) Number" and "IRB Registration" under "IRB Documentation" (S19). NCCIH adds "Updated IRB Roster" and marks IRB registration optional (S22).

### 3.18 IND number

- Integer issued by FDA. Older CDER INDs below 14,000 were renumbered "+80,000", e.g. "IND 8,999 will become IND 88,999" (S39).
- Numbers shorter than 6 digits are padded with leading zeros on FDA forms, e.g. 012345 (S40, search only).
- **Synthetic.** `IND 1NNNNN` (6 digits) on protocol title pages and sponsor letters. The 1572 itself has no IND-number field (S2).

### 3.19 Validity quick table

| Document | Intrinsic expiry? | Value | Basis |
|---|---|---|---|
| 1572 | No | New one only on new protocol or new investigator | S3 Q7 |
| Sponsor FDF | No | Update on change, and for 1 year after study | S8 |
| CV | No | 2 years only if policy says so | S3 Q23–24; S22 |
| Medical license | Yes | State renewal date printed | S35 |
| IRB approval (FDA-regulated) | Yes | ≤ 1 year | 21 CFR 56.109(f) |
| IRB registration | Yes | Renew every 3 years | 21 CFR 56.106(c) |
| GCP certificate | Policy | 3 years (NIH; most organizations) | S29, S30, S31 |
| CLIA certificate | Yes | 2 years | S10, S11 |
| CAP accreditation | Yes | "Reinspection … prior to" date, about 2 years | S14 |
| Calibration | Policy | "Next due" set by client or SOP | S42 |
| Lab normal ranges | No | Superseded by version | INF |

---

## 4. Records typically not in the site binder (do not demand them)

| Record | Where it lives | Evidence |
|---|---|---|
| Form FDA 3454 / 3455 | Sponsor marketing application. Completed "BY APPLICANT". | S6, S7, S8 |
| Form FDA 1571 | Sponsor's IND. In the site binder only for investigator-initiated INDs. | S22 ("FDA Form 1571 for investigator-initiated INDs") |
| Sample labels; Certificates of Analysis of IP | "Sponsor TMF only" | S23 |
| Master randomisation list; sample-size, statistics, data-management and monitoring plans; trial-specific system validation | Sponsor-only activities | S1 C.2.10 |
| Site selection and pre-trial monitoring reports | Sponsor TMF (Site Management Zone). Sites hold the SIV letters. | S27, S24 |
| CTA, budget, coverage analysis, insurance, indemnity | Contracts office or a restricted folder ("Financials folder access only granted to Investigator & Coordinator roles"). Asterisked in ICH, but location varies. | S24 §8, S1 C.2.12 |
| FDA IND correspondence | Sponsor. Sites file sponsor-forwarded letters. | S22 "Sponsor Correspondence", INF |
| CLIA/CAP for central labs | Central lab or sponsor. Sites may hold a link, a central-binder note, or a memo. | S24 §4.9, S22 |
| IB master copy | May be "retained outside the trial-specific repositories" | S1 C.2.12 |
| IRB roster | May be a pointer to the IRB portal | S17 ("roster is available in CIRBI") |
| CVs and licenses kept in a site-level central library | Linked rather than copied | S25, S26 |
| Post-start records (signed ICFs, enrollment logs, SAE reports, IP accountability) | Exist only after activation | S1 (not asterisked) |

---

## 5. Corrections to the research pack

| # | File / claim | Finding | Evidence |
|---|---|---|---|
| C1 | `requirements-matrix.md` LAB-001: normal ranges "Not asterisked in current table" | **Wrong.** The row is asterisked in both the 16 June 2026 consolidated text and the 6 Jan 2025 text. | S1 p.80; Jan-2025 PDF (database.ich.org …FinalGuideline_2025_0106.pdf), read this session |
| C2 | `ebinder-spec.md` `financial_disclosure` ("Form FDA 3454 / 3455 … Covered individual … signature and date") | **Wrong document for the site.** 3454 and 3455 are "TO BE COMPLETED BY APPLICANT" and are signed by the sponsor or applicant official. Sites hold sponsor-designed FDFs signed by each 1572-listed investigator. | S6, S7, S8, S19, S22 |
| C3 | `ebinder-spec.md` `cv` "signature and date"; Tier 3 "Stale cv > 24 months" | **Policy, not regulation.** FDA: CVs need not be signed, dated or updated. The 2-year rule is an NCCIH template convention. Keep it `policy_configured`. | S3 Q23–24; S22 |
| C4 | `ebinder-spec.md` Tier 1 "missing PI medical_license" as "Hard Legal / Regulatory Blocker" | **Overstated.** E6(R3) and 21 CFR 312.53 do not name a license. It is an IRB, sponsor or institutional requirement (Advarra: "when appropriate"). | S1, S9, S17, S22 |
| C5 | `ebinder-spec.md` Tier 1 "missing lab_cert"; Tier 2 sub-I missing CV/license | **Overstated.** A memo or central-binder pointer is accepted (S22, S24). Sub-I qualification statements are not required by regulation (FAQ Q34). Sub-I financial disclosure is required (Q35). | S3, S22, S24 |
| C6 | `ebinder-spec.md` `gcp_training` "typically 2–3 years" | **"2" is unsupported.** Every source found says 3 years (NIH, NIDA, CITI "most organizations", TransCelerate). | S29, S30, S31, S32 |
| C7 | `ebinder-spec.md` Form 1572 key fields (Items 1–7 only) | **Incomplete.** Add Item 8 (Phase 1 vs Phase 2/3 outline checkbox), Item 9 (commitments), Item 10 "DATE (mm/dd/yyyy)", Item 11 signature, OMB 0910-0014, expiration Sept 30, 2029. The edition "(11/26)" and 3455 "(4/26)" are **correct**. The 3454 edition is "(2/26)". | S2, S6, S7 |
| C8 | `ebinder-spec.md` §1 "21 CFR 312.53(c) requires the investigator to submit…" | **Imprecise.** The obligation falls on the sponsor: "Before permitting an investigator to begin participation … the sponsor shall obtain". The form's NOTE places it on the investigator. | S9, S2 |
| C9 | `ebinder-spec.md` `irb_approval` "expiration/continuing-review date (if applicable)" | **Sharpen.** For FDA-regulated studies, continuing review is required at least yearly (56.109(f)). The 2018 Common Rule exemption from continuing review (46.109(f)) does not remove it. Central IRBs may issue a "Certificate of Action" rather than a "letter". | S9, S16, S17 |
| C10 | `regulatory-source-review.md` R5 (1572 FAQ) | **Add.** The FAQ is the 2010 final; the cover says May 2010 and the landing page says June 2010. A 2021 draft Rev. 1 on signature waivers exists and is not shown as final. The FAQ also says OMB expiry does not trigger re-signing (Q16), a CRC "should usually be listed" (Q33), and sub-Is need no qualification statement (Q34). | S3, S4, S5 |
| C11 | `regulatory-source-review.md` R1 and README dates | **Verified.** Annex 2 Step 4 on 03 June 2026; consolidation on 16 June 2026; both ich.org and database.ich.org URLs resolve to the same PDF. Add: the R3 table has no investigator/sponsor location columns, so ISF placement is interpretation. | S1 |
| C12 | `regulatory-source-review.md` R2/R3 FDA status | **Verified.** E6(R3) Sept 2025 Final Level 1. Annex 2 Dec 2026 Final Level 1, docket FDA-2024-D-5601. | S38 |
| C13 | `ebinder-spec.md` "CAP accreditation … stricter specialty checklists … expiration date" (lab_cert fields) | **Field-label caveat.** The CAP certificate prints "Reinspection should occur prior to <date>", not an expiration date. CAP # and CLIA # both appear. | S14 |
| C14 | `open-questions.md` 2.7 and `requirements-matrix.md` LAB-003 | **Resolvable now.** CLIA certificate types, 2-year validity, and certificate fields are confirmed (§3.13). | S10, S11, S12 |
| C15 | `initial-domain-research.md` / `requirements-matrix.md` TRN-002 "no defined refresher" | **Nuance.** For NIH-funded trials, NIH policy does set "at least every three years" (S30). For industry IND studies, the interval is sponsor or TransCelerate policy. | S30, S32 |
| C16 | `ebinder-spec.md` Tier 2 "missing lab_normals for a listed lab" | **Nuance.** NCCIH needs separate ranges only "if the reference range is not included on the lab form". | S22 |
| C17 | `regulatory-source-review.md` P2 (Florence) | **Add.** Florence has no single public folder taxonomy. Institutions publish their own (MCW footprint, S24). The public "eISF Reference Model" page I fetched held no model content (S0 note). | S24 |

Unverified pack items, left as stated: Drexel ORI-613, the Veeva 2025 datasheet PDF, and the Penn template DOCX contents were not re-fetched.

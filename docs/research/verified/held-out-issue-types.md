# Sources for the dataset v3 held-out issue types

Status: research note, 2026-12-13. Each held-out check in `src/oracle/synth/truth/verify.py` (`HELD_OUT`) is listed
here with its primary source. The auditor has no check for these types; see AGENTS.md, "Two worlds".

Labels: **[F]** the primary text was fetched and read; the date and route are given. **[F, earlier]** read in the
2026-12-13 research session (`docs/research/binder-complexity-2026-12-13.md`) and not re-read here.
**UNVERIFIED** not confirmed against a primary text.

## `delegation.sponsor_matrix_task`

Non-investigator delegated a task the sponsor's task matrix limits to investigators. Tier P1.

- **NCI DCP CP-CTNet Delegation of Tasks Log (DOCX)**, https://www.prevention.cancer.gov/sites/default/files/2023-02/CP-CTNet-Delegation-Tasks-Log.docx
  **[F]** downloaded and the document XML read on 2026-12-13. Quoted from "DTL MASTER TASK CODES (RCR Registration
  Types)":
  - "Investigator (IVR) MD, DO, or international equivalent. Non-Physician Investigator (NPIVR) advanced practice
    providers (e.g., NP or PA) or graduate-level researchers (e.g., PhD). Associate Plus (AP) clinical site staff
    (e.g., RN or CRA) with data entry access."
  - "5. Eligibility Assessments (NPIVR, IVR)", "6. End Point Assessments (NPIVR, IVR)", "8. History and Physical (H&P)
    Assessments (NPIVR, IVR)", "19. Toxicity Assessment (NPIVR, IVR)", "1. Agent/Intervention Prescribing (NPIVR,
    IVR*)", "3. Consenting Person (AP, NPIVR, IVR)".
  - "*Please note: An NPIVR can prescribe an agent/intervention if they are qualified per their institution's policy,
    local and state laws and regulations".
- **How the binder carries it.** Every v3 binder files a sponsor "Delegation of Tasks: Role Eligibility Matrix"
  adapted from this list: eligibility (B), history and physical (C), AE assessment (D), prescribing (E) and lab/ECG
  review (F, the end point and toxicity assessments) are "Investigators only"; consent (A) may go to coordinators
  (Associate Plus). The violation is on the delegation log: a coordinator holds B, a nurse holds C. The auditor's
  shared check `delegation.task_outside_role` covers only D and E, so B, C and F are held out.
- **Not claimed.** The matrix is a sponsor/network rule, not an FDA regulation. Outside an NCI-style matrix a site
  may let a nurse take a history; the binder's matrix is what makes it a violation.

## `ip.accountability_discrepancy`

Investigational product accountability record does not reconcile. Tier P2.

- **21 CFR 312.62(a)** **[F]** eCFR versioner API, 2026-12-01 edition, read 2026-12-13
  (`https://www.ecfr.gov/api/versioner/v1/full/2026-12-01/title-21.xml?part=312&section=312.62`, needs
  `Accept-Encoding` compression): "(a) Disposition of drug. An investigator is required to maintain adequate records
  of the disposition of the drug, including dates, quantity, and use by subjects."
- **CTMB auditing guidelines, summary of changes (25 Aug 2025)**,
  https://dctd.cancer.gov/research/ctep-trials/for-sites/quality-assurance/nctn-auditing-guidelines-changes.pdf
  **[F, earlier]**: DARFs must be completely and correctly filled out, protocol- and study-agent-specific, and kept as
  the primary transaction record; a DARF is an inventory log.
- **FDA FY2024 CI Form 483 themes** list IP accountability (312.62(a)) **[F, earlier]** (`failure-modes.md` [R1]).
- **How the binder carries it.** A DARF in the pharmacy tab: the receipt from the IP shipment record, a damaged kit
  returned to the depot, and sometimes a second return after handling damage. Violations: the balance column is not reduced
  after a removal (`darf_balance_error`), or the receipt quantity disagrees with the shipment receipt record
  (`darf_receipt_mismatch`). Both are arithmetic over pages in the binder.

## `shipping.hazmat_training_lapsed`

Specimen shipper's hazardous materials training is more than three years old. Tier P2. Holdout only.

- **49 CFR 172.704(c)(2) and (d)** **[F]** eCFR versioner API, 2026-12-01 edition, read 2026-12-13:
  "(2) Recurrent training. A hazmat employee must receive the training required by this subpart at least once every
  three years." and (d) the record must include "(5) Certification that the hazmat employee has been trained and
  tested, as required by this subpart."
- **How the binder carries it.** The sponsor task matrix limits specimen shipping (O) to "laboratory technicians
  with current DOT hazardous materials training (49 CFR 172.704)". Each shipper's folder holds a certificate for a
  DOT Subpart H course covering Division 6.2 infectious substances and dry ice by ground. The violation is a
  shipper whose last training is more than three years before activation.
- **Traps.** `hazmat_near_limit`: 2.9 years old, still within the DOT interval (the IATA 24-month interval for air
  is UNVERIFIED and does not apply to a ground course). `hazmat_not_shipper`: a four-year-old certificate for someone
  with no shipping task.
- **Not claimed.** Whether Subpart H training binds a shipper of only Category B or exempt specimens by ground
  (49 CFR 173.199) is UNVERIFIED; the binder grounds the requirement in the sponsor matrix, and the course covers
  Category A and dry ice.

## Considered and not used in v3

- **Device study (IDE significant risk): investigator agreement instead of Form 1572.** 21 CFR 812.43(c) **[F,
  earlier]**. Not built: the protocol, consent, IB and label corpus is written for a drug, so a device binder would
  contradict itself across dozens of pages. Needs a device corpus first.
- **Delegation gap graded by duration** (CTMB: major over 30 days, lesser 30 or fewer) **[F, earlier]**. Not built:
  the same delegation row already fires the shared `delegation.authorized_after_start`, so a second severity for one
  fact would collide with the shared key.

# Dataset v4 held-out issue types

Status: research note, 2026-12-13. Four more types, declared and verified only by the generator
(`src/oracle/synth/truth/verify.py`, `HELD_OUT`); the auditor has no check for them. Labels as above. Each is
resolvable from the binder pages alone: the sponsor's **Site Management Plan** (a filed, multi-section sponsor document,
rule text buried in sections 5-7) states the rule, and the violation is a join across two or three other records.

Sources read for v4 (2026-12-13):

- **21 CFR 312.61 and 312.66** **[F]** eCFR versioner API, 2026-12-01 edition. 312.61: "The investigator shall not
  supply the investigational drug to any person not authorized under this part to receive it." 312.66: the
  investigator "will promptly report to the IRB all changes in the research activity and all unanticipated problems
  involving risk to human subjects or others".
- **ICH E6(R2) (integrated addendum, Nov 2016)** **[F]** https://database.ich.org/sites/default/files/E6_R2_Addendum.pdf
  downloaded and text extracted 2026-12-13. 4.1.5 "maintain a list of appropriately qualified persons to whom the
  investigator has delegated significant trial-related duties"; 4.2.4 "ensure that all persons assisting with the
  trial are adequately informed about the protocol, the investigational product(s), and their trial-related duties and
  functions"; 4.5.2 no deviation without sponsor agreement and prior IRB approval except to eliminate an immediate
  hazard; 4.5.3 "document and explain any deviation"; 4.5.4 a deviation implemented for an immediate hazard is
  submitted to the IRB/IEC "as soon as possible"; 4.6.2 accountability duties may go to "an appropriate pharmacist or
  another appropriate individual who is under the supervision of the investigator"; 4.6.4 "stored as specified by the
  sponsor".
- **Not claimed.** The reporting window (5, 7 or 10 calendar days), the 2-8 °C range and the certification validity (12
  or 18 months) are the sponsor's parameters printed in the binder's plan, not regulatory figures. Neither regulation
  fixes a number of days for reporting a deviation to the IRB; the binder's plan does. Whether every IRB wants minor
  deviations reported is site-specific; the plan says they go in the continuing review summary.

## `ip.handling_undelegated`

Investigational product handled by staff not delegated the IP task. Tier P1. 21 CFR 312.61; ICH E6(R2) 4.1.5, 4.6.2.
Binder: the IP Handling Log (pharmacy tab) lists each entry's performer and verifier by initials; the plan (section 5)
says the IP task (M) performs and others may only verify; the delegation log gives M to the pharmacists. Violation: a
nurse or coordinator is the performer on several entries. Look-alike (every binder): nurses and coordinators in the
verified-by column.

## `ip.shipment_excursion_unresolved`

IP shipment temperature excursion with no sponsor disposition. Tier P1. ICH E6(R2) 4.6.4; 21 CFR 312.62(a). Binder: a
Shipment Temperature Monitor Report per IP shipment; the shipment receipt record ticks "within range"; the plan (section
5) says a reading outside 2-8 °C means quarantine and written sponsor disposition before use. Violation: the monitor
shows a high above 8 °C and no disposition is filed. Look-alikes: a high of exactly 8.0 °C; an excursion with a filed
sponsor disposition.

## `deviation.irb_report_late`

Major deviation not reported to the IRB within the sponsor's window. Tier P1. 21 CFR 312.66; ICH E6(R2) 4.5.2-4.5.4.
Binder: the Protocol Deviation Log (major or minor, IRB submission reference), the IRB Correspondence Log (submission
dates) and the plan (section 6, window in calendar days). Violation: the submission is later than the window, or a
major deviation has no submission. Look-alikes: a report on the last allowed day; minor deviations with no submission
(the plan says they go in the continuing review summary).

## `training.sponsor_certification_lapsed`

Staff delegated specimen processing lack a current sponsor central-lab certification. Tier P2. ICH E6(R2) 4.1.5, 4.2.4.
Binder: plan section 7 requires the central laboratory processing certification (valid 12 or 18 months from issue) for
every person delegated task K; each K-delegated person has a certificate page; delegation log and activation date decide
the status. Violation: the certificate is older than its validity at activation, or none is filed. Look-alikes: a
certificate 21 days short of expiring; an old certificate for someone with no K task.

# Dataset v4 rebuild: configuration-conditioned held-out types

Read 2026-12-13 on Cornell LII (law.cornell.edu, text of the CFR as current on that date) and cross-checked against
`2026-site-binder-requirements.md` (eCFR snapshot 2026-12-01), sections B2, B5 and B7. Each requirement applies only
when the trial's configuration triggers it; the configuration is shown by the binder's Protocol Synopsis (product,
ages, languages), never by a rule statement. Look-alike binders carry a configuration that does not trigger it.

## `dea.registration_inadequate`

Controlled-substance investigational product not covered by the investigator's DEA registration. Tier P1.

- 21 CFR 1301.11(a): registration is required of "every person who manufactures, distributes, dispenses, imports, or
  exports any controlled substance".
- 21 CFR 1301.13(a): "No person required to be registered shall engage in any activity for which registration is
  required until the application for registration is granted". 1301.13(e)(1)(iv), practitioner (Schedules II-V):
  "May conduct research and instructional activities with those controlled substances for which registration was
  granted".
- 21 CFR 1301.12 (opened by the research note, B2): a separate registration for each principal place of business or
  professional practice where controlled substances are dispensed.
- 21 CFR 1301.52(b): "No registration or any authority conferred thereby shall be assigned or otherwise transferred
  except upon such conditions ... and then only pursuant to written consent".
- 21 CFR 312.69: an investigational drug subject to the Controlled Substances Act is kept in "a securely locked,
  substantially constructed cabinet".
- Schedules: 21 CFR 1308.12(b)(1)(xiv) lists oxycodone (9143) in Schedule II (an opiate, so narcotic: certificate code
  2, not 2N); 1308.14(c) lists alprazolam (2882) in Schedule IV.

Binder: the synopsis names oxycodone ER or an alprazolam combination; the DEA certificate (pharmacy tab) gives
registrant, address, schedules and expiry. Violations: schedules "2N 3 3N 4 5" for oxycodone; expiry between the
audit date and activation; registration at the PI's private practice instead of the site; certificate in the name of a
PI who has left (chain from the change of PI). Look-alikes: an alprazolam study with schedules "3 3N 4 5" (enough for
Schedule IV); non-controlled products with no certificate.

## `consent.assent_missing`

Study enrolling children has no IRB-approved assent form. Tier P1. 21 CFR 50.55(a): "the IRB must determine that
adequate provisions are made for soliciting the assent of the children"; 50.55(g): "When the IRB determines that
assent is required, it must also determine whether and how assent must be documented." Binder: the synopsis enrolls
ages 8 to 17 "with the written permission of a parent or guardian"; the consent form is the parental permission.
Violation: no assent form is filed. Look-alikes: pediatric binders with the assent form; adult binders. A waiver under
50.55(d) would be an IRB finding on file; none of the binders has one.

## `consent.parental_permission_incomplete`

Parental permission does not provide for both parents where the IRB's risk category requires it. Tier P1. 21 CFR
50.55(e) (research note B5, opened on eCFR): permission of one parent may suffice for research under 50.51 or 50.52;
both parents must give permission for research under 50.53 or 50.54 unless one is deceased, unknown, incompetent or
not reasonably available, or only one has legal responsibility for the child's care and custody. 50.55(f): permission
is documented under 50.27. Binder: the IRB's Subpart D determination letter names the category (50.52 or 50.53); the
parental permission signature page has one or two parent lines. Violation: category 50.53 with one parent line.
Look-alikes: category 50.52 with one parent line; category 50.53 with two lines.

## `consent.translation_missing`

Non-English speakers are eligible but no current IRB-approved translated consent is on file. Tier P2. 21 CFR 50.20:
"The information that is given to the subject or the representative shall be in language understandable to the
subject"; 50.27(a): the consent form is approved by the IRB. 50.27(b)(2) allows a short form with an IRB-approved
written summary instead (research note B7); no binder files a short form. Binder: the synopsis admits participants who
read "English or Spanish". Violations: no Spanish consent form; the Spanish form on file is the version the consent
amendment replaced (chain: the consent revision obliges a revised translation); a Spanish short form filed without the
IRB-approved written summary that 50.27(b)(2) requires (research note B7). Look-alikes: English-only eligibility;
Spanish eligibility with the current Spanish form; a Spanish short form with its approved summary (no full translation
needed).

## Considered and not used in the rebuild

- IBC approval for human gene transfer (NIH Guidelines III-C): the NIH Guidelines text could not be opened (osp.od.nih.gov
  refused automated fetches; the research note marks it unverified). Not planted.
- CLIA testing-personnel grandfathering after 2024-12-28 (research note A8): the final nursing pathway is unverified.
- Diversity Action Plans (draft guidance) and single IRB / Parts 50 and 56 harmonization (proposed): not in force, not
  planted as requirements.

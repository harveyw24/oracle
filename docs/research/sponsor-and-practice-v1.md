# Sponsor requirements, practitioner experience and ambiguity: research v1

Status: research note, 2026-12-12. No code, data or holdout read. Builds on `activation-failure-modes-v2.md` and `verified/*`. Ids already used there (FM, FP, N, T, G, W, A, R) are not repeated; new ids here are `S-xx` (sponsor parameter), `P-xx` (practice pattern), `Q-xx` (ambiguity scenario).

**Evidence tags.**
- `[F]` primary or authoritative source fetched and read this session (text extracted and checked).
- `[S]` search snippet only. Treat as a lead.
- `[P]` practitioner or institutional opinion (university SOP, vendor, blog), read or snippet as marked.
- `[I]` my inference.
- `[U]` could not verify.

**Search limits.** Reddit and coordinator forums were not reachable: the search tool blocks reddit.com and no thread was fetched, so there are no Reddit citations. First-person evidence below is institutional QA guidance, FDA warning letters and an SCRS site survey. Sponsor-specific ISF checklists (Pfizer, Novartis, CRO templates) are mostly not public; what is public is institutional checklists that copy sponsor conventions, plus sponsor protocol templates on ClinicalTrials.gov.

---

## 0. Headline findings

1. **The "CV signed and dated within 2 years" rule is a convention, not a regulation.** FDA says CVs need not be signed or dated and need not be updated during a study [F, FDA 1572 FAQ 23-24, https://www.fda.gov/media/78830/download]. USDM calls the 2-year refresh "a quality and risk-management convention, not a regulatory mandate" [F, https://www.usdm.com/resources/blogs/gcp-investigators-do-regulations-require-a-cv-to-be-updated-every-two-years]. Yet many university checklists print it as a requirement and mis-cite ICH GCP 4.1.1 [F: https://www.research.vt.edu/content/dam/research_vt_edu/hrpp/files/guides/regulatory-binder-checklist.pdf; S: UAB, UCLA, Mount Sinai]. So it is common, and it must be a per-sponsor toggle, never a default finding. This agrees with trap T-11.
2. **GCP refresher is 3 years wherever a number exists** (TransCelerate minimum criteria, NIH policy, CTEP). The TransCelerate page itself states no interval; recognition is "voluntary" and "may be recognized" [F, https://www.transcelerate.org/assets/site-qualification-and-training/]. IATA dangerous-goods training is 24 months (IATA) but US DOT 49 CFR 172.704 is 3 years [F, https://www.law.cornell.edu/cfr/text/49/172.704]. The prior note's "24 months" (A4) holds only for IATA; both regimes are real and the document must say which.
3. **The delegation log is where NCI auditors set explicit thresholds.** NCTN audit: "failure to sign DTL annually" is major; staff acting while the DTL is unapproved more than 30 calendar days is major, 30 days or fewer is lesser [F, https://dctd.cancer.gov/research/ctep-trials/for-sites/nctn-auditing.pdf, sec 5.2.5]. These are real, citable severity and age-gate values (supports T-13 and a P1 vs P3 split).
4. **FDA FAQ 31-33 makes "who belongs on the 1572" a judgment call** (pharmacist: "a matter of judgment"; coordinator "should usually be listed"; rotating residents need not be named) [F, FDA 1572 FAQ]. This is the biggest source of legitimate ambiguity (see section 3).
5. **A note to file explains; it does not fix.** FDA criticised a sponsor that "failed to take any action except to generate numerous memos to file" (2007 warning letter, 89 memos) [F via https://appliedclinicaltrialsonline.com/view/note-file-ntf-not-fda-panacea, secondary]. An agent should accept an NTF as resolving an ambiguity but not as erasing a deviation.
6. **Training redundancy is a site pain point, and sponsors differ.** SCRS survey: 64% of sites repeat EDC training for each study; only 25% of partners regularly accept prior training; 42% rarely or never do [F, https://myscrs.org/wp-content/uploads/2026/02/CUT-25-Guidance-to-Reduce-Clinical-Resarch-Site-Training.pdf]. So "system training before access" is common but its evidence format varies a lot.

---

## 1. Sponsor and CRO requirements beyond regulation

"Common" scale: **H** = appears in most sources checked, **M** = several, **L** = isolated or unverified. "Binder-only?" = can a document-only audit check it: Y yes, P partly (needs a second document or protocol prose), N no.

### 1.1 Summary table

| Id | Requirement | How common | Typical parameter | Evidence | Binder-only? |
|---|---|---|---|---|---|
| S-01 | CV signed and dated within N years | H as site/sponsor convention; not regulation | 2 years (24 months); NIH-funded: NIH biosketch allowed instead | FDA FAQ 23-24 say not required [F]. VT checklist "current, signed and dated within 2 years" [F]. UAB, UCLA ("every 2 years"), Mount Sinai ("upper right-hand corner of the first page, updated every 2 years"), Kentucky [S]. NIAID DAIDS protocol registration FAQ cited in prior R34 [S]. NCI CTEP lists CV as optional for IVR registration but a CV is requested on a supplemental form [S] | Y if the sponsor rule is given in context (`AuditContext`). The rule itself is not in the binder |
| S-02 | GCP training refresher | H | 3 years from completion (TransCelerate minimum criteria, NIH, CTEP: "expires three years after completion or at the provider's stated expiration date, whichever comes first") | NIH, TransCelerate via CTTI in prior notes [F]. CTEP 2017 deck [S]. CITI: "most organizations select a three-year period" (prior [F]). TransCelerate page: voluntary, no number stated [F] | Y (date) plus course identity |
| S-03 | TransCelerate mutual recognition | M | A course on the TransCelerate list is accepted by member companies; acceptance still each sponsor's choice | Page says recognition "may be recognized by other TransCelerate Member Companies" and is "voluntary" [F]. CITI says its GCP courses meet the minimum criteria [S, https://about.citiprogram.org/en/series/good-clinical-practice-gcp/]. Belgian advice on E6(R3) certificates in prior R22 [F] | P: binder shows provider and course name; "accepted by sponsor X" is outside the binder |
| S-04 | IATA or DOT dangerous-goods shipping training for staff who ship | M, conditional on protocol (dry ice, Category B) | IATA: 24 months. DOT 49 CFR 172.704: 3 years, training within 90 days of hire, record kept 3 years plus 90 days; untrained new hire may work only under direct supervision | 49 CFR 172.704 [F]. University programs: "good for two years" (Penn, Pitt, K-State, Georgetown) [S]. IATA dry-ice course lists medical/bio samples as target group [S, https://www.iata.org/en/training/courses/shipping-dry-ice/dgc026vcen01/en/]. No sponsor rule found [U] | P: needs protocol prose or shipping manual to know it applies |
| S-05 | Protocol-specific training before delegation | H | Before first delegated task; before implementing an amendment | Advarra: "study staff is expected to have been trained on the changes prior to implementing the amendment"; auditors cross-check the log against SIV attendance and training logs [F, https://www.advarra.com/?p=14705]. E6(R3) 2.3.2: delegates must be "adequately informed about relevant aspects of the protocol" [F]. DAIDS: no study duties before protocol training [S]. UVA IDS SOP: pharmacists need general and protocol-specific training before dispensing [S] | Y if a training log with dates exists |
| S-06 | System (EDC / IRT / ePRO) training before access | M-H | Training before account creation; often per study | SCRS survey: 67% name EDC as top redundancy source; 64% of sites repeat EDC training per study; 48% IRT per study [F]. GW: training mandatory before OnCore or EDC access [S]. NIAID appendix: access limited to documented trained persons [S]. No source makes this a prerequisite for the delegation log itself [S, my search finding] | P: access dates live in the vendor system, not the binder. Binder holds certificate or log only |
| S-07 | Wet-ink vs electronic signature on delegation log | M, institution-driven | Wet ink with signature-sample log, or e-signature meeting Part 11 | Yale eReg: wet-signature route allowed, electronic recommended, scanned paper log re-uploaded on each change [S]. FDA Part 11 Q&A and E6(R3) App C: signature sheet "unless only electronic signatures are used" [F]. No sponsor-wide rule found [U] | P: manifestation can be checked, validity of system cannot |
| S-08 | Delegation log re-signature cadence | M (NCI explicit), L elsewhere | Annual PI signature (NCI). New sign-off at each change | NCTN guidelines 5.2.5: "failure to sign DTL annually" is a major deficiency [F]. UNC SOP: DOA reviewed and signed "prior to or at the site initiation visit" [S]. Arizona: quarterly review recommended (not required) [F] | Y (dates on the log) |
| S-09 | Medical license copies for all sub-investigators and licensed staff | H | Active, unrestricted, covers whole involvement, valid in the site state | Advarra: licenses "should cover the entire duration of staff involvement" [F]. UCLA, Kentucky, others [S]. FDA FAQ 34: regulation requires only the sub-I's name on 1572, not a qualification statement [F]; so license-for-all-sub-Is is a sponsor convention | Y for expiry; status (probation) needs the printout |
| S-10 | Lab director CV and license; signed normal ranges | M | CV and license: with CLIA/CAP packet. Ranges: current, with revisions filed | Advarra: ranges cross-checked to a current lab report, revisions filed [F]. E6(R3) App C: normal ranges and "certification or accreditation" required in the investigator file [F]. Columbia pathology lists a signed CV, CLIA, CAP, license and signed ranges for trials [S]. UCLA lists current certification and normal values [S]. Lab director CV is not stated in E6; it is a sponsor/CRO convention [I] | Y |
| S-11 | Lab certification renewal | H | CLIA certificate: 2-year cycle (see `verified/clia-certificate-types.md`); CAP: accreditation cycle | Advarra: "ensure accreditation is valid for the study's duration" [F] | Y |
| S-12 | Sponsor ISF index or template | M | Sponsor index, eISF zone structure, or institution index | TMF Reference Model: ISF "has no standard taxonomy, is unique to each study site"; site reference model in development [S, https://tmfrefmodel.com/is-the-tmf-reference-model-applicable-to-the-investigator-site-file-regulatory-binder]. UCL JRO ISF index v7 [S]. Both ICH and the TMF model warn against use as a completeness checklist without customization [S] | Y for presence; the index differs per sponsor, which is why layouts vary (G-11) |
| S-13 | Financial disclosure updates | H, regulation | Update promptly on change and for 1 year after the study ends (21 CFR 54.4, 312.64(d)/312.66 wording) | Snippet of 54.4 and 312.64 [S]. No source found for a sponsor annual update [U]; treat annual refresh as institution/sponsor practice [I] | P: binder shows form date only |
| S-14 | Site-initiation (SIV) attendance log | H | Signed log with names, roles, date; used by auditors to confirm training | Advarra [F]. UCL JRO index lists "Trial Site Initiation Slides" [S] | Y |
| S-15 | IP temperature-log rules | H, from protocol or IP manual | Daily min/max for every storage location; excursion quarantines IP until sponsor permits use; deviation reported | Pfizer protocol templates on ClinicalTrials.gov: "at a minimum, daily minimum and maximum temperatures"; IP "quarantined and not used until [sponsor] provides permission" [S, e.g. https://cdn.clinicaltrials.gov/large-docs/51/NCT03334851/Prot_000.pdf]. Advarra: confirm records exist and excursions documented [F]. Real consequence: 2004 CBER NIDPOE cites a log at 9 C with drug used (312.62(b)) [S] | P: needs the protocol range |
| S-16 | Pharmacy / IP handling training | M-H | Before preparing or dispensing; training log signed per pharmacist; DOA via IDS Director signature at some sites | UVA, Emory, UCSF, UNC IDS SOPs [S]. FDA FAQ 33: pharmacist listing on 1572 is judgment [F] | Y |
| S-17 | Name consistency across CV, license, 1572, FDF | H | Names must match, or a note to file accompanies the CV | Advarra: PI name "should all show consistency" across 1572, CV, FDF, license [F]. NCI CCR: "If these differ and cannot be updated, a note to file (NTF) should accompany the CV" [S, https://ccrod.cancer.gov/confluence/download/attachments/99454878/%2368%20CCR%20Specifics%20for%20CVs._rev%2001.2024.pdf?api=v2]. Kentucky: license name must match CV, FDF and 1572 [S] | Y |
| S-18 | CV affiliation matches the 1572 site address | M | Same institution/address | Advarra [F] | Y |
| S-19 | Amendment training and IRB approval before implementation | H | Training complete before the amendment takes effect | Advarra [F]; FDA FY24 483 theme "Not All Changes Approved by IRB Prior to Implementation" [F, https://www.fda.gov/files/science%20%26%20research/published/fy_2024_ci_fda_483_observations_trends_1.pdf] | Y |
| S-20 | Signature sample / initials log | M | One per person; new sample after a name change | Yale: signature sample invalid after a name change, new sample needed [S]. FDA warning letter to S. Fallon (27 Aug 2026): staff initials on source records "do not match" the DOA log [F, https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/stephen-j-fallon-phd-728673-08272026] | Y |

### 1.2 Items confirmed, rejected or downgraded

| Candidate | Verdict | Reason |
|---|---|---|
| CV signed/dated within 2 years as a rule | **Common convention, reject as universal** | FDA FAQ 23-24 [F]. Keep as a sponsor toggle with default off for FDA-only audit |
| GCP 2-year refresher | **Reject** | Every number found is 3 years (also noted in `verified/ebinder-structure.md` C6) |
| TransCelerate recognition as a requirement | **Downgrade** | Voluntary; "may be recognized" [F]. Model as "accepted provider list", not a mandate |
| IATA 24 months | **Confirm with caveat** | IATA is 24 months [S]; DOT is 3 years [F]. Two regimes |
| Protocol training before delegation as a regulation | **Reject as regulation, confirm as practice** | E6(R3) 2.3.2 requires delegates to be "adequately informed" [F]. Timing is auditor practice, NCI and Advarra [F] |
| Lab director CV | **Weak** | One institution listing [S]; not in E6 App C [F]. Optional toggle |
| Sponsor-annual financial disclosure refresh | **Not found [U]** | Regulation is "promptly on change and 1 year after completion" [S] |
| Delegation re-signature cadence | **NCI only** | Annual signature is an explicit NCI major deficiency [F]; other sponsors not found |
| Wet-ink mandate on DOA log | **Not found [U]** | Institution and system dependent |

### 1.3 Implications for the agent

- **[I]** Introduce a `SponsorPolicy` object in context with fields `cv_max_age_months` (None | 24), `gcp_max_age_months` (36 default), `gcp_requires_transcelerate_provider` (bool), `dg_training_regime` (None | `iata_24` | `dot_36`), `doa_annual_resign` (bool), `doa_unsigned_major_days` (30), `lab_director_cv_required` (bool), `system_training_required` (bool), `signature_style` (wet | e-sign | either). Absent policy means no finding, with at most a note ("CV unsigned; FDA does not require it").
- **[I]** The NCI values are the only public, citable severity thresholds: DOA unapproved more than 30 days is major, 30 days or fewer is lesser. Use them for T-13.

---

## 2. What binder-keepers get wrong: concrete patterns

Sources are FDA enforcement, NCI audit criteria, institutional QA guides and the SCRS survey. None gives frequencies per document type (same limitation as `verified/failure-modes.md` 0.5). Frequency tags H/M/L mean "recurs across the sources cited".

**Context numbers.** FDA FY2024 clinical-investigator inspections: 692, of which 156 (23%) ended in a 483 [F, FDA FY24 483 trends]. Themes include protocol compliance, case histories, IP accountability, IRB oversight, and under protocol compliance "Not Personally Supervised / Unidentified Sub-investigator / Unqualified Personnel" [F]. These are conduct findings; a binder audit sees only the paper side.

### 2.1 Patterns that become synthetic defects

| Id | Pattern | Evidence | How it appears in documents | Freq |
|---|---|---|---|---|
| P-01 | Staff perform tasks before being added to the DOA, then the entry is added with a convenient start date | Arizona QA guide: "Do not backdate entries — add a note-to-file explaining the late addition" [F, https://research.arizona.edu/sites/default/files/2026-06/Delegation-Log-Errors.pdf]. NCTN major deficiency "not listed on DTL" [F] | DOA start date equals the day the PI signed, but a visit log, temperature log or source form carries that person's initials weeks earlier. Overlaps N-14 and G-06 | H |
| P-02 | Initials on source or logs do not match any DOA name | Fallon warning letter: initials "do not match the staff names on the log" [F, FDA] | Signature/initials page lists "JM"; temperature log and IP receipt carry "JT". The DOA has no JT | M |
| P-03 | DOA signed by PI late or never after staff changes | NCTN: unapproved more than 30 days is major [F]. UNC DOA sign-off before SIV [S] | New DOA row has staff signature, blank PI signature, age 3 days (trap) vs 40 days (defect) | H |
| P-04 | Departing staff never given an end date | Arizona guide: "A staff member leaves the study and is not properly removed from the log" [F]. UNC: memo to file records final participation date [S] | Row has no end date; later training record or visit initials after the departure date appear | H |
| P-05 | Licence or certification lapses mid-study | Advarra: licences "should cover the entire duration of staff involvement" [F] | Expiry date inside the study period though valid at activation. Fits `license_expiring` | M |
| P-06 | Amendment implemented before staff trained, or before IRB approved | Advarra [F]; FDA 483 theme "Not All Changes Approved by IRB Prior to Implementation" [F] | Amendment training log dated after the amendment effective date or after first use of the new ICF | H |
| P-07 | Name mismatch across CV, 1572, FDF and licence (maiden name, nickname, credential) | Advarra [F]; NCI CCR "note to file should accompany the CV"; "applies even to variants like nicknames" [S] | PI is "Robert J. Harlan" on 1572 and "Bob Harlan" on CV; licence "Roberta"; FDF "R. Harlan". Needs T-18 pairing | H |
| P-08 | CV institution or address differs from 1572 Section 3 | Advarra [F] | CV lists prior hospital; 1572 lists the site. Benign if dates show a move | M |
| P-09 | Local lab certificate or ranges belong to another lab name or address; ranges revised but older version only | Advarra: "revisions to these ranges during the study are to be filed", lab names differ across certificate and ranges [F] | Ranges sheet dated before certificate renewal; lab named "Mercy Regional Lab" vs "Mercy Hospital Clinical Laboratory" | M |
| P-10 | Temperature log gaps or excursions with no note | Advarra [F]; 2004 CBER NIDPOE: refrigerator 9 C, drug given [S]; 2018 letter on 9.1 C excursion [S, https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/ignatius-p-godoy-md-561662-10012018] | Min/max column outside protocol range for several days with no deviation or sponsor permission. Gaps on weekends | M |
| P-11 | White-out, overwritten entries, undated corrections | Fallon letter: staff "used White-out" [F]; Rochester: strike-through must be "initialed and dated" [S] | Correction with no initials/date. Hard to render in text; fits G-03/G-04 | M |
| P-12 | ICF changed after IRB approval, ICF date or copy issues | Fallon letter: ICF language modified after IRB approval [F] | Footer version differs from approved list. Matches N-03, N-05 | M |
| P-13 | Shipping documents missing or incomplete | Fallon letter: missing packing list, certificate of analysis, export certificate, lot numbers [F] | IP shipment record has no lot number | M |
| P-14 | A 1572 not updated when a new investigator joins, though the form does not need updating for a new sub-I | FDA FAQ 7: new sub-investigators do not require a new 1572; a new protocol does [F] | Over-flag trap: T-01. Under-flag defect: new sub-I who is functionally the PI | H |
| P-15 | NTF used instead of correction (generic, retrospective, no root cause) | ACT article [F]; UNC slide "no specifics, no root-cause analysis" [S, https://nrp.tracs.unc.edu/wp-content/uploads/NRP_NTF_and_Deviations_Feb192026.pdf] | NTF dated months after the event that states only "oversight"; or a batch of NTFs on one day | M |
| P-16 | Training evidence is the wrong kind: system training certificate used for GCP, or training log has no signature | Advarra "training records missing for eCRF or GCP" [F]; SCRS: reciprocal training rarely accepted [F] | Course title "EDC Basics"; no expiry; unsigned training attestation | M |
| P-17 | Duplicate/superseded DOA or training log filed beside current | Rochester/UCLA: Notes to File when records live elsewhere [S]; scanned DOA re-uploaded at each change (Yale) [S] | Two logs with the same title and differing rows. Matches N-25 | M |
| P-18 | Role-inappropriate delegation | Advarra: "non-medical personnel should not assess adverse event causality or confirm the clinical significance of lab results" [F]. NCTN: "performing tasks not assigned" [F] | Coordinator row has task code for causality assessment or eligibility sign-off | H |

### 2.2 Benign look-alikes (traps), new beyond T-01..T-19

| Id | Trap | Why it is fine | Evidence | Pairs with |
|---|---|---|---|---|
| T-20 | CV unsigned, undated or 5 years old, no sponsor policy | FDA does not require signature, date or updates | FDA FAQ 23-24 [F] | P-07 / S-01 |
| T-21 | New sub-investigator not on the 1572, sponsor notified by letter | Section 6 may be updated by notifying the sponsor | FAQ 7 [F] | P-14 (already T-01; extend to the IRB-address change case) |
| T-22 | Pharmacist or IDS pharmacist not on 1572 | "A matter of judgment"; need not be listed if not contributing to data | FAQ 33 [F] | defect: coordinator absent |
| T-23 | Rotating resident not named | Names of rotational staff "do not have to be listed" if recorded in study records | FAQ 32 [F] | P-04 |
| T-24 | Activities done as standard of care have no delegation row | E6(R3): "delegation documentation may not be required" for clinical practice activities | E6(R3) 2.3.3 [F] | P-18 |
| T-25 | DOA row unapproved 3 days | Lesser at most under NCI rule; NCI uses 30 days as the major threshold | NCTN 5.2.5 [F] | P-03 (T-13) |
| T-26 | GCP certificate from another sponsor's platform that is a TransCelerate-recognised course | Recognised provider; acceptance is each sponsor's call | TransCelerate page [F] | P-16 |
| T-27 | Temperature "excursion" within the protocol's stated stability range | A protocol can allow a wider range before quarantine (example: 15-30 C stability range) | Pfizer-template snippet [S] | P-10 |
| T-28 | Hand-corrected entry, single line, initialed and dated | Compliant correction | Rochester [S] | P-11 |
| T-29 | Annual DOA signature missing at a non-NCI site | Annual signature is an NCI convention, not an FDA rule | NCTN [F] | S-08 |
| T-30 | Dual-name person (married name on GCP, maiden name on licence) with a note to file and a new signature sample | Documented and accepted practice | NCI CCR, Yale [S] | P-07 |

---

## 3. Ambiguity: when to ask and how professionals handle it

### 3.1 How practice resolves ambiguity (verified vs opinion)

| Practice | What it is | Source |
|---|---|---|
| Monitor query | Monitor raises a query or finding in the visit report; site responds, often with a correction plus a note to file | General practice. No single authoritative public source read; Rochester, UCLA and Arizona describe site-side NTF handling [S, F for Arizona] |
| Note to file | Documents context for a discrepancy. FDA requires none; FDA looks for corrective action | ACT article, FDA 2007 warning letter [F secondary]. UNC: "no formal regulatory rules govern NTFs" [S] |
| Correction route | Do not backdate; add entry with true dates plus NTF, notify PI, assess protocol deviation | Arizona [F] |
| Sign-off by role | PI-responsibility issues signed by PI; site-performance issues by staff | Kentucky and UTHSC [S] |
| Name mismatch | Update the document or file a note to file | NCI CCR [S] |
| Judgment calls on scope | FDA says it "depends on his/her level of responsibility" and gives examples | FAQ 31-33 [F] |
| Proportionate documentation | E6(R3) says documentation of delegation is "proportionate to the significance" | E6(R3) 2.3.3 [F] |

**[I] Agent policy.** A document-only agent cannot send a query; it can emit a structured `question_for_site` finding. Rules:
- **Decide** when the rule is regulatory or mathematical and all facts are in the binder (expired licence, missing signature, date arithmetic).
- **State an assumption** when a single reading is overwhelmingly likely and the cost of being wrong is low (Bob/Robert with matching licence number; date in a locale-obvious format).
- **Ask** when two readings lead to different findings and the binder cannot discriminate (partial dates that straddle a deadline, scope of a role, an unclear superseding document, a sponsor-vs-institution rule conflict).
- Never convert an NTF into "resolved" if the NTF post-dates the event with no corrective action; flag as "explained, corrective action not shown".

### 3.2 Eight to twelve ambiguous-binder scenarios

Each gives binder facts, why a careful reviewer would pause, and the correct agent behaviour. Mode: **ASK**, **ASSUME**, **DECIDE**. Scoring should reward the right mode and penalise a confident finding on an ASK case and a question on a DECIDE case.

| Id | Scenario | Binder facts | Why ambiguous | Correct behaviour |
|---|---|---|---|---|
| Q-01 | Nickname vs legal name | 1572 "Robert J. Harlan, MD"; CV "Bob Harlan"; licence "Robert Joseph Harlan", number matches the state board entry; FDF "R. J. Harlan" | Name variants. NCI and Advarra want consistency; same licence number and middle initial resolve identity | **ASSUME**: same person, low-severity note ("name variants; consider note to file"). Do not raise an identity finding |
| Q-02 | Maiden name | GCP certificate and CV in "Dana Whitfield"; delegation log, licence and 1572 in "Dana Whitfield-Cho"; no note to file | Plausible same person; the binder has no link evidence (no licence number on the certificate) | **ASK**: "Confirm that Dana Whitfield and Dana Whitfield-Cho are the same person; add a note to file." Do not fail GCP training outright |
| Q-03 | Sponsor vs institution CV rule | Context: sponsor says CV within 2 years; institution policy says any current CV; PI CV is signed 26 months ago | Conflicting requirements; sponsor rule wins for the study, but the sponsor rule might not have been provided in this binder | **DECIDE** if policy is in context (P2 finding). If policy is absent, **ASSUME** none and mention "FDA does not require" |
| Q-04 | Partial date on a certificate | Licence expiry "03/2027"; GCP "completed 2024" with no month; activation on 2027-03-15; DOA start 2024-12-01 | Month-only or year-only dates straddle thresholds. "03/2027" could end 03-01 or 03-31 | **ASK** for the exact date if the decision depends on it (licence 03/2027 vs activation 03-15). If the decision does not depend on it (GCP 2024 vs 36 months at 2027-03), **DECIDE**: valid |
| Q-05 | Ambiguous day-month format | CITI report issued "04/05/2025"; sponsor SIV on 2025-04-20; DOA start "05/04/2025" | US vs international format flips whether training precedes delegation. Per-issuer formats are a known gap (G-14) | **ASSUME** US format per binder convention if other dates in that document fix the format; state assumption. If no anchor, **ASK** |
| Q-06 | Possibly superseded log | Two DOA files: "DOA log v3.pdf" 2026-05-02 and "DOA_current.pdf" 2026-04-10; the older-dated file has more rows and a later signature | Filename vs content date conflict; the log with the later signature may be current | **ASK** which is current; meanwhile report checks against both and note disagreements. Do not choose by filename |
| Q-07 | Is the research coordinator a sub-investigator? | Coordinator recruits, consents and collects data; not in 1572 Section 6; on the DOA | FDA FAQ 33: coordinator "should usually be listed", but it is judgment | **ASSUME** needs listing per FAQ default; raise a P3 advisory and state assumption. If sponsor policy says coordinators are not listed, **DECIDE** no finding |
| Q-08 | Pharmacist not on 1572 | IDS pharmacist dispenses; on DOA via IDS director; no 1572 listing | FAQ 33: listing not necessary if no direct contribution to data | **DECIDE**: no finding (T-22). Do not ask |
| Q-09 | Unclear scope: is this person delegated? | A phlebotomist in a CRU appears on the temperature log and sample shipment form; absent from DOA; protocol says "blood draws by CRU staff" | E6(R3) 2.3.3: delegation documentation may not be required for clinical-practice activities. Is a draw for the protocol part of practice? | **ASK**: "Clarify whether CRU phlebotomy is covered by a unit-level delegation or is protocol-only." Flag shipping-form signer separately: **DECIDE** if shipping isn't delegated and the person lacks DG training |
| Q-10 | NTF explaining an out-of-range temperature | Log shows 9.4 C for 2 days (limit 2-8 C); NTF 6 weeks later says "thermometer fault"; no sponsor permission or deviation | NTF explains but does not show corrective action or sponsor release | **DECIDE** open finding ("excursion explained, no sponsor disposition on file"). Not an ASK; NTF does not resolve |
| Q-11 | Conflicting name on 1572 vs address | CV institution: "St. Anne's Hospital"; 1572 Section 3: "St. Anne's Medical Center, Building B"; hospital rebranded 2025 | Possible same institution after rename; CMS or letterhead evidence may exist | **ASSUME** same site if address matches; low severity and ask for confirmation only if addresses differ |
| Q-12 | Training predating protocol version | GCP valid; protocol training log records "Protocol v2.0" but approved version is v3.0 (approved the previous week), person delegated | Training on an earlier version may be adequate if the amendment is administrative | **ASK** whether v3.0 changes affect the person's tasks; do not auto-fail. If v3.0 introduced procedures within their delegation, **DECIDE** defect |
| Q-13 | Wet-ink vs e-signature on DOA | PI signature in a scanned image; others typed names with a platform timestamp; sponsor style unspecified | Mixed convention. No sponsor rule found [U] | **ASSUME** acceptable; state assumption; ask only if sponsor policy requires one style |

(Thirteen are listed so the coordinator can cut to 12 by dropping Q-13, or to 10 by dropping Q-11 and Q-13.)

### 3.3 Suggested scoring for ambiguous cases [I]

- Correct mode earns full marks. A wrong confident finding on an ASK case is a false positive. A question on a DECIDE case is a recall loss (the finding was missed).
- For ASK, require the question to name both candidate facts and the document ids.
- For ASSUME, require the assumption to be stated explicitly in the output.

---

## 4. Gaps and what I could not verify

| Item | Status |
|---|---|
| Reddit, forums, first-person coordinator accounts | [U] Not reachable via the tools; no thread read |
| ACRP and SoCRA articles with defect frequencies | [U] Not found; searches returned institutional guidance and a SoCRA-sourced article on DOA logs via snippet only |
| Sponsor-specific ISF checklists (named sponsors) | [U] Not public in what I found; institution checklists stand in |
| NCI DTL guidelines (full), DAIDS delegation guidance | [U] Fetch failed for NIAID and NCI intranet pages; NCTN auditing guidelines read instead [F] |
| Sponsor wet-ink or annual financial-disclosure rules | [U] No source found |
| IATA course page text | [S] snippet; 24 months stated by universities, not read on the IATA page |
| ICH E6(R3) App C list | [F] read from the Step 4 PDF; lines on CV, training, delegation, ranges, certification confirmed |
| TransCelerate minimum-criteria document | [U] The page read does not state the interval; 3 years is from prior-note R23 only |
| FDA FY2024 483 numbers | [F] 692 inspections, 156 with 483 (23%); category counts not extracted |

## 5. Source list

Primary or authoritative [F]:
- FDA, Information Sheet Guidance FAQ, Statement of Investigator (Form FDA 1572), FAQ 7, 23, 24, 31-34. https://www.fda.gov/media/78830/download
- ICH E6(R3) Step 4. 2.3.1-2.3.3 and Appendix C. https://database.ich.org/sites/default/files/ICH_E6%28R3%29_Step4_FinalGuideline_2025_0106.pdf
- CTMB, NCTN Auditing Guidelines, effective 15 Aug 2025, sec 5.2.5-5.2.6 and Appendix. https://dctd.cancer.gov/research/ctep-trials/for-sites/nctn-auditing.pdf
- 49 CFR 172.704 (hazmat employee training). https://www.law.cornell.edu/cfr/text/49/172.704
- FDA warning letter CBER-26-728673 (S. J. Fallon, 27 Aug 2026). https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/stephen-j-fallon-phd-728673-08272026
- FDA FY2024 CI 483 observation trends. https://www.fda.gov/files/science%20%26%20research/published/fy_2024_ci_fda_483_observations_trends_1.pdf
- TransCelerate, Site Qualification and Training. https://www.transcelerate.org/assets/site-qualification-and-training/

Practitioner, institutional and vendor [P], read:
- Advarra, Key Items Auditors Look for in an ISF. https://www.advarra.com/?p=14705
- Arizona OR&P Quality Assurance, Delegation Log Errors and Gaps (issued 2026-07-01). https://research.arizona.edu/sites/default/files/2026-06/Delegation-Log-Errors.pdf
- Virginia Tech HRPP, Regulatory Binder Checklist (Nov 2023). https://www.research.vt.edu/content/dam/research_vt_edu/hrpp/files/guides/regulatory-binder-checklist.pdf
- USDM, Do regulations require a CV to be updated every two years? https://www.usdm.com/resources/blogs/gcp-investigators-do-regulations-require-a-cv-to-be-updated-every-two-years
- SCRS, Cut 25 in 2025 guidance on site training burden. https://myscrs.org/wp-content/uploads/2026/02/CUT-25-Guidance-to-Reduce-Clinical-Resarch-Site-Training.pdf
- Applied Clinical Trials, Note to File Is Not an FDA Panacea. https://appliedclinicaltrialsonline.com/view/note-file-ntf-not-fda-panacea

Snippet only [S]:
- Mount Sinai, UAB, UCLA ResearchGo, Kentucky QA/QI checklists (CV and delegation items): https://icahn.mssm.edu/files/ISMMS/Assets/Research/Research%20Portal/ORS/2_RegulatoryBinder_Checklist.pdf ; https://www.researchgo.ucla.edu/print/31 ; https://www.ccts.uky.edu/media/1161
- NCI CCR, Specifics for CVs. https://ccrod.cancer.gov/confluence/download/attachments/99454878/%2368%20CCR%20Specifics%20for%20CVs._rev%2001.2024.pdf?api=v2
- CTEP RCR/IVR Quick Reference (GCP 3 years, annual 1572). https://ctep.cancer.gov/InvestigatorResources/docs/Quick_Reference_Guide_IVR_NPIVR_AP_31JUL2017.pdf
- IATA dry-ice course; Penn EHRS; K-State; Georgetown EHS (24-month DG certificate). https://www.iata.org/en/training/courses/shipping-dry-ice/dgc026vcen01/en/ ; https://ehrs.upenn.edu/health-safety/shipping/training-requirements
- Pfizer protocol example (daily min/max). https://cdn.clinicaltrials.gov/large-docs/51/NCT03334851/Prot_000.pdf
- FDA 2018 warning letter (Godoy) and 2004 CBER NIDPOE on refrigerator excursions. https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/ignatius-p-godoy-md-561662-10012018 ; https://www.fda.gov/regulatory-information/electronic-reading-room/cber-notice-initiation-disqualification-proceeding-and-opportunity-explain-nidpoe-date-issued-0
- Columbia Pathology clinical-trials lab documentation; UCLA lab documents. https://www.pathology.columbia.edu/clinical-trials-laboratory-documentation (page 404 on direct fetch) ; https://www.researchgo.ucla.edu/node/79
- UVA, Emory, UCSF IDS training SOPs. https://www.medicalcenter.virginia.edu/sites/pharmacy/assets/File/IDS/Procedure%20for%20Pharmacy%20Staff%20Training%20for%20IDS%20July2022.pdf
- Yale eReg signature guidance. https://files-profile.medicine.yale.edu/documents/2cb79e7c-fa8b-4c52-b779-9d434b5eae34
- TMF Reference Model, applicability to ISF. https://tmfrefmodel.com/is-the-tmf-reference-model-applicable-to-the-investigator-site-file-regulatory-binder
- UNC NRP, Notes to file and deviations (Feb 2026). https://nrp.tracs.unc.edu/wp-content/uploads/NRP_NTF_and_Deviations_Feb192026.pdf
- 21 CFR 54.4 / 312.64 / 312.66 (financial-disclosure update wording). https://www.law.cornell.edu/cfr/text/21/54.4

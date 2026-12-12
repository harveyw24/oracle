---
name: binder-audit
description: Audit a US clinical-trial site regulatory binder for activation readiness. Use when asked what must be fixed before a site activates, or to review a binder of PDFs.
---

# Binder activation audit

Goal: find what blocks site activation, ranked most urgent first. Report only issues the documents support, and cite the binder files that show each one.

## Workflow

1. Call the `audit_binder` tool of the `oracle` MCP server with the audit date (`as_of`) and the planned activation date. It runs a deterministic audit on the PDFs in the working directory and returns ranked findings with evidence files and `blocks_on` dates.
2. Read the cited evidence files to confirm each finding before reporting it. Drop a finding the documents contradict. If `status` is `incomplete`, some PDFs could not be read or the study type is unclear; review those files yourself.
3. Also scan the binder for problems the tool cannot see, such as records that disagree with each other.
4. Report findings by tier, most urgent first.

## Document types

Protocol and PI signature page, Investigator's Brochure (IB), IRB approval letters, consent forms, Form FDA 1572, investigator CVs, medical licenses, financial disclosures, delegation of authority log, training records (GCP certificates, protocol training), laboratory certificates and normal ranges, equipment inventory and calibration records.

## What applies to whom

- Study type: Form FDA 1572, the IB and investigator financial disclosure apply only to studies under an IND. Check the protocol for an IND number before requiring them.
- Investigators (PI and sub-investigators): CV, medical license for the site's state, financial disclosure, listing on Form 1572 (IND studies). Investigator-only tasks, such as consent, eligibility, medical decisions and prescribing, must be delegated only to investigators.
- Delegated staff: everyone on the delegation log needs GCP training and protocol training. People not on the log need neither.
- Laboratories named in the protocol or on Form 1572: certification and normal ranges; the 1572 laboratory should match its certificate.
- Equipment the protocol requires: an inventoried asset with a calibration record that matches its identifier.
- Identity and versions: the PI, protocol version and consent version should agree across the protocol, signature page, IRB letters, 1572 and delegation log. The IRB approval must cover the current protocol and consent versions.

## Reading dates

- The audit date is today; the activation date is when the site will enroll. A record is valid through its expiration date.
- Expires before activation: the record lapses before the site opens, so it blocks activation even if it is valid today. Already expired and expires before activation are the same problem.
- Expires within about 90 days after activation: a warning only.
- Training must predate the delegated duties it supports, and the PI's authorization must predate the duties it authorizes.
- A CV is stale after about 24 months; GCP training is valid about 36 months from its date unless the certificate states an expiry.
- A later version supersedes an earlier one. Judge training and approvals against the current version.

## Ranking

Order by what blocks activation first.

1. Blocker: no IRB approval for the current protocol or consent version, an IRB approval that lapses before activation, a missing or unsigned Form 1572.
2. Critical: missing or inconsistent core records for the protocol, PI, investigators, delegation log, required training, and laboratories.
3. Important: expiring or outdated training and certifications, normal ranges, equipment calibration, IB, IRB mismatch on the 1572.
4. Warning: records that expire soon after activation, stale or unsigned CVs.

Within a tier, earlier `blocks_on` dates come first. Name the person, record or version affected in every finding, and state the next step.

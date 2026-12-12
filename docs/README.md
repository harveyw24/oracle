# Clinical Trial eBinder Research Pack

**Prepared:** 2026-12-11  
**Status:** Preliminary research and implementation starter specification; not regulatory or legal advice.

This pack captures the initial domain research for a prototype that audits a clinical-trial site's electronic Investigator Site File (eISF / eBinder) for missing, expired, expiring, incomplete, and inconsistent records, then prioritizes findings against site activation readiness.

## Contents

| File | Purpose |
|---|---|
| `research/initial-domain-research.md` | Domain primer, eBinder structure, failure taxonomy, candidate architecture and evaluation approach. |
| `research/regulatory-source-review.md` | Source register with verified propositions, scope, caveats and unresolved interpretation points. |
| `research/requirements-matrix.md` | Candidate executable requirements for the initial US IND drug study profile. |
| `research/failure-scenarios.md` | Synthetic binder scenario catalogue and defect-injection guidance. |
| `research/open-questions.md` | Decisions and research questions to resolve before hard-coding rules. |
| `research/ebinder-spec.md` | E-binder overview and draft technical specifications. |

## Recommended first-pass scope

- **Primary profile:** US, single-site, interventional investigational drug study conducted under an IND.
- **Secondary applicability tests:** non-IND drug study and IDE device study, primarily to ensure the engine does not incorrectly require FDA Form 1572 for all studies.
- **Milestone:** a configurable planned site-activation / first-study-activity date. Do not assume that “site activation,” “site initiation,” “trial start,” first participant enrolled, and first dose are identical milestones.
- **Output:** evidence-backed findings with applicability, severity, confidence, document path, page and recommended next action. The tool is decision support, not a regulatory determination or substitute for qualified review.

## How to use this pack

1. Put these files in the repository without editing the source references.
2. Ask the research subagent to verify and challenge every provisional requirement in `requirements-matrix.md`.
3. Convert confirmed requirements into versioned machine-readable rules (for example YAML), preserving the source and applicability metadata.
4. Generate synthetic binders from a ground-truth study manifest, then inject defects into the manifest before rendering documents.
5. Keep the requirements matrix and ground truth separate from the agent's prompts and predictions.

## Research conventions

Each proposed rule should be classified as one of:

- **Regulatory requirement:** directly supported by applicable statute, regulation, or adopted guidance. Guidance may express nonbinding recommendations; distinguish this from binding regulation.
- **ICH GCP essential-record expectation:** ICH E6(R3) identifies the record as essential and, where asterisked, generally expected before trial start. Applicability still depends on trial design, conduct, risk-proportionate management, and regional implementation.
- **Sponsor / CRO requirement:** requirement imposed by the protocol, sponsor, monitoring plan, or sponsor SOP.
- **Institutional / site policy:** local SOP, IRB policy, licensing rule, or institution-specific activation checklist.
- **Prototype heuristic:** a configurable detection rule used for the synthetic benchmark, not asserted as a universal requirement.

Never promote a sponsor/site convention or prototype heuristic to a universal regulatory requirement.

## Important research correction

The current ICH E6(R3) consolidated guideline linked below is the June 16, 2026 consolidated Step 4 document. Annex 2 was adopted June 3, 2026 and consolidated with Principles and Annex 1 on June 16, 2026. The Essential Records Table says records marked with an asterisk should *generally* be in place before trial start; it also says the table is not exhaustive and that the presence/nature of some records depends on trial design, conduct and risk-proportionate management. See `regulatory-source-review.md`.

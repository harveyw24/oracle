# Ontology and rule-layer design approaches for binder compliance checking

Status: research note, 2026-12-12. Not committed. "Read" means the page was fetched in this session; "search only" means only a search snippet was seen.

## 1. Engineering method for a small team

- **NeOn** (search only: https://research-archive.stem.open.ac.uk/stemra-data/uploads/sites/136/2025/03/NeOn_2008_D5.4.1.pdf) is a set of nine scenarios, not a fixed workflow: build from scratch, reuse and re-engineer, align, modularize, reuse design patterns. Take the scenarios "reuse and re-engineer" and "reuse design patterns". Skip the heavy lifecycle and scheduling machinery. No source I found addresses team size.
- **eXtreme Design** (search only: https://oro.open.ac.uk/39265) is iterative and test-driven. Each increment starts from competency questions (CQs), applies a design pattern, and ends in tests. Blomqvist-style testing checks CQs, consistency, and error detection by deliberately injecting bad facts. Our synthetic defect generator already does the injection step.
- **CQs as tests.** A CQ is a question the model must answer, such as "which delegates started a task before training on the current protocol version?". Oracle can make each CQ an executable query over the graph plus a fixture binder with an expected answer.
- **LLM-assisted practice.** OntoChat (read: https://arxiv.org/html/2408.15256v3) uses an LLM to elicit user stories, extract CQs, and test ontologies. Its study had 10 participants and a qualitative design, and it reports no evaluation of CQ extraction or testing, so treat it as a workflow pattern, not proven. Bench4KE (search only: https://arxiv.org/pdf/2505.24554) benchmarks CQ generation against 101 expert CQs and notes that existing studies are hard to compare. Practical reading: the LLM drafts CQs, requirement text and candidate rules. A human approves each against a cited source. A test suite guards the result. This matches the "LLMs read, code decides" principle.

## 2. Vocabularies to reuse or align with

| Source | What it gives | Fit |
|---|---|---|
| CDISC TMF Reference Model (read: https://www.cdisc.org/tmf) | Taxonomy of zones, sections and artifacts. Voluntary and "not off-the-shelf". It says investigator sites historically lacked a reference model and points to a provisional ISF Reference Model v1.0 mapped to TMFRM v3.3.1. It is not an exchange format. | Use as the document-type vocabulary and for artifact ids. Already partly mapped in `graph/`. |
| FHIR ResearchStudy (read: https://hl7.org/fhir/researchstudy.html) | R5, Trial Use, maturity 0. Investigators sit in `associatedParty` with `role` (primary-investigator, sub-investigator, ...) pointing to Practitioner or PractitionerRole. `site` points to Location or Organization. | Align names for Study, Site and investigator role. Do not adopt as a store. Maturity 0 means it may change. |
| FHIR PractitionerRole (read: https://hl7.org/fhir/practitionerrole.html) | `period` is when the practitioner is authorized in the role. `code` is the role. `organization` is where. | Best model for "role slot with a validity interval". Our delegation entries are PractitionerRole-like records. |
| BRIDG / ISO 14199 (search only: https://bridgmodel.nci.nih.gov/about-bridg/background) | CDISC's domain analysis model, ISO 14199 (2nd edition 2024). | Use as a naming cross-check for Study, StudySite, Investigator. UML, so no runtime use. |
| OBI (read: https://obofoundry.org/ontology/obi.html) | Investigations and assays, CC BY 4.0. The page does not mention protocols or roles. | Low fit. Skip. |
| schema.org MedicalStudy (read: https://schema.org/MedicalStudy) | `studyLocation`, `sponsor`, `status`, `healthCondition`, `studySubject`. Development version. | Too thin for audit. Skip. |
| PROV-O (read: https://www.w3.org/TR/prov-o/) | Entity, Activity, Agent, `wasDerivedFrom`, `wasGeneratedBy`, `wasAttributedTo`. | Use the shape for evidence. Fact (Entity) `wasDerivedFrom` document page, `wasGeneratedBy` extraction run with model id (Activity). |
| OWL-Time (read: https://www.w3.org/TR/owl-time/) | ProperInterval, Instant, Duration, all 13 Allen relations plus `intervalIn` and `intervalDisjoint`. | Use as the vocabulary for temporal constraints. Implement them in Python. |
| ICH E6(R3) essential records | I could not read it: the fetched PDF was binary and unparsed. Citing section numbers from it is unverified. | Pull the text with `pdftotext` and cite from `docs/research/verified/` before using it as a source. |

## 3. Constraint and rule representations

- **SHACL Core** (read: https://www.w3.org/TR/shacl/) validates a data graph against shapes with targets (`sh:targetClass`, etc.). It treats absence as false, and `sh:closed` forbids undeclared properties. That is the checking semantics Oracle wants: a missing record is a finding. A 2025 paper (search only: https://arxiv.org/pdf/2507.12286) says SHACL is closed-world for relations, and that combining it with OWL inference is hard because added inferred triples can change validation results.
- **SHACL-AF** (read: https://www.w3.org/TR/shacl-af/) adds SPARQL and triple rules and node expressions. It is a 2017 Working Group Note, a draft that may be replaced. It is not a stable base.
- **OWL** is open-world and aimed at deduction. "Nothing says there is a license" is not a violation under OWL, so it is the wrong tool for missing-document checks.
- **Datalog / Soufflé** (read: https://souffle-lang.github.io/index.html) compiles logic programs to parallel C++. Its examples are program analysis, and it is overkill at binder scale (hundreds of facts). The page does not say anything about negation. A pure-Python Match/Compare/Absent engine is already equivalent for non-recursive rules. Datalog helps only if we need recursion, such as transitive supersession chains.
- **Temporal patterns.** Model every credential, delegation and approval as an interval `[start, end]`. Express rules with Allen-style relations: "license interval contains activation date", "training ends before delegation starts", "approval overlaps protocol version effective interval". Rolling windows (24-month CV, 36-month GCP) are `Duration` offsets from the gate date. This is a small library of interval predicates.
- **Legal modeling.** LegalRuleML (search only: https://docs.oasis-open.org/legalruleml/legalruleml-core-spec/v1.0/legalruleml-core-spec-v1.0.html) is an OASIS Standard (2021). It has defeasibility and deontic operators (obligation, permission, prohibition) and is an input format for reasoners, not a checker. Our requirements are almost all obligations with exceptions. Borrow three ideas only: each rule has a source, an applicability condition and exceptions (our "exemptions"). Do not adopt the XML or a deontic reasoner.
- **Requirement metadata** already planned in `docs/project/ontology.md`: id, statement, applies_to, needs, gate, basis, exemptions, source. Keep these as typed fields on the rule, and test that every rule has a source id.

## 4. Modular and profiled design

FHIR (read: https://hl7.org/fhir/profiling.html) is the best precedent. A profile is a constraint-only derivation of a base. It can narrow cardinality, fix values, add FHIRPath invariants and slice repeating elements, but it cannot add elements. Profiles stack as implementation guides: international, national, domain, project, vendor. Knowledge must be explicit in the instance, not implicit in the profile. Implications:

- Keep one core fact model (`documents.py`). Requirement modules only constrain, never add fact types. New fields go through the core.
- Compose modules per binder: `base` + `ind | ide | none` + `controlled-substance` + `sponsor-policy(params)`. A module declares its applicability predicate over study attributes.
- Record the chosen attributes and modules in the output, as FHIR records `meta.profile`. We already log profile choice.
- Role slots are slicing: "investigator-tasks" slice over delegation entries, "nurse" slice, and so on, each with its own required credentials.
- Gate is a field on the requirement, not a separate profile.

## 5. Readability for domain experts

VOWL (search only: https://journals.sagepub.com/doi/full/10.3233/SW-150200) aims for casual users with little training, and one comparison found node-link modeling easy to learn for novices. Evidence on why such diagrams fail is thin in what I found. My reasoning, not sourced: a regulatory coordinator asks "what does this person need?" or "what blocks activation?", and node-link layouts answer neither. Prefer:

- A **role x requirement matrix** (rows: people or role slots; columns: requirements; cells: satisfied, violated, not applicable, with evidence link).
- A **checklist grouped by gate** (activation, first participant, monitor), with applicability reasons.
- A per-person timeline of intervals.
- Keep the node-link graph as a debugging view for developers.

## 6. Evaluation

- **CQ tests:** each CQ has a fixture binder and an expected answer, run in `pytest`.
- **Failure-mode coverage:** the 24-row table in `docs/project/ontology.md`, kept as a machine-checked matrix: every FM maps to a requirement and a generator defect.
- **Truth replay:** rules on truth documents reproduce declared findings (existing invariant).
- **Held-out generalization:** write new modules against dev, check them once on holdout or hard at milestones. Add binders that vary study attributes (no IND, IDE, controlled substance), because that is where module composition breaks.

## 7. Recommendation

**Adopt**
1. Keep the Python property graph and Match/Compare/Absent engine. Closed-world by construction.
2. Requirements as a profiled module catalog with typed metadata (applies_to, gate, basis, source, exemptions).
3. Interval type with Allen-style predicates, named after OWL-Time.
4. PROV-shaped evidence on every fact: source document, page, extraction run, model.
5. Vocabulary alignment (names and ids only): TMF artifacts, FHIR `PractitionerRole.period` and `associatedParty.role`.
6. CQs as executable tests; LLM drafts CQs and rules, a human approves against a cited source.

**Do not adopt**
- OWL reasoning: open-world, and wrong for missing-record checks.
- SHACL-AF or SPARQL rules: draft Note, and it would add an RDF stack with no gain at this scale. Revisit only if we need to export shapes to outside tools.
- Soufflé: no recursion needed yet.
- LegalRuleML or deontic logic: heavy for "must exist by date".
- OBI and schema.org: poor fit.
- FHIR as storage: ResearchStudy is maturity 0.

**Plan**
1. Write 30-40 CQs from the 24 failure modes and the new attributes; one test per CQ on fixtures.
2. Add the study-attribute classifier and module catalog schema (`module`, `applies_to`, `gate`, `params`); port `us-ind` and `us-non-ind` into modules without behavior change (truth replay stays at zero disagreements).
3. Introduce the interval type, move CV, GCP, license and delegation checks onto it, and add role slots.
4. Add PROV-style evidence fields and TMF/FHIR alias columns; emit the module and attribute choices in the report.
5. Build the matrix and gate-checklist views; add generator variants for IDE, no-IND and controlled substance; evaluate once on hard/holdout.

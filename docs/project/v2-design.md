# v2 design: requirements as data, failure-mode registry, generic defects

Status: proposal, 2026-12-11. Written after the user's review of v1. The prototype bakeoff in section 4 will determine the graph representation. The prototypes and the v2 generator use the rest of this document as their contract.

This design covers verification inside the binder audit workflow. See the [roadmap](plan.md) and [product decision](decisions.md#d12-oracle-is-the-chat-agent-and-binder-audit-is-its-first-workflow) for the chat layer and its workflow boundary.

## 1. Why v1 is not enough

v1 hard-codes 38 checks as Python functions. Each check re-implements entity matching, expiry logic and applicability, so a new requirement means new code that repeats the same joins. Conflicting statements across documents (two records naming different PIs) are handled by a special case. The generator's defects are named per document (`drop_irb_approval`, `drop_cv`), so coverage cannot be computed, only listed. And the labels and the checker share one implicit model of the domain, so a shared misunderstanding passes the agreement test (the v1 IRB continuing-review bug).

## 2. The core idea

Make the **requirements** an explicit, declarative spec over a typed, provenance-aware, temporal graph of the binder. One spec drives four things:

1. **The checker.** A generic engine evaluates requirement templates over the graph. Code is written per template, not per requirement.
2. **The generator.** Generic defect operators violate a requirement for a chosen subject. The expected finding is "requirement R violated for subject S".
3. **Coverage.** The scenario space is requirements × violation operators × subjects. Coverage is a computed matrix, not a hand-kept list.
4. **The report.** A finding cites the requirement, its source (regulation, guidance or sponsor policy) and the graph path that failed.

Domain correctness of the spec is checked by people: the cited research and a regulatory coordinator's review. Implementation correctness is checked by the eval.

## 3. Graph model

Use the shared taxonomy for entity types and relationships. The selected requirement profile defines the constraints to evaluate. The study graph holds binder assertions, including protocol-specific obligations. The verifier traverses that graph and returns the matched evidence or the expected relationship it could not establish. Graph representation is an implementation choice behind this workflow. [Ontology-backed audit workflow](agent-architecture.md#the-ontology-backed-audit-workflow)

**Nodes.**
- *Study entities:* Study, Site, ProtocolVersion, ConsentVersion, IB edition.
- *Parties:* Person; Organization (sponsor, IRB, laboratory).
- *Equipment.*
- *Document:* one node per file, typed. Document types map to CDISC TMF Reference Model artifacts where one exists.
- *Milestone:* audit date, planned activation, first participant.

**Assertions.** Every fact is a statement `(subject, predicate, object or value)` with:
- provenance: document, page, quote, extraction method and confidence;
- a validity interval: `valid_from`, `valid_to`.

Two documents asserting different values for the same functional predicate is a generic inconsistency. PI identity is no longer a special case.

**Typed relationships (examples).**
- `approves(IrbLetter → ProtocolVersion | ConsentVersion)` over an interval
- `signed_by(Document → Person, on date)`
- `lists_subinvestigator(Form1572 → Person)`
- `lists_laboratory(Form1572 → Lab)`
- `delegated(Person → Task, interval, authorized_by PI on date)`
- `trained_on(Person → ProtocolVersion, on date)`
- `licensed(Person → State, interval)`
- `certifies(LabCertificate → Lab, interval)`
- `calibrates(CalibrationRecord → Equipment, interval)`
- `role(Person → Study, role)`
- `requires(ProtocolVersion → Equipment kind | Lab)`

## 4. Representation bakeoff

Two prototypes implement the same five starter families (section 6) on the v1 truth documents:

- **A. Typed property graph.** Pydantic node and edge models in a NetworkX `MultiDiGraph`. Requirement templates are Python data, and a generic evaluator runs them.
- **B. RDF + SHACL.** rdflib with a small OWL vocabulary, and pySHACL shapes for the requirements. Temporal and cross-document constraints use SHACL-SPARQL.

**Acceptance for each prototype:**
- It reproduces every expected finding in the five families on all 12 dev binders, with no extra findings in those families.
- It reports lines of code: spec versus engine.
- It shows one finding's explanation as a provenance path.
- It shows the diff needed to add one new requirement.
- It handles a validity interval and a conflicting assertion generically.

**Decision rule:** pick the one whose new-requirement diff is smallest and whose explanations are clearest. Ties go to A, because it keeps one language and one type system.

**Status (2026-12-12):** the user resumed the bakeoff. The initial shared-spec experiment and its limitations are recorded in [the prototype runbook](../../prototypes/graph_bakeoff/README.md). Representation selection remains open pending independent authoring and the corrected dev dataset.

## 5. Severity and priority

Four classes, ordered. Exact placement within classes 3 and 4 matters little. Catching every class 1 and 2 item matters most.

| Class | Name | Meaning | Examples |
|---|---|---|---|
| 1 | Hard activation blocker | A regulation or the sponsor forbids activation | No IRB approval covering the current protocol or consent; no signed 1572 for an IND study |
| 2 | Critical pre-activation deficiency | Must be fixed before activation; the site can usually fix it | Delegated staff untrained on the current protocol; investigator CV, license or disclosure missing |
| 3 | Imminent risk or important inconsistency | Will become a blocker soon, or needs a decision | Credential lapsing within 90 days of activation; lab on the 1572 does not match its certificate |
| 4 | Warning | Hygiene or sponsor convention | CV older than the sponsor window |

**Priority within a class** is by **slack**: days until the item blocks, minus the estimated resolution lead time. Negative slack means the item will delay activation even if work starts today. Lead time is per failure mode, carries an owner (site, sponsor, IRB, external body) and a source, and defaults to a labelled assumption where no source exists (`docs/research/verified/resolution-lead-times.md`).

## 6. Failure-mode registry and the five starter families

Each registry entry has these fields:
- `id`, `family`, `name`, `requirement` (plain-language statement)
- `source` (citation)
- `detection`: `deterministic` (presence, signature, version, temporal, identity, role applicability) or `llm` (a semantic judgment, for example "is this letter an approval or a submission receipt")
- `severity_class`, `lead_time`, `owner`
- `operators`: the generic defects that instantiate it

The starter families cover every detection kind. Each family has variants.

| Family | Requirement | Variants (generic operator) | Detection | Class |
|---|---|---|---|---|
| F1 IRB coverage | A current IRB approval covers the protocol version and consent version the site will use, through activation | no approval (`drop`), receipt only (`replace_status`), older protocol approved (`set_version`), consent not approved (`set_version`), lapses before activation (`shift_date`) | version, temporal; LLM for approval vs receipt | 1 |
| F2 Investigator statement | For IND studies, a signed and dated 1572 names the PI, every delegated sub-investigator and every lab used | missing (`drop`), unsigned (`unsign`), PI differs (`set_entity`), sub-I omitted (`remove_item`), lab omitted (`remove_item`) | presence, signature, identity | 1 (missing, unsigned); 2 (listing gaps) |
| F3 Credential validity | Each required credential (license, lab certificate, calibration, GCP) is valid through activation | expired at audit date, lapses before activation, lapses within 90 days after (`shift_date`) | temporal | 2 (lapsed by activation); 3 (lapsing soon) |
| F4 Delegation and training | Each delegated person is authorized by the PI and trained on the current protocol before their delegated start | no training (`remove_item`), old version (`set_version`), trained after start (`shift_date`), no PI authorization (`unsign`) | role, version, temporal | 2 |
| F5 Investigator qualification | Each investigator has a CV, an in-state license and (IND) a financial disclosure | missing (`drop`), wrong state (`set_value`) | presence, role applicability | 2 |

Later families include lab normal ranges and identity, equipment identity, IB, and protocol signature.

## 7. Generic defect operators

Each operator takes a target `(document or assertion, field)` and a subject, edits the truth graph, and keeps the world coherent:

- `drop(doc)`, `unsign(doc)`
- `set_version(doc.field, version)`
- `shift_date(doc.field, relative to milestone)`
- `set_entity(doc.field, other person or org)`, `set_value(doc.field, value)`
- `remove_item(doc.list_field, item)`
- `replace_status(doc, status)`

A **world-invariant validator** rejects any generated binder with an impossible timeline:
- no completed event dated after the audit date, with future expiry and planned milestones allowed;
- no interval ending before it starts;
- no approval before the version it approves;
- no stamp without the approval it implies.

Operators that move one date must move its dependents or fail validation.

**Traps** are operators too. They make a benign edit and expect no finding: name variant, lab alias, superseded document present, departed staff, misleading filename, explanatory note-to-file.

## 8. Dataset v2

- **Dev:** many binders over the five families. Every family and variant appears. Clean binders are included.
- **Holdout:** (A) clean binders, (B) seen families in new binders, worlds and combinations, (C) one or two families never seen in dev, for example lab identity or equipment identity.
- **Realism:** see `docs/research/verified/synthetic-realism-review.md`. The binding target is section 9's calibration: an uninformed frontier model should find at most about 75% of the issues.

## 9. Calibration and grading

**Calibration.** Before tuning, run fresh directory sessions with a PDF-only binder copy, the activation-review context, the dates, and the reporting rubric. The semantic grader matches predictions to a ranked answer key and quotes the actual prediction. Code verifies quotes and computes scores. Grade unmatched predictions against the documents separately. The Opus target is around 75% issue recall or lower on a qualified cohort. See [D14](decisions.md#d14-calibrate-the-auditor-in-a-contextual-pdf-directory-and-verify-the-graders-matches).

**Grading reports a scorecard, not one number:**
- Recall by severity class. The headline is class 1 and class 2 recall: did we catch every blocker?
- A severity confusion matrix. Reporting a blocker as a warning counts as a miss for class 1.
- False positives weighted by the severity they claim (a false blocker wastes the most time), counted separately on clean binders and on traps.
- Valid but unlabelled findings, from the judge. These are reviewed by a person and either become labels or become generator bugs.
- Evidence correctness: the cited document is the right one.
- Ranking: are all class 1 items ahead of everything else?
- Per-family recall and precision, and extraction accuracy per field.

## 10. On formal verification (Lean)

Not now. Lean would prove that the checker implements the spec, but the errors we have found are in the spec and in extraction, which Lean cannot see. Three cheaper tools target real risk:
- the computed coverage matrix (section 2);
- property-based tests with Hypothesis: for random worlds and one random operator, exactly the targeted requirement fires and nothing else;
- the world-invariant validator.

Revisit an SMT check (Z3) for contradictions between requirements if the spec grows large.

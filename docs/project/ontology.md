# Requirement ontology for site activation

Status: proposal, 2026-12-12. It covers one study type: a US single-site interventional drug study under an IND. Other study types follow once this one passes the gate in section 5.

## 1. Why

The plugin arm scored below raw Haiku on hard-02. There were two causes. The tool's verifier lacked rules for 2 of the 5 planted issues, and a 9B extractor misread the rest. The graph verifier is a port of the 41 Python checks. Its record kinds are flat, its links are shared values, and rules carry no applicability, gate or source metadata beyond a check id. It knows about as much as the checks it copied. The verified research describes more than that: [24 failure modes](../research/verified/failure-modes.md), the conventions behind them, and benign variations. The ontology should hold that knowledge explicitly, so that it can be inspected, tested and reused across study types.

## 2. Layers

| Layer | Holds | Example |
|---|---|---|
| Concepts | Entity classes and typed relations | `Person —delegated{task, start, authorized_on}→ Task`, `IrbAction —approves→ ProtocolVersion` |
| Evidence | Which document asserts each fact, with its page | The license PDF asserts `Person —holds→ License{state, expires}` |
| Requirements | What must hold, for whom, by when, and why | An investigator holds a license for the site state, valid through activation (FM 13, R15, R16) |
| Profile | The study type's set of requirements and policy parameters | `us-ind`: IND documents apply, CV window 24 months, GCP window 36 months |
| Study obligations | Requirements that the current protocol creates | The protocol requires a refrigerated centrifuge, so a calibrated asset of that kind must exist |

### Concepts

The entities are Study, Site, ProtocolVersion, ConsentVersion, IbEdition, Irb, IrbAction (approval, acknowledgment, other determination), Person, Role, Task, Credential (license, GCP, CV, financial disclosure), Lab, LabCertificate, NormalRanges, Asset, Calibration and Document.

The relations are `approves`, `acknowledges`, `lists` (1572 to person, lab or IRB), `delegated`, `authorized_by`, `trained_on`, `holds`, `certifies`, `ranges_for`, `calibrates`, `requires` (protocol to lab, asset kind or procedure), `supersedes` and `asserted_by` (any fact to its document).

The Concepts layer now exists as `src/oracle/graph/concepts.py`: the schema (node classes in five groups, typed relations with attributes, temporal constraints between relation attributes, one requirement node per rule check) and an instance builder that turns a binder's documents into typed nodes and edges, marks each requirement violated or satisfied, and lists dated events. The dashboard's Ontology page shows both (`/api/ontology`, `/api/data/{split}/{binder}/concepts`, `/api/runs/{run}/models/{model}/binders/{binder}/concepts`). Rules still run on the flat records below; the concept graph is a view of the same domain and does not change findings.

The requirement catalog (`src/oracle/graph/catalog_requirements.py`) is the site-level view of the requirements: 8 role slots (PI exactly 1, sub-investigator, coordinator, nurse, pharmacist, lab technician, plus lab director and regulatory coordinator, which are schema-only and not generated) and study-level entities (IRB, protocol, consent, 1572, IB, labs, equipment). Each entry carries applies_to, condition, evidence documents, gate, a temporal window (text and data, defaults read from `AuditContext`), tier, source and status. `checked` entries map one-to-one onto profile rule checks (36 entries covering 41 checks for `us-ind`); `planned` entries (13) are known requirements the verifier does not check yet, drawn from the gaps in the table below. The Schema view renders it as a role board, a study-level board and a timeline of obligations. The Binder view fills the slots with the binder's people (`assignment` in the concepts payload) and marks each line violated, satisfied, not applicable or planned.

The projection emits flat record kinds that join on shared string values. The proposal makes entities nodes and relations typed edges carrying attributes. The graph a reviewer sees then reads as the domain: Kayla Smith is `trained_on` v1.0, while v2.0 `supersedes` v1.0.

### Requirements

Each requirement is data:

- **id** and **statement** in plain language.
- **applies_to**: a class plus conditions, such as study under IND, role is investigator, task is investigator-only, or protocol requires X.
- **needs**: the pattern that must exist (or must not), written against concepts rather than documents.
- **gate**: the date by which it must hold. The values are `activation`, `first_participant` and `monitor`. `monitor` gives a dated item during the study and is reported apart from findings, which answers the post-activation question.
- **basis**: `regulation`, `guidance` or `sponsor_convention`, with source ids from the verified research.
- **exemptions**: benign variations that do not count. Examples are a superseded version kept on file, staff who left, a name variant, and an alias of the same lab.
- **check** id and **tier**. The tier follows from the gate and the basis, and stays in `CHECKS`.

A requirement compiles to the existing pattern engine: `Match`, `Compare` and `Absent` over typed facts. The engine stays. What changes is the fact model, which moves from flat records to entities and relations, and the metadata each rule carries.

## 3. Coverage of the verified failure modes

Status: **yes** means covered by rules and by generator defects. **partial** means part of the mode is covered. **no** means not covered.

| FM | Failure mode | Status | Gap to close |
|---|---|---|---|
| 1 | IRB approval absent or not an approval | partial | Approval for another site. Conditional approval. |
| 2 | Approval does not cover the current protocol or amendment | yes | Training or implementation before approval of the amendment. |
| 3 | Consent version not approved | yes | |
| 4 | IRB approval lapsed | yes | Continuing-review due date as a `monitor` item. |
| 5 | Signed 1572 missing | yes | A 1572 for a different protocol. |
| 6 | 1572 unsigned or signed by someone else | partial | Signer differs from the Section 1 investigator. |
| 7 | PI change without a new 1572 | partial | Generalize beyond the current PI-identity check. |
| 8 | PI qualification evidence missing | yes | |
| 9 | Financial disclosure missing for a 1572-listed investigator | yes | Key it on 1572 listing, not on role. |
| 10 | Person doing investigator-level tasks not on 1572 Section 6 | partial | Any delegate with investigator tasks, not only sub-investigators. |
| 11 | Delegated task without training or licensure | partial | Licensure for licensed tasks (nursing, pharmacy). Needs a cited rule for which tasks. |
| 12 | Delegation log incomplete or not PI-approved | partial | The graph lacks `authorized_after_start`. Annual re-signature and unlisted performers are policy-conditional. |
| 13 | License expired, expiring or wrong state | yes | |
| 14 | GCP missing or lapsed (convention) | yes | |
| 15 | Lab not listed on the 1572 | partial | The graph lacks the rule for a lab named only in the protocol. |
| 16 | Lab certification missing or expired | yes | |
| 17 | Normal ranges missing, wrong lab or superseded | partial | Wrong lab. Superseded ranges. |
| 18 | Equipment calibration | yes | |
| 19 | Training on the current protocol | yes | |
| 20 | Protocol signature page | yes | |
| 21 | Identity mismatch across documents | partial | Sub-investigator and staff names across the CV, license and log. |
| 22 | CV stale or unsigned (convention) | yes | |
| 23 | Document control (missing version or date) | no | Version and date present on versioned documents. Hygiene tier. |
| 24 | Essential document missing or misfiled | partial | Misfiling is out of scope: the audit reads contents, not folders. |

The work for this study type, in priority order:

1. Port the two rules the graph lacks (`authorized_after_start`, `lab_not_listed`). Wrap every rule with requirement metadata.
2. Add `monitor` items: IRB continuing review, then license, GCP, CLIA and calibration dates during the study.
3. Close the cross-document gaps: FM 1 other site, FM 6 signer, FM 10 any delegate, FM 17 wrong lab, FM 21 staff identity.
4. Policy-conditional items behind profile parameters: FM 11 licensure by task and FM 12 annual re-signature. Each needs a cited source first.

Each new requirement needs a generator defect that violates it and a trap that looks like a violation but is not. Otherwise the benchmark cannot tell whether the requirement works.

## 4. What the evals show

The Graph view in the dashboard has three parts:

- the ontology for each profile;
- the graph the tool built in each plugin-arm session;
- that graph against the graph projected from the truth documents.

The comparison splits every miss into a missing requirement, an extraction loss, or an agent that ignored the tool.

Every arm uses the same model for judgment, including extraction inside the tool.

## 5. Gate: is the ontology approach right?

Keep the ontology approach if all of these hold for `us-ind`. Otherwise fall back to a plain fact base with Python checks.

1. **Coverage.** Every in-scope failure mode maps to at least one requirement, or has a written reason for being out of scope.
2. **Authoring cost.** At least 9 of 10 new requirements are pure data, with no change to the engine or projection.
3. **Ceiling.** On truth facts, the verifier reproduces every dev and hard label, with no unexpected findings.
4. **Tool alone.** With same-model extraction, the tool's recall is measured against that ceiling. This is free to score, because it compares checks and subjects directly.
5. **Agent.** The plugin arm matches or beats the raw arm on score and top blocker first across hard-02 and at least five dev binders, at a cost and latency we record.

Then add a second drug study type, for example an investigator-initiated IND or a non-IND study. If it needs mostly profile changes, the approach generalizes. Holdout binders give the final check.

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

The requirement catalog (defined in `src/oracle/definitions.py`, served by `src/oracle/graph/catalog_requirements.py`) is the site-level view of the requirements: 8 role slots (PI exactly 1, sub-investigator, coordinator, nurse, pharmacist, lab technician, plus lab director and regulatory coordinator, which are schema-only and not generated) and study-level entities (IRB, protocol, consent, 1572, IB, labs, equipment). Each entry carries applies_to, condition, evidence documents, gate, a temporal window (text and data, defaults defined with the requirements and used by `AuditContext`), tier, source and status. `checked` entries map one-to-one onto profile rule checks (43 entries covering 48 checks for `us-ind`, 39 for `us-non-ind`); `planned` entries (6) are known requirements the verifier does not check yet, drawn from the gaps in the table below. Each new entry carries `cites`, the verified-research source keys. The Schema view renders it as a role board, a study-level board and a timeline of obligations. The Binder view fills the slots with the binder's people (`assignment` in the concepts payload) and marks each line violated, satisfied, not applicable or planned.

The projection emits flat record kinds that join on shared string values. The proposal makes entities nodes and relations typed edges carrying attributes. The graph a reviewer sees then reads as the domain: Kayla Smith is `trained_on` v1.0, while v2.0 `supersedes` v1.0.

### Requirements

Each requirement is data:

- **id** and **statement** in plain language.
- **applies_to**: a class plus conditions, such as study under IND, role is investigator, task is investigator-only, or protocol requires X.
- **needs**: the pattern that must exist (or must not), written against concepts rather than documents.
- **gate**: the date by which it must hold. The values are `activation`, `first_participant` and `monitor`. `monitor` gives a dated item during the study and is reported apart from findings, which answers the post-activation question.
- **basis**: `regulation`, `guidance` or `sponsor_convention`, with source ids from the verified research.
- **exemptions**: benign variations that do not count. Examples are a superseded version kept on file, staff who left, a name variant, and an alias of the same lab.
- **check** id and **tier**. The tier follows from the gate and the basis, and is set on the check in `definitions.py`.

A requirement compiles to the existing pattern engine: `Match`, `Compare` and `Absent` over typed facts. The engine stays. What changes is the fact model, which moves from flat records to entities and relations, and the metadata each rule carries.

## 3. Coverage of the verified failure modes

Status: **yes** means covered by rules and by generator defects. **partial** means part of the mode is covered. **no** means not covered.

| FM | Failure mode | Status | Gap to close |
|---|---|---|---|
| 1 | IRB approval absent or not an approval | yes | `irb.site_mismatch` (P0; R20, R21, R13) when every approval letter names another site. A conditional approval is `modifications_required`, never an approval, so `approval_missing` and the version checks already hold it. Trap: a conditional letter before the final one, and an affiliate site's letter filed beside this site's. |
| 2 | Approval does not cover the current protocol or amendment | yes | `training.before_irb_approval` (P2; R1, R13, R16) for versions whose first approval is an amendment letter. `amendment_pending` did not cover it: it trains on a version that has no approval at all. Trap: training on the approval day. |
| 3 | Consent version not approved | yes | |
| 4 | IRB approval lapsed | yes | None. The letter's expiry is the continuing-review due date, so `irb.approval_expiring_soon` (P3, gate `monitor`) already is that item. |
| 5 | Signed 1572 missing | yes | `form1572.protocol_mismatch` (P0; R17, R19). Profile selection no longer counts the 1572's protocol number as a second study. |
| 6 | 1572 unsigned or signed by someone else | yes | `form1572.signer_mismatch` (P0; R17, R15). Titles, degrees and case are normalized. |
| 7 | PI change without a new 1572 | partial | Generalize beyond the current PI-identity check. |
| 8 | PI qualification evidence missing | yes | |
| 9 | Financial disclosure missing for a 1572-listed investigator | yes | Key it on 1572 listing, not on role. |
| 10 | Person doing investigator-level tasks not on 1572 Section 6 | partial | Left planned. A non-investigator with task D or E already fails `delegation.task_outside_role`, and a sub-investigator fails `subinvestigator_not_listed`, so a third check would repeat one of them and break hold-05. Widening the task set past D and E needs a source. |
| 11 | Delegated task without training or licensure | partial | Licensure for licensed tasks (nursing, pharmacy). Needs a cited rule for which tasks. |
| 12 | Delegation log incomplete or not PI-approved | partial | The graph lacks `authorized_after_start`. Annual re-signature and unlisted performers are policy-conditional. |
| 13 | License expired, expiring or wrong state | yes | |
| 14 | GCP missing or lapsed (convention) | yes | |
| 15 | Lab not listed on the 1572 | partial | The graph lacks the rule for a lab named only in the protocol. |
| 16 | Lab certification missing or expired | yes | |
| 17 | Normal ranges missing, wrong lab or superseded | partial | Wrong lab: `lab.normal_ranges_wrong_lab` (P2; R16, R21), a sheet whose lab no other record names. Superseded: left planned. FP-19 says an older sheet beside a newer one is expected (kept as a trap), and no verified source says how to tell that a newer sheet exists but is not filed. |
| 18 | Equipment calibration | yes | |
| 19 | Training on the current protocol | yes | |
| 20 | Protocol signature page | yes | |
| 21 | Identity mismatch across documents | yes | `identity.staff_name_mismatch` (P2; R15, R17) for a record whose name nearly matches a delegated person: same surname with a different given name, or same given name with a surname one or two letters off. Initials, credentials, case and order share a `person_key` and stay quiet. |
| 22 | CV stale or unsigned (convention) | yes | |
| 23 | Document control (missing version or date) | yes | `document.version_missing` (P3; R10, R12) for each protocol, consent and brochure edition without a version or a date. Obsolete versions filed beside the current one are not flagged (FP-19). |
| 24 | Essential document missing or misfiled | partial | Misfiling is out of scope: the audit reads contents, not folders. |

The work for this study type, in priority order:

1. Port the two rules the graph lacks (`authorized_after_start`, `lab_not_listed`). Wrap every rule with requirement metadata.
2. Add `monitor` items: IRB continuing review, then license, GCP, CLIA and calibration dates during the study.
3. Close the cross-document gaps (done, except FM 10 any delegate and FM 17 superseded ranges): FM 1 other site, FM 6 signer, FM 17 wrong lab, FM 21 staff identity.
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

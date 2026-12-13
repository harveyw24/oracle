# Major decisions

Each entry states the decision, the reason, and what would change it. The dated trail is in `decisions.tsv`.

## D1. One typed fact model per document type, shared by generator and extractor

`src/oracle/documents.py` defines a Pydantic model per document type (Form 1572, IRB letter, CV, and so on). The generator renders these facts into PDFs and stores them as ground truth. The extractor asks an LLM to fill the same models from PDF text.

Why: the eval can run the rules on perfect facts (the "oracle" system) and on LLM-extracted facts (the "pipeline" system). The gap between the two runs is the extraction error, and per-document comparison against truth shows exactly which field the LLM got wrong. A miss is always attributable to extraction or to reasoning.

## D2. V1 rules are Python functions over a resolved binder

`Binder` (`src/oracle/binder.py`) indexes documents by type and resolves people, labs and equipment across documents. Checks in `src/oracle/checks/` are pure functions from `(Binder, AuditContext)` to findings, grouped by domain: study, investigators, staff, labs, equipment.

Why: every check is closed-world ("this document should exist"), temporal ("expires before activation") or a cross-document join ("1572 lab matches certificate"). OWL is open-world, so it cannot conclude that a document is missing. SHACL is closed-world but pushes date comparisons into SPARQL strings. Kuzu, the embedded graph database, was archived in October 2025. At 20 to 40 documents and about 40 checks, typed Python is the simplest thing that is fully testable. See `docs/research/verified/stack-evaluation.md`.

What would change it: rules authored by non-programmers (then consider SHACL or a YAML rule DSL), or cross-study and cross-site graphs with thousands of entities (then a graph store).

## D3. The check registry is the single source of severity policy

`CHECKS` lists every check id with its tier and title. It is derived from the requirement definitions in `src/oracle/definitions.py`. Findings carry only the check id; the tier comes from the registry. The eval, the naive baseline prompt and the UI all read the same table.

## D4. LLMs at the edges, deterministic logic in the middle

Within the audit workflow, LLMs classify documents and extract fields under a JSON schema. Applicability, entity resolution, date arithmetic, version comparison, severity and ranking are deterministic. Where LLM output is messy, normalize at the boundary in code (`version_key`, `person_key`, `same_lab_name`). Do not add prompt instructions for that. See D12 for the chat layer.

## D5. PI identity by majority vote across records

The PI is the name most records agree on (1572, delegation log, protocol signature page, IRB letter). Any dissenting record produces one `pi.identity_mismatch`. A wrong name on one form therefore yields one root-cause finding, not a cascade of "missing CV for the wrong person".

## D6. Defects are declared with their expected findings, and the rules are checked against them

Each defect in `src/oracle/synth/defects.py` edits truth documents and returns the findings it must cause. The expected findings come from the defect, not from running the rules. Agreement between the two is a test, not a tautology. Traps edit documents in benign ways and must cause nothing.

## D7. Tier policy (product choice, not regulation)

P0 regulatory gate, P1 sponsor activation gate, P2 fix before first participant, P3 warning or hygiene. Two places where the research tiers differently:

- Laboratory certificate lapsed: we use P1, while the research says pre-first-patient with sponsors often gating on it.
- Credential lapsing between audit and activation: we treat this as "expired" (same tier as already expired) because it will block on activation day. The research grades it one level lower.

CV currency and signature are sponsor conventions, not FDA requirements, so they are P3 and configurable (`AuditContext.cv_max_age_months`). Licenses are sponsor and IRB requirements, not regulation, so they are P1, not P0.

## D8. Expiry semantics

A record is valid through its expiration date. It is "expired" if that date is before planned activation, and "expiring soon" if it falls within `warning_days` (default 90) after activation. A license expiring on activation day is therefore valid that day and only "expiring soon". The holdout tests this boundary.

## D9. Benchmark shape

17 binders: 12 dev (31 expected findings), 5 holdout (17), 3 folder layouts, 4 date formats, 1 non-IND study. Holdout uses new seeds and new defect combinations.

Known flaw in v1: 7 of the 38 check types appear only in holdout (`delegation.log_missing`, `irb.approval_expired`, `irb.approval_expiring_soon`, `lab.certificate_missing`, `license.missing`, `training.gcp_expiring_soon`, `training.protocol_version_outdated`), and `protocol.missing` appears nowhere. Hill climbing cannot see those failure types. Dev should cover every check in the supported scope. The primary holdout score uses seen families in new binders. The [v2 design](v2-design.md#8-dataset-v2) adds an exploratory unseen-family slice with its own score. Generation is deterministic and committed under `data/`. The synthetic label lives in PDF metadata because visible banners leaked into extracted text.

## D10. Baselines through installed CLIs

The third-party baselines run through the `claude` and `codex` CLIs with schema-constrained output. Both are wrapped as `LLM` adapters, so they also serve as pipeline extractors. Pin the model explicitly because the installed model cache and the authenticated account's accessible catalog can differ. `gpt-5.6-terra` was verified as an auditor for the directory smoke case.

## D11. Stack

Python 3.14, uv, Pydantic, PyMuPDF (text with page boundaries; AGPL, swappable for pypdf), reportlab (synthetic PDFs; Typst was the research pick, but reportlab was already working), httpx to Ollama, Typer CLI, FastAPI for the UI. No LLM framework: three small adapters cover Ollama, Claude and Codex, and Bedrock Converse will be a fourth. LiteLLM is excluded (its PyPI package was compromised twice in 2026).

## D12. Oracle is the chat agent and binder audit is its first workflow

Chat owns the selected binder, dates, tool selection, and follow-up. The shared audit code returns structured recommendations with check IDs, subjects, severity, order, and evidence. The CLI calls that same code for independent reproduction. A chat follow-up can explain a saved result or inspect its evidence. Case labels belong to developer tooling and grading.

The graph bakeoff changes how the workflow verifies facts. The chat can integrate against the existing report while that decision is open. Evaluate the audit on binder inputs and the agent on conversations that exercise workflow use and evidence.

## D13. Qualify dev data before tuning the workflow or agent

Treat world invariants, PDF and label review, case coverage, and exact truth replay as prerequisites to a calibrated dev baseline. Work on the verifier, chat shell, and tooling can begin using frozen fixtures. Measure one change at a time with a pinned dataset, binder set and scorecard, then record the result and decision. Use milestone holdout runs to test generalization. The [evaluation runbook](eval-runbook.md) documents the loop and the CLI backlog.

## D14. Calibrate the auditor in a contextual PDF directory and verify the grader's matches

Start a fresh read-only Codex session in a copied binder directory. Copy the PDFs and preserve their layout. Explain the binder's role, the coordinator's decision, the dates, and the reporting rubric. Keep the answer key with evaluation artifacts. Let the auditor browse and read records on demand. Assembled PDF text is a distinct local baseline. When Ollama reaches an output cap, retry with a larger output budget and context.

Use a capable semantic grader, with GPT-6.2 Sol as the requested default. Give it an explicit priority-ordered key with stable finding indices, failure modes, subjects, issue details, expected severity, and reference files. Require a verbatim prediction quote for each claimed match. Grade remaining predictions against the documents in a separate step. Code verifies coverage and quotes, compares severity, and aggregates recall, failure-mode coverage, evidence paths, and ranking. Save the two kinds of decisions for review.

## D15. Oracle uses a shared taxonomy and graph-backed verification

Use published definitions where they fit. Load a reviewed requirement profile for the study context and build a graph from the binder's evidence, including protocol-specific obligations. The verifier traverses the graph and returns structured findings. The agent can inspect requirements and evidence, request rechecks, and explain priorities and remediation. [Ontology-backed audit workflow](agent-architecture.md#the-ontology-backed-audit-workflow)

The audit and agent depend on shared concepts and evidence. Choose the graph implementation on its ability to express requirements, evaluate them, and explain the results.

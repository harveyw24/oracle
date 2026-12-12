# Plan and status

Last updated: 2026-12-11. Read this first when picking up the project. `decisions.md` explains why things are the way they are; `decisions.tsv` is the dated decision trail.

## Goal

An agent that takes a site eBinder folder and returns what is missing, expired or expiring, and inconsistent, ranked by what blocks site activation first. First regulatory profile: US, single-site, interventional drug study under an IND. A non-IND variant tests that the rules apply requirements conditionally.

## Definition of done for the prototype milestone

1. `oracle synth` regenerates the 17 benchmark binders (12 dev, 5 holdout) byte-identically.
2. `oracle eval --system oracle` scores precision and recall of 1.0 on all 17 binders. This proves that the rules and the declared defects agree.
3. `oracle audit <binder>` runs end to end with a local Ollama model and prints a ranked report.
4. `oracle eval` runs the pipeline and the naive single-prompt baselines (Ollama, Claude CLI, Codex CLI) on dev, and the numbers are recorded in `results.md`.
5. The web UI shows every binder, its documents, and (behind a toggle) its ground truth.

## Status

| Step | State | Where |
|---|---|---|
| Research: binder structure, failure modes, stack | Done, spot-checked | `docs/research/verified/` |
| Typed document facts shared by generator and extractor | Done | `src/oracle/documents.py` |
| Rules engine (38 checks, 4 tiers) | Done | `src/oracle/checks/`, `src/oracle/findings.py` |
| Synthetic generator and 17 binders | Done, v1 | `src/oracle/synth/`, `data/` |
| Rules agree with every declared defect | Verified (0 disagreements on 17 binders) | script in `decisions.tsv` row "oracle agreement" |
| LLM adapters (Ollama, Claude CLI, Codex CLI) | Done, smoke-tested | `src/oracle/llm.py` |
| Extraction (classify, then fill typed facts) | Done, smoke-tested on 3 docs | `src/oracle/extract.py` |
| Naive baseline prompt | Written, not yet run | `src/oracle/naive.py` |
| Scoring | Written, not yet run | `src/oracle/evaluate.py` |
| CLI and eval runner (`runs/`) | **Next** | `src/oracle/cli.py` (to write) |
| Binder viewer UI | Done, v1 (4 tests, browser-verified) | `src/oracle/web/` |
| Synthetic realism review | Done; findings drive generator v2 | `docs/research/verified/synthetic-realism-review.md` |

## Direction change (2026-12-11, after user review)

v2 replaces hand-written checks and named defects with a declarative requirements spec over a provenance-aware temporal graph, generic defect operators, a failure-mode registry with severity classes and resolution lead times, and calibration against uninformed LLMs. Read `docs/project/v2-design.md`. Running now: the uninformed calibration on v1 dev, a representation bakeoff (`prototypes/`), the viewer's organized-folder view, and lead-time research. The items below still apply, but steps 1 and 3 wait on the bakeoff result.

## Next, in order

1. **CLI and runner.** `oracle synth`, `oracle audit BINDER --activation-date`, `oracle eval --system {oracle,pipeline,naive} --model provider:model --split dev`, `oracle ui`. Each eval writes `runs/<timestamp>-<system>-<model>/` with one JSON per binder and a `summary.json`.
2. **First numbers.** Oracle run (must be 1.0), pipeline on `ollama:qwen3.5:9b`, naive on `ollama:qwen3.5:9b`, `claude:haiku`, `claude:sonnet`, `claude:opus`, `codex:gpt-5.6-terra`. Record them in `results.md`. Touch holdout only at milestones.
3. **Generator v2.** Driven by `docs/research/verified/synthetic-realism-review.md`. Do not trust holdout scores until steps a and b land.
   a. A world-invariant validator that fails generation on incoherent timelines: no record dated after the audit date, delegation end before start, an approval dated before the version it approves, an IRB stamp on a consent the IRB never approved, a former PI signing after the new PI's approval. It must fail on today's data (dev-03, dev-07, dev-10, hold-01 to hold-04).
   b. Rewrite the date-shifting defects causally (`irb_expired`, `irb_expiring`, `irb_old_protocol`, `protocol_sig_old_version`, `form1572_former_pi`, `training_after_delegation`, `departed_staff`) so they pass the validator.
   c. IRB history: amendment approvals keep the continuing-review date. Fix the generator and the checker together.
   d. Tier alignment with `failure-modes.md` once the user picks the policy (`decisions.md` D7). Add the missing "already expired at audit date" variants.
   e. Coverage: every check in dev, the uncovered failure modes (FM-12, FM-14, FM-16 and others), co-occurrence bundles, and the missing traps (FP-04, FP-05, FP-17, FP-18, central-lab memo).
   f. Messiness layer: scanned pages, multi-document PDFs, long protocols and brochures, mixed date formats within one binder, image signatures.
   g. Form fidelity: Form 1572 items 10 and 11, CLIA prefix matching the lab's state, equipment named in the schedule of assessments instead of one giveaway sentence, ISO 17025 calibration fields, serial numbers in the inventory.
   h. Scale dev to about 50 binders once a to g hold.
4. **Evidence.** Page numbers and verbatim quotes per extracted field, checked against the page text deterministically.
5. **Bedrock adapter** behind the same `LLM` interface. `strict_schema` already produces the closed, all-required schemas Bedrock needs.
6. **Hill climbing.** One hypothesis per iteration on dev, logged with before and after metrics.
7. **UI.** Run viewer (predictions against truth; `src/oracle/web/AGENTS.md` sketches the API), then the chat and audit agent tab. Small polish items: wide fact tables scroll sideways, enum values show raw, folders do not collapse.

## Open questions for the user

- Is the 1572 coordinator nuance worth modelling? FDA's FAQ says a research coordinator who makes a direct and significant contribution should usually be on Section 6. Today only delegation-log sub-investigators must be listed.
- Tier policy differs from the research in two places (see `decisions.md` D7). Confirm which policy the product should default to.

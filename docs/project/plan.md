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
| Binder viewer UI | In progress (background agent) | `src/oracle/web/` |
| Synthetic realism review | In progress (background agent) | `docs/research/verified/synthetic-realism-review.md` |

## Next, in order

1. **CLI and runner.** `oracle synth`, `oracle audit BINDER --activation-date`, `oracle eval --system {oracle,pipeline,naive} --model provider:model --split dev`, `oracle ui`. Each eval writes `runs/<timestamp>-<system>-<model>/` with one JSON per binder and a `summary.json`.
2. **First numbers.** Oracle run (must be 1.0), pipeline on `ollama:qwen3.5:9b`, naive on `ollama:qwen3.5:9b`, `claude:haiku`, `claude:sonnet`, `claude:opus`, `codex:gpt-5.6-terra`. Record them in `results.md`. Touch holdout only at milestones.
3. **Generator v2.** First rebalance coverage so every check type appears in dev (see `decisions.md` D9). Then apply the top items from the realism review. Candidates already known: realistic document length (long protocol and IB) so the naive baseline is not flattered, scanned or image-only pages, multi-document PDFs, IRB continuing-review history, notes-to-file that explain an apparent gap, and the remaining uncovered failure modes and traps from `failure-modes.md`.
4. **Evidence.** Page numbers and verbatim quotes per extracted field, checked against the page text deterministically.
5. **Bedrock adapter** behind the same `LLM` interface. `strict_schema` already produces the closed, all-required schemas Bedrock needs.
6. **Hill climbing.** One hypothesis per iteration on dev, logged with before and after metrics.
7. **UI.** Run viewer (predictions against truth), then the chat and audit agent tab.

## Open questions for the user

- Is the 1572 coordinator nuance worth modelling? FDA's FAQ says a research coordinator who makes a direct and significant contribution should usually be on Section 6. Today only delegation-log sub-investigators must be listed.
- Tier policy differs from the research in two places (see `decisions.md` D7). Confirm which policy the product should default to.

# Key files

Where each prompt, model and decision lives. Production is agent v7 with extraction variant v5.4.

## What the models are told

| File | Holds |
| --- | --- |
| `src/oracle/agents.py` | Every agent version (prompt file, tools, extraction variant, issue cap, what changed). `PRODUCTION` names v7. |
| `src/oracle/prompts/auditor-v6.1.md` | v7's system prompt. Older versions' prompts sit beside it. |
| `src/oracle/prompts/verifier-v1.md` | The verification prompt for reported issues. |
| `src/oracle/ontology/render.py` | The world model text appended to the agent's prompt, generated from `graph/concepts.py` and the requirement catalog. |
| `src/oracle/extract.py` | Extraction: `SYSTEM` and `PROMPT`, the classification rule (`CLASSIFY_RULE_V5`), per-variant type descriptions and refinements, and `VARIANTS`. |
| `src/oracle/calibrate.py` | `TASK`, the prompt the native baselines (Claude Code, Codex) get, and `run_judge`. |
| `src/oracle/calibration_grading.py` | The judge's prompts: `MATCH_SYSTEM` (match predictions to the answer key) and `EXTRA_SYSTEM` (review unmatched predictions). |
| `src/oracle/web/live_chat.py` | Chat models (`MODELS`) and the citation prompt. |

## The auditor's world model and logic

| File | Holds |
| --- | --- |
| `src/oracle/documents.py` | The document fact model (types and fields) that extraction fills. |
| `src/oracle/definitions.py` | One definition per requirement: tier, title, window, applicability, cited sources. |
| `src/oracle/graph/concepts.py` | Classes, relations, parties, duties, sponsor overrides and date rules. |
| `src/oracle/graph/requirements.py`, `graph/projection.py`, `checks/` | The rules, the records they read, and the procedural checks. |
| `src/oracle/graph/citations.py` | Regulation and guidance citations. |
| `src/oracle/binder.py` | Normalizers that clean extracted values in code. |
| `src/oracle/harness.py`, `review.py` | The agent loop, its tools and evidence lookup. |

## The generator (synthetic binders and answer keys)

| File | Holds |
| --- | --- |
| `src/oracle/synth/world.py`, `defects.py`, `build.py`, `render.py` | Worlds, planted defects, documents and PDFs. |
| `src/oracle/synth/truth/` | Verifiers for held-out issue types the auditor has no check for. |
| `src/oracle/synth/v2.py` to `v4.py` | Dataset builds; `data/v4` is the current benchmark. |

## Records

| File | Holds |
| --- | --- |
| `docs/project/plan.md` | Status and next steps. |
| `docs/project/decisions.tsv` | Every significant decision with its reason and evidence. |
| `docs/project/results.md` | Every experiment and its numbers. |
| `docs/project/learnings.md` | Gotchas. |
| `docs/project/extraction.md`, `prompting-design.md` | Extraction and prompt design notes. |
| `docs/project/eval-runbook.md` | Running evals, costs, resuming, debugging one binder. |
| `runs/` | Every recorded run: sessions, traces, grading. |

## Guardrails

| File | Holds |
| --- | --- |
| `tests/test_boundaries.py` | Auditor code never imports the generator or the grader. |
| `tests/test_definitions.py` | Rules, procedural checks and definitions agree. |
| `.claude/agents/`, `.claude/hooks/role_guard.py` | The generator and world-model subagent roles and the hook that enforces them. |

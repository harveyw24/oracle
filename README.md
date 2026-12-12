# oracle

Oracle is a conversational agent for clinical-trial site eBinders (electronic investigator site files). A coordinator selects a binder folder and receives findings about missing, expired or expiring, and inconsistent records, ranked by what will block site activation first. The binder audit is the first workflow. It runs from the CLI today, and chat integration is on the [roadmap](docs/project/plan.md).

The first regulatory profile is a US, single-site, interventional drug study under an IND. The tool is decision support for a regulatory coordinator. It is not a regulatory determination.

## Binder audit workflow

```
binder/ (PDFs)
   │  PyMuPDF: text per page
   ▼
classify ── LLM, schema-constrained ──► document type
   │
   ▼
extract ─── LLM, schema-constrained ──► typed facts per document     (documents.py)
   │
   ▼
resolve ─── deterministic ────────────► Binder: documents by type,   (binder.py)
   │                                     people, labs, equipment, PI, applicability
   ▼
check ───── deterministic ────────────► findings                      (checks/*.py)
   │                                     38 checks: presence, signatures, dates, cross-document joins
   ▼
rank ────── deterministic ────────────► tier P0–P3, then date it blocks on   (findings.py)
```

LLMs handle reading. Everything after extraction is plain Python that can be tested and re-run, so every finding traces to a check id, a subject (`person:jane-doe`, `lab:…`, `equipment:ECG-114`, `study`) and evidence file paths.

### Severity tiers

| Tier | Meaning | Examples |
|---|---|---|
| P0 | Regulatory gate: the trial cannot start | No IRB approval, approval does not cover the current protocol or consent, Form 1572 missing or unsigned |
| P1 | Sponsor activation gate | Missing investigator CV, license or financial disclosure; PI identity mismatch; delegation without PI sign-off; missing GCP or protocol training |
| P2 | Fix before first participant | Lab identity mismatch, missing normal ranges, calibration overdue, training after delegation start |
| P3 | Warning | Credentials expiring within 90 days of activation, stale CV under sponsor policy |

The full registry is `CHECKS` in `src/oracle/findings.py`, the single source of severity policy.

## Components

| Path | Responsibility |
|---|---|
| `src/oracle/documents.py` | Typed fact model per document type. Shared by the generator (truth) and the extractor (LLM output). |
| `src/oracle/binder.py` | Resolves a list of documents into a binder: entity keys for people and labs, version comparison, PI by majority vote. |
| `src/oracle/checks/` | Pure check functions by domain: `study`, `investigators`, `staff`, `labs`, `equipment`. `audit()` merges and ranks. |
| `src/oracle/context.py` | Audit date, planned activation date, warning window, sponsor policies; expiry classification. |
| `src/oracle/findings.py` | Check registry, tiers, `Finding`, ranking. |
| `src/oracle/llm.py` | `LLM` interface with Ollama, Claude CLI and Codex CLI adapters; strict JSON schemas. |
| `src/oracle/extract.py` | PDF text, document classification, typed extraction, on-disk cache of LLM calls. |
| `src/oracle/naive.py` | Baseline: one prompt with the whole binder and the same check catalog. |
| `src/oracle/evaluate.py` | Replays the checker against declared defects and scores predictions for precision, recall, ranking, false positives, and document extraction accuracy. |
| `src/oracle/agent.py` | Reusable binder audit entry point with a structured report and recommended actions. |
| `src/oracle/synth/` | Synthetic benchmark: seeded world, truth documents, defects and traps, folder layouts, PDF renderer, binder specs. |
| `src/oracle/web/` | Local web UI: every binder, its folder tree, inline PDFs, and ground truth behind a toggle. See its `AGENTS.md`. |
| `data/` | The benchmark: `data/{dev,holdout}/<id>/binder/` (what the auditor sees) and `truth.json` (defects, expected findings, true facts). |
| `docs/research/` | Domain research. `verified/` holds cited, checked notes; the top level is the original unverified pack. |
| `docs/project/` | Roadmap, evaluation runbook, results, decisions, and learnings. |

## Synthetic benchmark

Each binder starts as a coherent world: study, protocol versions, site, IRB, investigators and staff, labs, and equipment. The generator derives clean truth documents from it, then applies **defects** and **traps**. A defect edits documents and declares the findings it must cause. A trap edits documents in a benign way that a naive auditor might flag: name variants, lab aliases, a superseded protocol, staff who left, unlisted staff documents, a misleading filename. Then the PDFs are rendered.

Because each defect declares its expected findings, running the rules on the truth documents must reproduce them exactly. That check currently passes on all 17 binders.

## Quick start

```bash
uv sync
uv run python -c "from pathlib import Path; from oracle.synth.dataset import SPECS, write; [write(s, Path('data')) for s in SPECS]"
```

Browse the binders at http://127.0.0.1:8000:

```bash
uv run python -c "from pathlib import Path; from oracle.web.app import serve; serve(Path('data'))"
```

Open **Evaluation Runs** in the dashboard to inspect saved calibrations, compare scores, and open each binder's answer key, findings, and grading decisions.

Audit a binder with local Ollama using the audit and activation dates for that binder:

```sh
uv run oracle audit data/dev/dev-04/binder --as-of 2026-12-10 --activation-date 2027-01-05
```

The report lists ranked findings, suggested next actions, and evidence file paths where available. Use `--json` to capture a structured report. A PDF that cannot be read or extracted makes the report incomplete and its recommendations provisional. The audit works from the binder PDFs and the supplied dates.

Replay the deterministic rules on the dev cases without an extraction model:

```sh
uv run oracle eval --system oracle --split dev
```

See the [evaluation runbook](docs/project/eval-runbook.md) for one-binder debugging and the planned CLI extensions.

LLM model specs are `provider:model`: `ollama:qwen3.5:9b`, `claude:sonnet`, `codex:gpt-5.6-terra`. Ollama must be running locally.

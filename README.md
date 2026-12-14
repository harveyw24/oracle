# oracle

Oracle is a conversational agent for clinical-trial site eBinders (electronic investigator site files). A coordinator selects a binder folder and gives the planned activation date. Oracle reports missing, expired or expiring, and inconsistent records, most urgent first: the ones that will block site activation come at the top. The binder audit is the agent's first workflow. It runs from the CLI and from the dashboard's chat. Status and next steps are in the [plan](docs/project/plan.md).

- **Writeup.** [Oracle Agent Overview](https://claude.ai/artifact/H9XL85Ko5htyu7EnpLT3Wf#d45d41f7-fe21), a one-page summary of the design, the benchmark and the results.
- **Dashboard.** [harveyw24.github.io/oracle](https://harveyw24.github.io/oracle/), a read-only copy of the dashboard with every recorded eval run, binder and trace. Live chat needs the local server (Quick start below).

The first regulatory profile is a US, single-site, interventional drug study under an IND, with a non-IND variant. Oracle is decision support for a regulatory coordinator, not a regulatory determination.

## Architecture

```
coordinator ──► chat agent ──────────► binder audit workflow ──► ranked findings + evidence
                                              │
   binder/ (PDFs)                             │
      │  PyMuPDF: text per page               │
      ▼                                       │
   classify, extract ── LLM, schema-bound ──► typed facts per document         documents.py, extract.py
      │
      ▼
   resolve ─────────── deterministic ───────► binder: people, labs, assets,     binder.py
      │                                        versions, PI, applicability
      ▼
   verify ──────────── deterministic ───────► findings                          checks/ (default)
      │                                                                         graph/  (--profile)
      ▼
   rank ────────────── deterministic ───────► tier P0–P3, then blocking date    findings.py
```

LLMs only read documents. Everything after extraction is plain Python that can be tested and replayed. Every finding has a check id, a subject (`person:jane-doe`, `lab:…`, `equipment:ECG-114`, `study`) and evidence file paths.

There are two verifiers behind the same report:

- **Rules** (`src/oracle/checks/`). There are 41 check functions in five domains: study, investigators, staff, labs and equipment. This is the default.
- **Graph audit** (`src/oracle/graph/`), opt-in with `--profile`. It projects the typed facts into a NetworkX study graph and evaluates a versioned requirement profile (`us-ind`, `us-non-ind`). It maps document concepts to CDISC TMF terms. It records which rules ran and why the profile was chosen. See the [graph audit runbook](docs/project/graph-audit.md) and the [ontology-backed workflow](docs/project/agent-architecture.md#the-ontology-backed-audit-workflow).

### Severity tiers

| Tier | Meaning | Examples |
|---|---|---|
| P0 | Regulatory gate: the trial cannot start | No IRB approval, approval does not cover the current protocol or consent, Form 1572 missing or unsigned |
| P1 | Sponsor activation gate | Missing investigator CV, license or financial disclosure; PI identity mismatch; delegation without PI sign-off; missing GCP or protocol training |
| P2 | Fix before first participant | Lab identity mismatch, missing normal ranges, calibration overdue, training after delegation start |
| P3 | Warning | Credentials or calibration expiring within 90 days of activation, stale CV under sponsor policy |

`src/oracle/definitions.py` is the single source of each requirement and its checks, including severity; `CHECKS` is derived from it.

## Components

| Path | Responsibility |
|---|---|
| `src/oracle/documents.py` | Typed fact model per document type. Shared by the generator (truth) and the extractor (LLM output). |
| `src/oracle/extract.py`, `llm.py` | PDF text, classification and typed extraction with a cache. `LLM` adapters for the Anthropic API, the Claude CLI, the Codex CLI and, optionally, local Ollama, with strict JSON schemas. |
| `src/oracle/binder.py`, `context.py` | Resolve documents into a binder: people, labs, version comparison, PI by majority vote. Audit and activation dates, and expiry classification. |
| `src/oracle/checks/`, `findings.py` | Rule verifier, check registry, tiers and ranking. |
| `src/oracle/graph/` | Graph verifier: requirement profiles, projection, rule patterns, profile selection. |
| `src/oracle/agent.py`, `cli.py`, `mcp_server.py` | Audit entry point shared by the CLI, the future chat agent and the MCP tool; the `oracle` commands. |
| `plugins/oracle-audit/` | Claude Code plugin: the binder-audit skill and the `audit_binder` MCP server. |
| `src/oracle/synth/` | Synthetic benchmark generator (see below). |
| `src/oracle/evaluate.py` | Truth replay: runs a verifier on truth documents and compares with the declared findings. |
| `src/oracle/calibrate.py`, `calibration_grading.py` | Agent evaluation: runs an auditor model on a binder copy and grades it against the answer key. |
| `src/oracle/web/` | Local dashboard: binders, PDFs, ground truth behind a toggle, and evaluation runs with scores, cost and model traces. |
| `data/{dev,holdout}/`, `data/v2/`, `data/v3/`, `data/v4/` | Datasets v1 to v4, each 18 dev and 6 holdout binders. A case folder holds only the PDFs an auditor sees. Dataset v4 is the current benchmark. |
| `data/keys/`, `data/v*/keys/` | Answer keys, kept apart from the PDFs: `manifest.json` (world) and `truth.json` (expected findings). |
| `runs/` | Every recorded eval run: sessions, traces, grades and costs. The dashboard reads them. |
| `artifacts/extract-cache.tar.gz` | The extraction cache behind those runs, so re-running them or chatting about a binder does not pay for extraction again. |
| `prototypes/graph_bakeoff/` | The property graph versus RDF/SHACL experiment behind the graph verifier. |
| `docs/project/` | [Plan](docs/project/plan.md), [decisions](docs/project/decisions.md) and their log, [results](docs/project/results.md), [learnings](docs/project/learnings.md), [eval runbook](docs/project/eval-runbook.md), [extraction](docs/project/extraction.md), [dataset v5](docs/project/dataset-v5.md). |
| `docs/research/` | Domain research. `verified/` holds cited, checked notes. |

## Synthetic benchmark

Each binder is generated from a **world manifest**, a typed model of one study site. It holds the study, protocol, consent and IB versions, the IRB approval history, the site, people with licenses, GCP, CVs, training and delegation, labs, and equipment. Every date and identifier printed in a PDF comes from the manifest. An LLM-written corpus supplies only background prose, and the prose is screened so it cannot state a checkable fact.

Generation runs in stages:

1. Build a clean world and check it against the **clean-world invariants** in `synth/validate.py`. Examples: training happens before delegation, a license is issued after the degree, and nothing lapses within 90 days of activation.
2. Apply **world defects**, which edit the manifest (25 kinds), and world traps.
3. Render the documents, then apply **record defects**, which drop, unsign or contradict a document (22 kinds), and **traps**. A trap is a benign variation that a careless auditor might flag: name variants, lab aliases, staff who left, superseded copies, misleading filenames.
4. Render the PDFs, and refuse the binder if any printed date or ID has no source fact.

Expected findings are checked three ways, and all three must agree on every binder:

- the findings each defect declares;
- a catalog that derives them from the manifest and documents (`synth/catalog.py`);
- the rule verifier run on the truth documents.

Generation is deterministic, so regenerating with no code change leaves `git status` clean.

Each dataset has 18 dev binders to tune on and 6 holdout binders, run once per candidate version. Datasets v2 to v4 were each built harder after Oracle saturated the one before; see [dataset v4](docs/project/dataset-v4.md).

## Evaluation

Two kinds of evaluation:

- **Truth replay** (`oracle eval`) checks a verifier against the declared findings, with no model calls.
- **Agent calibration** (`python -m oracle.calibrate`) measures what a model finds on its own.
  - **The auditor.** Each auditor gets a PDF-only copy of the binder, the audit and activation dates, and one fixed chat-style prompt, `calibrate.TASK`. It returns at most 40 issues, most urgent first.
  - **Isolation.** Claude sessions are restricted to that copy. A Codex session is rejected if any logged command leaves it. Claude tool calls and Codex commands are saved with the session.
  - **Grading.** A separate model, Sonnet 5.5 by default, matches findings to the answer key and must quote each match verbatim. Unmatched findings count as false positives, unless `--review-extras` asks the grader to check them against the binder.

Each run reports five scores:

- **Score.** Recall weighted toward blockers, using weights 8, 4, 2 and 1.
- **Top blocker first.** Whether the first finding is one of the most urgent expected issues.
- **F1.**
- **Issues found over expected.**
- **False positives.**

It also reports auditor cost, grading cost and seconds per binder. Severity agreement is not scored.

To compare raw Claude with Oracle's additions, add `+oracle` to a `claude:` model spec. That session gets the same prompt and binder plus the `plugins/oracle-audit` plugin: a skill describing the requirement ontology and an MCP tool, `audit_binder`, that runs the deterministic audit. The tool extracts with the arm's own model (calibrate sets `ORACLE_EXTRACTION_MODEL`, for example `claude:claude-haiku-5-5`), adds its extraction cost to the session as `tool_cost_usd`, and writes the documents, records, rule firings and findings it produced to `<binder>.graph.json` beside the session (`ORACLE_TRACE_FILE`). The dashboard shows that graph against the truth documents' graph, and an Ontology page lists the profiles, record kinds, rules and TMF mapping.

## Key design decisions

Full rationale is in [decisions.md](docs/project/decisions.md), and the dated log is [decisions.tsv](docs/project/decisions.tsv).

- **One fact model** shared by the generator and the extractor (D1).
- **LLMs read and code decides.** Applicability, dates, identity, severity and ranking are deterministic (D4).
- **The check registry is the only severity policy** (D3). Tiers are a product choice, not a regulation (D7).
- **Requirements are conditional.** IND-only documents, investigator-only credentials and current-staff training. No universal requirement without a cited source.
- **The ground truth is a manifest.** Defects declare their findings, and a separate catalog cross-checks them (D6, [dataset v3](docs/project/dataset-v3.md)).
- **Graph-backed verification with a shared taxonomy and versioned requirement profiles** (D15).
  - In the bakeoff, a NetworkX property graph and RDF/SHACL both matched every in-scope label.
  - The MVP uses the property graph.
  - The final choice of representation waits on independent rule authoring and the corrected dataset.
- **Evaluate the agent the way users meet it.** A fixed chat-style prompt, the same for every condition. Cheap grading that tracks cost and latency. Hard cases built from what a small model misses, not from more volume.

## Quick start

You need [uv](https://docs.astral.sh/uv/); it installs the Python version the project needs (3.14+). Everything else is optional: an `ANTHROPIC_API_KEY`, the `claude` or `codex` CLI, Ollama and Node (for the UI audit scripts). None of them are needed to sync, run the tests, replay the verifiers or browse the dashboard.

```bash
uv sync
tar xzf artifacts/extract-cache.tar.gz   # the extraction cache; see below
uv run python -c "from pathlib import Path; from oracle.synth.dataset import SPECS, write; [write(s, Path('data')) for s in SPECS]"
uv run pytest -q
```

The tests should all pass in under a minute, and regenerating the data leaves `git status` clean. Browse binders and evaluation runs at http://127.0.0.1:8000:

```bash
uv run python -c "from pathlib import Path; from oracle.web.app import serve; serve(Path('data'))"
```

For another port, pass it: `serve(Path('data'), port=8123)`.

`uv run oracle export-static site` writes a read-only static copy of the dashboard (every recorded run, binder, PDF and trace in compressed bundles, about 45 MB) that any static host serves. `.github/workflows/pages.yml` publishes it to GitHub Pages on every push to `main`.

No model, key or CLI is needed to browse. Live chat offers Claude Haiku through the Anthropic API when `ANTHROPIC_API_KEY` is set, and the Claude or Codex CLI option when `claude` or `codex` is on `PATH`; restart the server after changing either. With none of them, chat still opens: the example conversations load read-only from the history menu and the composer says to set `ANTHROPIC_API_KEY`.

### Recorded runs and the extraction cache

`runs/` is committed, so the dashboard opens with every eval run behind the results in [results.md](docs/project/results.md): scores, per-binder differences, cost and full agent traces. Absolute paths in those logs were rewritten to `<repo>` and `~`.

The Quick start unpacks the extraction cache (`tar xzf artifacts/extract-cache.tar.gz`, from the repo root). It restores `.cache/extract`, which holds the model's extraction for each document page keyed by content hash. Without it everything still works, but the first audit or chat on a binder pays for extraction again.

### Local models with Ollama (optional)

Nothing here needs Ollama: the server, the tests and the dashboard start without it, and the hosted providers cover every workflow. Install it only to run chat, extraction or agent evals on a local model for free, or to author corpus passages locally.

```sh
# install from https://ollama.com, then
ollama pull qwen3:8b          # the chat model; ollama pull qwen3.5:9b for the second option
ollama serve                  # skip if it already runs as a service
```

- Live chat lists Qwen3 8B and Qwen3.5 9B once the server answers on `OLLAMA_HOST` (default `http://localhost:11434`) and has the model pulled; reload the page after pulling. They are not hosted, so the spend box is not needed. A local agent turn takes minutes because Ollama serves one request at a time.
- The agent loop runs on a derived tag such as `qwen3:8b-oracle-ctx32k` that Oracle creates on first use with `num_ctx` 32768 (no extra weights). Ollama's OpenAI-compatible endpoint otherwise cuts prompts to about 2,048 tokens. A 32k context needs a few GB of extra memory; raise or lower `AGENT_NUM_CTX` in `harness.py` to fit.
- Extraction and agent-version eval arms take `ollama:<model>` specs (`uv run oracle audit ... --model ollama:qwen3:8b`; arm `agent-v7:ollama:qwen3:8b`). The old whole-binder native mode for Ollama is not restored, and `uv run python -m oracle.synth.corpus --model ollama:qwen3.5:9b` authors missing corpus passages. Dataset generation never calls a model; it reads the committed `corpus/*.json`.

Audit a binder with Claude extraction (`--model`, default `claude:claude-haiku-5-5`, needs the Claude CLI logged in), with the rules or with the graph verifier. These call a hosted model and cost money, apart from pages already in the extraction cache:

```sh
uv run oracle audit data/dev/d09/binder --as-of 2026-11-23 --activation-date 2026-12-18
uv run oracle audit data/dev/d09/binder --profile auto --as-of 2026-11-29 --activation-date 2027-01-05 --json
```

The report lists ranked findings, next actions and evidence paths. A PDF that cannot be read makes the report incomplete and its recommendations provisional.

Replay the verifiers on truth documents (free; each prints 0 missing and 0 unexpected), and calibrate an auditor model (hosted, costs money):

```sh
uv run oracle eval --system oracle --split dev
uv run oracle eval --system graph --split dev
uv run python -m oracle.calibrate --split dev --binders d10,d11,d14 --models claude:claude-haiku-5-5 --run-dir runs/my-run
```

Model specs are `provider:model`, for example `anthropic:claude-haiku-5-5` (API, needs `ANTHROPIC_API_KEY`), `claude:claude-haiku-5-5`, `codex:gpt-5.6-luna` or `ollama:qwen3:8b` (optional, below). See the [evaluation runbook](docs/project/eval-runbook.md) for costs, resuming runs and debugging one binder.

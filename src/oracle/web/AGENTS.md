# oracle.web

A local dashboard for the synthetic eBinder benchmark. Binders lists every binder in `data/` with an inline PDF viewer and a collapsible Answer key pane (expected issues, traps, planted faults, true facts). Chat runs the agent live on a dev binder. Evaluations charts progress by agent version and each arm against the native Haiku baseline, with one expandable card per arm: its runs, a per-binder table, and inline what each binder got right and wrong and what it tried. Traces opens live chat sessions step by step. Ontology shows the requirement graph. It is a benchmark dev tool, so the answer key is always shown on binder pages; it never reaches an auditor, which reads a PDF-only copy.

## Run

```sh
uv run python -c "from pathlib import Path; from oracle.web.app import serve; serve(Path('data'))"
uv run pytest tests/web -q
node tests/ui/audit.mjs http://127.0.0.1:8000   # layout audit of every view; see .claude/skills/ui-audit
uv run python tests/ui/serve.py                   # starts a dashboard with scripted chat on port 8769
node tests/ui/journeys.mjs http://127.0.0.1:8769    # binder, evidence, chat and trace interactions
uv run python tests/ui/serve.py --port 8770 --no-models   # real chat with no key or CLI
node tests/ui/journeys.mjs http://127.0.0.1:8770 no-models   # examples read-only, composer disabled
```

`uv run oracle export-static site` writes the read-only static copy published to GitHub Pages: `static_export.py` saves every GET response the UI can request into gzip bundles, and `static/static_mode.js` answers `/api/` fetches from them when `window.ORACLE_STATIC` is set. A new route or query the UI requests needs a matching line in `static_export.collect`.

Open http://127.0.0.1:8000. There is no build step. Edit files in `static/` and reload the page.

## Structure

- `catalog.py` holds the view models and pure functions that build them from `data/`. It has no FastAPI imports.
- `app.py` holds `create_app(data_root)` and `serve(...)`. Routes stay one or two lines each.
- `evals.py` builds the Evaluations benchmark: arms averaged over runs on the frozen dataset, one point per agent version, legacy runs archived.
- `static/` is the whole frontend, vanilla JS with hash routing. `base.css` holds the design tokens and shared components. `app.js` renders Binders (`#/binders[/<id>[/doc/<path>]]`). `evals_view.js` renders Evaluations (`#/runs[/<run>[/<model>[/<binder>]]]`; the route opens that arm, run and binder inline and updates with `history.replaceState`) and reuses the trace components from `agent_view.js`. `chat_view.js` renders live chat (`#/chat[/<conversation>]`; `#/agent` redirects there). `agent_view.js` renders Traces (`#/trace`, `#/trace/<run>/<model>/<binder>`). `graph_view.*`, `ontology_graph.*` and `concept_graph.*` render the Ontology.

The API:

| Route | Returns |
| --- | --- |
| `GET /api/binders` | `BinderSummary` list. Feeds both the sidebar and the overview table. |
| `GET /api/binders/{id}` | `BinderDetail`, the header plus the folder tree read from the PDFs on disk. |
| `GET /api/binders/{id}/truth` | `GroundTruth`, with defects, traps, ranked expected findings with likely documents, and facts by path. |
| `GET /api/binders/{id}/files/{path}` | The PDF. Paths that leave `binder/` or are not PDFs return 404. |
| `GET /api/evals?split=dev` | Metrics (score, weighted recall, precision, severity accuracy, false positives as a count and per binder, cost and seconds per binder; F1, top tier first and mean tier error as details) per arm, each run with a per-binder row (found, false positives, score, cost, seconds), with its harness (Oracle, claude -p, Codex CLI), per agent version on the frozen dataset, the Haiku baseline, and the dataset fingerprint. |
| `GET /api/agents/{name}` | One agent version for the details dialog: lineage, changes, prompt sections, world model, skills, tools as offered, and the verifier prompt. |
| `GET /api/runs` | Saved calibration runs, auditor models, binder completion, and match counts. |
| `GET /api/runs/{id}/models/{model}/binders/{binder}` | The ranked key, saved predictions, and grading decisions for a case. The key comes from the run snapshot when available. |
| `GET /api/runs/{id}/models/{model}/binders/{binder}/graph` | For plugin sessions with a `<binder>.graph.json`: the extracted trace, the same projection and rules run on the truth documents, and the diff (documents, records by kind, rules, and each expected finding classed as found, extraction loss or rule gap). 404 without a trace. |
| `GET /api/datasets` | Dataset versions with holdout size, best agent, baseline, per-version scores (`progress`) and native `baselines`, for the Progress chart. |
| `GET /api/agent/runs` | Saved agent and native sessions grouped by run and arm, with a one-line summary per binder. Live-chat turns appear as runs named `live-...`; runs on an older dataset are marked `legacy`. |
| `GET /api/agent/runs/{run}/models/{model}/binders/{binder}/trace` | One session's model inputs (system prompt split into sections, tool definitions, user message, answer schema), each model call's reasoning and text, ordered tool calls, corrections and verification, final issues and token, cost and latency totals. Never includes the answer key; grading is fetched separately from the evaluation case route and labelled in the UI. |
| `GET /api/agent/chat/options`, `GET /api/agent/chat/estimate` | Live chat models, binders and the per-turn spend cap; the estimated cost of the next turn. `MODELS` in `live_chat.py` declares each model with what it `needs` (an environment variable such as `ANTHROPIC_API_KEY`, or a CLI on `PATH`) and an `enable` line; `options` adds `available`, and the default is the first available model. Turns on an unavailable model return 400. Claude Haiku via the Anthropic API, Claude CLI and Codex CLI are hosted and need the spend box. Qwen3 8B and Qwen3.5 9B on local Ollama are `hosted: False`; their `needs` is `ollama:<model>`, usable when one short-timeout `/api/tags` probe (once per `options` call, never at startup) lists the model, and their `enable` line says to pull it and start `ollama serve`. |
| `POST /api/agent/chat/turns`, `GET /api/agent/chat/jobs/{id}`, `GET /api/agent/chat/conversations/{id}` | Start a turn, poll bounded model and tool activity, or restore a conversation and its active job. A hosted model needs `allow_hosted` on the first turn, which the client sends because the user chose that model (a toast says so); the conversation records the consent and later turns need no flag. Saved answers include ranked findings and observed activity. Full model and tool records stay in the trace. |
| `DELETE /api/agent/chat/conversations/{id}` | Remove a saved conversation's run folder and temp workspace. Only `live-*` folders directly under the runs root; 409 while a turn runs, 403 for seeded examples. |
| `POST /api/agent/chat/binders/{id}/prepare` | Warm a binder: copy its PDFs and add OCR text layers in the background, so the first turn skips both. |
| `GET /api/ontology` | Each requirement profile's record kinds and fields (observed on the dev truth projection plus rule matches), rules with readable clauses, and the document-type to CDISC TMF mapping. Built from the profile and rule objects, so new rules appear without UI changes. Each profile also has `graph` (`nodes` of type entity, doc or rule, and `edges` of kind relates, checks or about), built by `ontology_graph.py`; the `KIND_REL` table there maps record kinds to entities and document types, so a new record kind needs one row. |

## Gotchas

- Oracle agent runs save `<binder>.graph.json` (extracted documents, context and rule firings) through `harness.graph_trace`, built from the extraction cache with no model call. Older runs get theirs with `uv run oracle backfill-graphs <run> --data data/v4 --cache .cache/extract` (unpack `artifacts/extract-cache.tar.gz` first), which skips any session whose extractions are not all cached. The Ontology Binder graph defaults to the production version's extracted view and offers the generator truth as a toggle; the truth view has no typed facts for held-out record types.
- The folder tree comes from the files on disk, not from `truth.json`. Binders without ground truth, such as real ones later, still browse.
- `EVIDENCE_TYPES` in `catalog.py` maps a check id, or its family prefix, to document types. A document counts as evidence when its type matches and its subject (person, lab, or asset, keyed by `oracle.binder.person_key` and `lab_key`) is the finding's subject or it has no subject. The mapping is a review aid, not a scorer. Absence findings (`*.missing`) usually link to no document.
- Evaluations hashing is cached per file by (mtime, size) (`freeze.file_digest`, `evals.current_documents`), so regenerating `data/` still shows up on the next page load. The browser caches each API response per page load.
- The `flat` layout puts every PDF in folder `.`. The tree shows those PDFs with no folder header.
- Starlette decodes `%2F` in the file path before routing. `resolve_document` checks the resolved path, which is what makes traversal safe. Keep that check if you change the route.

## Next sessions

- **Evaluations binder rows.** Verdict first: what the answer key expected, what the agent reported with the judge's notes, then what it tried. Keep the saved grader and reviewed matches visible as distinct sources.
- **Binders.** The organized layout is the default. As-filed shows the auditor's view of the same PDFs. Search matches filenames, paths, and document types without changing the selected PDF. A dev binder's audit action opens `#/chat/new/<binder>` with the binder selected and waits for the user to send a message.
- **No model.** With no usable model, Chat opens: the seeded examples load from the history menu, the model menu shows every model disabled with its `enable` line, and the composer is disabled with a plain line to set `ANTHROPIC_API_KEY`. Ollama models are optional and appear disabled with their `enable` line when the server is down; saved `ollama:` arms list and display either way.
- **Chat context.** The composer shows a red "Choose a binder" control marked Required until a binder is chosen, then the binder chip replaces it; agent and model menus sit beside Send, whose reason for being disabled is in its tooltip and an aria-describedby note. The binder chip opens the PDF folder tree and inline preview without leaving Chat. The composer uses the planned activation date from the selected fixture and shows the agent version returned by the server. Saved conversations use the recorded arm for trace links.
- **Chat continuity.** Chat keeps the active conversation and draft per dataset in browser session storage. The saved conversation supplies completed turns and any current job. New chat clears that selection. Recovery during the initial send depends on receiving the first job ID. For a turn interrupted before that response, Chat restores the draft and asks the user to check Traces before retrying.
- **Evidence.** Answers render a small Markdown subset with DOM nodes. PDF paths are binder-relative and links can include `#page=N`. Use the same PDF viewer from Chat, Traces, and Binders. New answer cards read findings directly from the saved turn. Load the trace on demand for debugging and for older turns whose findings were saved only in the trace.
- **Traces.** `agent_view.py` reads saved sessions from the runs root and `live_chat.py` runs live chat on a PDF-only copy of a dev binder. Native arms open in the same deep dive with the inputs they did not have marked. Sessions saved after the logging change carry per-call tokens and latency (`model_calls`), the tool definitions and system prompt sent, and full tool results in `<binder>.tool-results.json`; older sessions still open. Evidence links open documents through the existing `#/binders/<id>/doc/<path>` route.
- Keep the frontend framework-free and build-free until a real need forces a change. Add a view as one render function that returns elements built with `h(...)`. Never use `innerHTML` with data, because document text is untrusted input.
- Ground truth must never leak into the default view. Only the overview table and the sidebar finding counts show truth-derived numbers, because they describe dataset coverage.
- Test through `TestClient` against the real `data/` folder, and assert literal paths and values.

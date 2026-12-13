# oracle.web

A local viewer for the synthetic eBinder benchmark. It lists every binder in `data/`, shows each binder's folder tree with an inline PDF viewer, and has a Ground truth toggle that reveals injected defects, traps, expected findings, and each document's true facts. It is a dev tool today and will become the product UI, so ground truth stays behind the toggle.

## Run

```sh
uv run python -c "from pathlib import Path; from oracle.web.app import serve; serve(Path('data'))"
uv run pytest tests/web -q
```

Open http://127.0.0.1:8000. There is no build step. Edit files in `static/` and reload the page.

## Structure

- `catalog.py` holds the view models and pure functions that build them from `data/`. It has no FastAPI imports.
- `app.py` holds `create_app(data_root)` and `serve(...)`. Routes stay one or two lines each.
- `static/index.html`, `static/app.js`, `static/app.css`, `static/model_trace.*` (run trace: prompt, numbered steps, graded findings), `static/graph_view.*` (Ontology page shell and the run Graph section) and `static/ontology_graph.*` (hand-rolled SVG requirement graph) are the whole frontend. It uses vanilla JS with hash routing (`#/binders`, `#/binders/<id>`, `#/binders/<id>/doc/<path>`, `#/agent`).

The API:

| Route | Returns |
| --- | --- |
| `GET /api/binders` | `BinderSummary` list. Feeds both the sidebar and the overview table. |
| `GET /api/binders/{id}` | `BinderDetail`, the header plus the folder tree read from the PDFs on disk. |
| `GET /api/binders/{id}/truth` | `GroundTruth`, with defects, traps, ranked expected findings with likely documents, and facts by path. |
| `GET /api/binders/{id}/files/{path}` | The PDF. Paths that leave `binder/` or are not PDFs return 404. |
| `GET /api/runs` | Saved calibration runs, auditor models, binder completion, and match counts. |
| `GET /api/runs/{id}/models/{model}/binders/{binder}` | The ranked key, saved predictions, and grading decisions for a case. The key comes from the run snapshot when available. |
| `GET /api/runs/{id}/models/{model}/binders/{binder}/graph` | For plugin sessions with a `<binder>.graph.json`: the extracted trace, the same projection and rules run on the truth documents, and the diff (documents, records by kind, rules, and each expected finding classed as found, extraction loss or rule gap). 404 without a trace. |
| `GET /api/agent/runs` | Saved agent sessions and the two native baselines (plain `claude -p` Haiku and Codex Terra), grouped by run and arm, with a one-line summary per binder and the arm's graded metrics (F1, false positives, top blocker first, cost and turns per binder). Live-chat turns appear here too, as runs named `live-...`. |
| `GET /api/agent/runs/{run}/models/{model}/binders/{binder}/trace` | One session's model inputs (system prompt split into sections, tool definitions, user message, answer schema), ordered tool calls, corrections and verification, final issues and token, cost and latency totals. Never includes the answer key; grading is fetched separately from the evaluation case route and labelled in the UI. |
| `GET /api/agent/versions` | Mean F1, false positives, top blocker first, cost and turns per agent version over the binder cohort graded for the most versions. Recall is left out because every arm saturates it. |
| `GET /api/agent/chat/options`, `GET /api/agent/chat/estimate` | Live chat models (local Ollama by default, Claude Haiku and Codex Terra as opt-ins), binders and the per-turn spend cap; the estimated cost of the next turn. |
| `POST /api/agent/chat/turns`, `GET /api/agent/chat/jobs/{id}`, `GET /api/agent/chat/conversations/{id}` | Start a turn (hosted models are refused unless `allow_hosted` is true), poll it, and read a conversation. Turn 1 is the audit; later turns resume the audit session. Each turn is saved under the runs root as `live-<time>-<binder>/`. |
| `GET /api/agent/architecture?version=v3` | The static agent layout for one version from `oracle.agents` and the prompt files: pipeline stages, versions, prompt sections, tools, verification and model roles. |
| `GET /api/ontology` | Each requirement profile's record kinds and fields (observed on the dev truth projection plus rule matches), rules with readable clauses, and the document-type to CDISC TMF mapping. Built from the profile and rule objects, so new rules appear without UI changes. Each profile also has `graph` (`nodes` of type entity, doc or rule, and `edges` of kind relates, checks or about), built by `ontology_graph.py`; the `KIND_REL` table there maps record kinds to entities and document types, so a new record kind needs one row. |

## Gotchas

- The folder tree comes from the files on disk, not from `truth.json`. Binders without ground truth, such as real ones later, still browse.
- `EVIDENCE_TYPES` in `catalog.py` maps a check id, or its family prefix, to document types. A document counts as evidence when its type matches and its subject (person, lab, or asset, keyed by `oracle.binder.person_key` and `lab_key`) is the finding's subject or it has no subject. The mapping is a review aid, not a scorer. Absence findings (`*.missing`) usually link to no document.
- Nothing is cached server-side. Regenerating `data/` shows up on the next page load. The browser caches each API response per page load.
- The `flat` layout puts every PDF in folder `.`. The tree shows those PDFs with no folder header.
- Starlette decodes `%2F` in the file path before routing. `resolve_document` checks the resolved path, which is what makes traversal safe. Keep that check if you change the route.

## Next sessions

- **Run viewer.** Evaluation Runs reads the calibration artifacts at `runs/<run_id>/`. Present the run and model scorecards above binder results. The hash route carries the run, model, and binder. Keep the saved grader and reviewed matches visible as distinct sources. The binder Ground truth toggle applies to the binder browser.
- **File explorer.** The binder opens in its as-filed layout by default, with the organized view available alongside it. Render folders as nested collapsible groups. Put document metadata in the preview header so the tree stays readable at narrow widths.
- **Agent.** `agent_view.js` renders `#/agent` (replay of a saved audit), `#/agent/trace/<run>/<model>/<binder>` (the deep dive) and `#/agent/architecture/<version>/<anchor>`. `agent_view.py` reads saved sessions from the runs root. `agent_live.js` and `live_chat.py` run live chat (`#/agent/live/<conversation>`). Native arms open in the same deep dive with the inputs they did not have marked. Sessions saved after the logging change carry per-call tokens and latency (`model_calls`), the tool definitions and system prompt sent, and full tool results in `<binder>.tool-results.json`; older sessions still open. Evidence links open documents through the existing `#/binders/<id>/doc/<path>` route.
- Keep the frontend framework-free and build-free until a real need forces a change. Add a view as one render function that returns elements built with `h(...)`. Never use `innerHTML` with data, because document text is untrusted input.
- Ground truth must never leak into the default view. Only the overview table and the sidebar finding counts show truth-derived numbers, because they describe dataset coverage.
- Test through `TestClient` against the real `data/` folder, and assert literal paths and values.

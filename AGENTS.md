# Agent guide

Read `docs/project/plan.md` first (status and next steps), then `docs/project/decisions.md`. `docs/project/key-files.md` lists where every prompt, model and record lives. Use `docs/project/eval-runbook.md` to reproduce failures and `docs/project/results.md` to record experiments. Log significant decisions as rows in `docs/project/decisions.tsv` and gotchas in `docs/project/learnings.md`.

## Principles

- **One fact model.** `src/oracle/documents.py` is shared by the generator and the extractor. To add a document field, add it there, render it in `synth/render.py`, set it in `synth/build.py`, and use it in a check.
- **LLMs read, code decides.** Extraction is the only LLM step within the binder audit workflow. Applicability, dates, versions, identity, severity and ranking are deterministic. Chat calls the workflow and explains its results. Fix messy LLM values with normalizers in `binder.py`, not prompt text.
- **One definition per requirement** (`src/oracle/definitions.py`). Tier, title, next step, statement, window, applicability, sources and board chip are written there once; `CHECKS`, the catalog, citations, chips and recommendations are read from it. Never hard-code a tier or a requirement fact elsewhere.
- **Defects declare their findings.** A new defect in `synth/defects.py` returns the `Expected` findings it causes. After any change to checks or defects, rules run on truth documents must reproduce every binder's expected findings with zero disagreements. A defect that changes a fact (an expiry, an approval, a delegation) is a `world_defect` and edits the manifest in `synth/world.py` before documents are built; one that loses, unsigns or contradicts a record is a `defect` on the built documents. Every clean manifest must pass `clean_world_violations`.
- **Holdout is for milestones.** Tune on the current dataset's dev split (`data/v4/dev`). Do not read holdout results while iterating.
- **Requirements are conditional.** 1572, IB and financial disclosure apply only to IND studies. CVs, licenses and disclosures apply to investigators. Training applies to staff currently on the delegation log. Do not add universal requirements without a cited source in `docs/research/verified/`.
- Code is readable without comments. Keep a comment only for a non-obvious why.

## Two worlds

The generator (`src/oracle/synth/`, `data/`) is the synthetic universe and its answer keys. The auditor (everything
the agent runs: definitions, rules, extraction, harness, prompts, agent versions) is the system under test.

- Issue types that existed before dataset v3 are shared: an auditor check defines each one and truth replay proves the
  keys with it. This is a known, accepted leak.
- New issue types are held out. The generator declares them with a verifier under `src/oracle/synth/truth/`, and the
  auditor gets no check for them. The auditor earns one only from a cited source in `docs/research/verified/` and a
  dev failure, both recorded in `docs/project/decisions.tsv`.
- Auditor code never imports the generator or the grader (`tests/test_boundaries.py`).
- Two subagent roles enforce the split with hooks (`.claude/agents/`): `generator` edits only the generator side, and
  `world-model` cannot read the generator, keys or judge files. The overseer runs evals and hands `world-model` failure
  reports (binder, what was missed or wrongly reported, the pages that show it), never the generator code.
- Tune on dev only. Holdout runs once per candidate version and its failures are not read to make changes.

## To add a check

1. **Definition.** Add a `Check` to an existing `Requirement` in `src/oracle/definitions.py`, or a new `Requirement`, with its tier, title, action, sources and `Chip`. Use `condition=IND_STUDIES` for IND-only requirements.
2. **Logic.** Add the rule under the same check id in `graph/requirements.py` (and any record it reads in `graph/projection.py`), plus the procedural check in `checks/`.
3. **Defect.** Add the defect in `synth/defects.py` that declares the finding, and the expected finding in `synth/catalog.py`.

`tests/test_definitions.py` fails if a rule, a procedural check and a definition disagree. The LinkML `RequirementId` slice only needs an entry when the requirement belongs to the people, delegation and training slice.

## Commands

```bash
uv sync && tar xzf artifacts/extract-cache.tar.gz   # once after cloning: the extraction cache
uv run pytest -q
uv run oracle eval --system oracle --split dev --data data/v4
uv run ruff check src && uv run ruff format src
uv run python -c "from pathlib import Path; from oracle.synth.dataset import SPECS, write; [write(s, Path('data')) for s in SPECS]"
uv run python -m oracle.synth.v2   # likewise oracle.synth.v3 and oracle.synth.v4, under data/v2 to data/v4
```

The first generation command writes dataset v1 (`data/dev`, `data/holdout`). Dataset v4 is the current benchmark. `runs/` holds every recorded eval run and is committed; run logs record absolute paths, so scrub them to `<repo>` and `~` before committing new runs.

Ollama is an optional provider (`ollama:<model>`, setup in the README); nothing required to start the server or run tests depends on it, and dataset generation reads the committed `synth/corpus/*.json` without a model (`python -m oracle.synth.corpus --model ...` authors missing passages). Generation is deterministic. Regenerating with no code change leaves `git status` clean.

## Gotchas

See `docs/project/learnings.md`. The ones that bite most often: Ollama skips optional schema keys unless every key is required (use `strict_schema`), its `/v1` endpoint truncates prompts to about 2,048 tokens (the agent loop uses a derived `num_ctx` tag), and combining some defects makes one of them unobservable.

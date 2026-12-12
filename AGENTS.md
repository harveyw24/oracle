# Agent guide

Read `docs/project/plan.md` first (status and next steps), then `docs/project/decisions.md`. Use `docs/project/eval-runbook.md` to reproduce failures and `docs/project/results.md` to record experiments. Log significant decisions as rows in `docs/project/decisions.tsv` and gotchas in `docs/project/learnings.md`.

## Principles

- **One fact model.** `src/oracle/documents.py` is shared by the generator and the extractor. To add a document field, add it there, render it in `synth/render.py`, set it in `synth/build.py`, and use it in a check.
- **LLMs read, code decides.** Extraction is the only LLM step within the binder audit workflow. Applicability, dates, versions, identity, severity and ranking are deterministic. Chat calls the workflow and explains its results. Fix messy LLM values with normalizers in `binder.py`, not prompt text.
- **Severity lives in `CHECKS`** (`findings.py`). Never hard-code a tier elsewhere.
- **Defects declare their findings.** A new defect in `synth/defects.py` returns the `Expected` findings it causes. After any change to checks or defects, rules run on truth documents must reproduce every binder's expected findings with zero disagreements. A defect that changes a fact (an expiry, an approval, a delegation) is a `world_defect` and edits the manifest in `synth/world.py` before documents are built; one that loses, unsigns or contradicts a record is a `defect` on the built documents. Every clean manifest must pass `clean_world_violations`.
- **Holdout is for milestones.** Tune on `data/dev`. Do not read holdout results while iterating.
- **Requirements are conditional.** 1572, IB and financial disclosure apply only to IND studies. CVs, licenses and disclosures apply to investigators. Training applies to staff currently on the delegation log. Do not add universal requirements without a cited source in `docs/research/verified/`.
- Code is readable without comments. Keep a comment only for a non-obvious why.

## Commands

```bash
uv run pytest -q
uv run oracle eval --system oracle --split dev
uv run ruff check src && uv run ruff format src
uv run python -c "from pathlib import Path; from oracle.synth.dataset import SPECS, write; [write(s, Path('data')) for s in SPECS]"
```

Generation is deterministic. Regenerating with no code change leaves `git status` clean.

## Gotchas

See `docs/project/learnings.md`. The ones that bite most often: Ollama skips optional schema keys unless every key is required (use `strict_schema`), and combining some defects makes one of them unobservable.

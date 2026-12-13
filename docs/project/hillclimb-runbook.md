# Hill-climbing runbook for the audit agent

This runbook covers how we improve Oracle's audit agent: how to propose a change, measure it, promote it and keep it from overfitting. It stands alone. The commands assume the repo root and a `.cache` that holds earlier extractions.

## 1. What we are optimizing

The agent audits a site regulatory binder for activation readiness. Deterministic checks find almost every labeled issue when extraction is right. The agent adds value in two ways: it catches and fixes extraction errors, and it sorts true from false positives among issues the checks do not raise. Every change should target one of these failure classes:

| Failure class | Symptom in a run | Usual fix |
|---|---|---|
| Extraction loss | an expected finding is missing; the check fires on truth documents | extraction schema or normalizer; agent `correct_fact` |
| Extraction noise | a check finding that the documents contradict | normalizer; agent triage plus `correct_fact` |
| Model-only false positive | an unmatched issue with no check id | principle in the prompt, verifier, or a check that settles the question |
| Restatement | a model-only issue that repeats a check finding | review step, duplicate detection |
| Ranking | the top blocker is not first | ranking stays in code; the agent must keep check order |
| Rule gap | a real issue that no check covers, seen in several binders | a new codified check (section 7) |

Headline metrics, all from `summary.json`: F1, recall (found over expected), false positives, top blocker first, and auditor cost per binder. Report turns and extraction cost beside them.

## 2. Process for one change

1. **Write the hypothesis** in `docs/project/results.md` before running. Use this form: *"Change X will remove failure class Y (observed in N binders: …), expected effect Z on metric M, with no loss elsewhere."*
2. **Bundle 2 or 3 hypotheses per run** when they touch different failure classes. Each needs its own attribution: a separate tool, a logged field, or a drop list, so the transcript shows which change removed which false positive.
3. **Create a new agent version** (section 4) and do not edit an existing one.
4. **Estimate the cost** (section 6) and stay under the run cap.
5. **Run on dev** with the previous version as a baseline arm in the same run directory, the same binders and the same judge:

   ```sh
   uv run python -m oracle.calibrate --split hard --binders hard-02,hard-03,hard-04,hard-05,hard-06,hard-07 \
     --models "agent-v3:claude:claude-haiku-5-5,agent-v4:claude:claude-haiku-5-5" \
     --judge claude:claude-sonnet-5-5 --run-dir runs/agent-v4-haiku --max-usd 1.5
   ```
6. **Read the transcripts**, not just the numbers. For each removed or new false positive, find the tool call or verifier verdict that caused it.
7. **Decide.** Keep the change if it meets the dev acceptance rule (section 3). Otherwise revert it and record why.
8. **Record** the run id, command, cohort, per-binder table, spend and decision in `results.md`, a row in `decisions.tsv`, and any gotcha in `learnings.md`.

One trial per arm first. Add a second trial only when the difference is within one issue per binder and the budget allows.

## 3. Acceptance and promotion

**Dev acceptance (every change):**

- F1 does not fall, and the change improves its target metric on at least 3 binders or on half of the cohort, whichever is larger.
- No new false positive at blocker or critical severity.
- Recall on blockers (class 1) does not fall.
- Cost per binder rises by no more than 50%, or the gain justifies it in writing.

**Promotion gate (milestones only):**

A version becomes the production baseline only after a standardized benchmark on the holdout split. Nobody looks at holdout results while iterating. The gate runs:

```sh
uv run python -m oracle.calibrate --split holdout \
  --models "agent-<candidate>:claude:claude-haiku-5-5,agent-<current>:claude:claude-haiku-5-5,claude:claude-haiku-5-5" \
  --judge claude:claude-sonnet-5-5 --run-dir runs/gate-<candidate>-<date> --max-usd <estimate x 1.3>
```

The candidate passes when all of these hold on the holdout:

1. F1 at or above the current baseline, and top blocker first at or above it.
2. Blocker recall at or above the current baseline.
3. Holdout F1 within 0.10 of the candidate's dev F1 (the dev-to-holdout gap, section 5).
4. False positives per binder at or below the current baseline.
5. Cost per binder within the budget set for the milestone.

The holdout is being rebuilt by the generator work. The gate is defined now and runs when the new holdout lands. Results go into `results.md` under a "Promotion gate" heading with the version config and its changelog.

## 4. Versioning

Each agent version is a named, immutable config in `src/oracle/agents.py`:

- `prompt`: a versioned file in `src/oracle/prompts/`. Edit a copy (`auditor-v4.md`), never the file an existing version uses.
- `world_model`: whether the rendered ontology is appended.
- `tools`: tool names from `oracle.harness`.
- `skills`: named workflows the prompt describes.
- `verify`: `none`, `in-loop`, or `in-loop+pass` (a separate verifier context, `prompts/verifier-v1.md`).
- `cite`: whether issues carry page evidence and model-only issues need a verified quote.
- `models`: the model for each step (`extraction`, `auditor`, `verifier`). `arm` means the arm's own model.
- `parent` and `changes`: the previous version and exactly what changed from it.

Run it as `agent-<name>:<provider>:<model>`, for example `agent-v3:claude:claude-haiku-5-5`. The legacy prefixes are `agent:` (v1) and `agent+onto:` (v2). The run manifest records each agent arm's full config with the prompt's and instructions' SHA-256 under `agents`. A run directory refuses to resume under a different config. The runs dashboard reads the manifests and plots trendlines and a cost-versus-accuracy scatter across versions. For runs from before manifests carried versions, the version is inferred from the model prefix.

Changelog so far:

| Version | Parent | Change |
|---|---|---|
| v1 | — | Four numbered instructions over seven read-only tools |
| v2 | v1 | Rendered ontology world model appended to the prompt |
| v3 | v2 | Persona and principles prompt with skills; `correct_fact`; `review_issues`; evidence and quote check |
| v3-pass | v3 | Separate-context verifier call on model-only issues |

## 5. Overfitting guards

- **Fixes name a failure class, not a binder.** A hypothesis that only explains one binder is not accepted.
- **No binder ids or binder-specific facts in prompts, tool descriptions or skills.** Names, protocol numbers, dates and file names from the dataset never appear. Examples use generic forms ("a file named draft").
- **Prompt edits become rare.** Once the persona and principles settle, prefer, in order: a check, a normalizer, a tool, a skill and, last, a prompt sentence. A prompt change must name the principle it serves. New specific heuristics are allowed only for the most common observed false positives, each tied to an existing principle.
- **Improvement across several binders** (section 3), never one.
- **Track the dev-to-holdout gap** at every promotion gate. If the gap grows across two gates, stop tuning on dev and refresh the dev set.
- **The answer key never reaches the auditor.** Only the judge sees `answer-keys/`. The judge sees each issue's title, severity, documents and check id. Evidence fields are for presentation and are stripped before grading.
- **Generator gaps are not agent wins.** When a false positive comes from an unrealistic binder (the protocol implies equipment the world does not require), fix the generator and rerun. Do not teach the agent to ignore it.

## 6. Cost discipline

- **Estimate before each run** and write it in `results.md`: sessions × cost per session + binders × uncached extraction + judged sessions × judge cost. Observed Haiku 5.5 costs, December 2026:

  | Item | Cost |
  |---|---|
  | Haiku extraction, uncached | about $0.075 per binder (110 to 120 calls) |
  | Agent session, Haiku, cached extraction | $0.01 to $0.03 |
  | Separate verifier call, Haiku | under $0.01 per binder |
  | Sonnet judge | about $0.02 per session |
  | Native `claude -p` Haiku | about $0.22 per binder |

- **Pre-extract** new binders once, before running several arms, so parallel arms do not pay for the same extraction twice. Extraction is cached in `.cache/extract`, keyed on model, prompt and document text. The script in section 9 does this.
- **Cap spend** with `--max-usd` (whole run) and `--session-usd` (per session). The run stops before it would exceed the cap.
- **Judge with Sonnet or better every time** (`--judge claude:claude-sonnet-5-5`). Never grade with the auditor's own model.
- Codex sessions are not metered. Report them as unmetered rather than free.

## 7. Rule mining (postmortem step)

After each dev run:

1. Collect model-only issues that the judge counted as true, `valid_unlabeled`, or false.
2. Group true model-only issues by the requirement they invoke. A group seen in **3 or more binders** becomes a candidate check.
3. For each candidate, write: the requirement statement, a cited source in `docs/research/verified/`, the facts it needs (fields in `documents.py`), the rule, a generator defect that triggers it, and a trap that must not trigger it.
4. Implement it through the normal check path (catalog entry, graph rule, generator defect, truth replay with zero disagreements). Once a check covers the family, the agent's principle "one problem, one issue" drops the model-only version on its own.
5. Group false model-only issues by principle. A family that keeps recurring is a candidate for a verifier example, or for a check that settles the question deterministically (for example, recognizing electronic signatures).

## 8. Measuring a verification design

Verification is the agent's core skill. Compare designs in one run with a shared baseline:

- **In-loop** (`v3`): the auditor calls `review_issues` on its draft and decides itself.
- **Separate context** (`v3-pass`): after the session, a fresh call that never saw the auditor's reasoning keeps or drops each model-only issue from the cited pages. Its model can differ from the auditor's (`models.verifier`).

Attribute each removed false positive to the review tool, the verifier verdict or the quote check by reading `dropped`, `verification` and the `review_issues` call in the session file.

## 9. Commands

```sh
# Tests and lint
uv run pytest -q
uv run ruff check src && uv run ruff format src

# Which binders have cached extractions for a model
uv run python - <<'PY'
from pathlib import Path
from oracle.extract import Cached, extract_document, read_pdf
from oracle.harness import NoCalls
for split in ("dev", "hard"):
    for binder in sorted(Path("data", split).iterdir()):
        root, missing = binder / "binder", 0
        for pdf in sorted(root.rglob("*.pdf")):
            try:
                extract_document(Cached(NoCalls("claude:claude-haiku-5-5"), Path(".cache/extract")),
                                 pdf.relative_to(root).as_posix(), read_pdf(pdf))
            except RuntimeError:
                missing += 1
        print(binder.name, "uncached documents:", missing)
PY

# Dashboard over another checkout's runs
uv run python -c "from pathlib import Path; from oracle.web.app import serve; \
  serve(Path('data'), port=8003, runs_root=Path('../oracle-harder/runs'))"
```

## 10. Open decisions

The user should rule on these.

1. **Verifier model.** v3-pass verifies with the auditor's own model (Haiku) to keep arms comparable. Should the default verifier be Sonnet, at about $0.01 to $0.02 more per binder?
2. **Uncited model-only issues.** v3 drops any issue without a check id whose quote is not on the cited page. This is strict. Keep it, or downgrade such issues to a separate "needs review" list?
3. **Dev acceptance thresholds.** Section 3 uses 3 binders or half the cohort, and a 50% cost ceiling. Are these the right numbers?
4. **Promotion gap.** Is 0.10 F1 the right tolerance for the dev-to-holdout gap?
5. **Cost reporting.** Should cost per binder include amortized extraction ($0.075) or only the session? The dashboard currently shows what each run paid, so a run that extracted looks more expensive than one that reused the cache.
6. **Second trials.** Should every comparison get two trials once the per-run cost is under $1, rather than only borderline ones?

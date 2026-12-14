# Evaluation and hill-climbing runbook

How to measure Oracle, improve it, and record what happened. Run commands from the repo root. Read
[plan.md](plan.md) for the current production version and benchmark, and [decisions.md](decisions.md) for why things
are the way they are.

## 1. Dev and holdout

Each dataset version (`data/`, `data/v2`, `data/v3`, with `freeze.json` per version) has a dev split and a holdout split.
Dev is for finding failures and tuning. Holdout tells us whether a tuned version generalizes. Holdout is useful only
if nothing we change was shaped by it.

### Who sees what

| Role | Works on | May read | May not read |
| --- | --- | --- | --- |
| Overseer (the main session or person running the loop) | runs evals, writes failure reports, decides promotion | dev runs in full; holdout **headline numbers only** | holdout sessions, judge files, traces or binder PDFs while a version is being tuned |
| `world-model` subagent | the auditor: definitions, rules, extraction, prompts, skills, tools, agent versions | dev failure reports, dev binders and runs, `docs/research/verified/` | generator code, answer keys, judge files, anything with `holdout` in its path |
| `generator` subagent | the synthetic world: `src/oracle/synth/`, `data/` | generator side, research | edits to the auditor |

Holdout headline numbers are score, weighted recall, precision, false-positive count, cost and latency per binder, read
from `summary.json` or the Evaluations page with the Holdout toggle. Do not expand a holdout arm's binders while a
version is being tuned.

### What enforces it

- `.claude/hooks/role_guard.py` denies the `world-model` role any path or command that mentions generator code, keys,
  judge files or `holdout`. The hooks load only when the subagent type is registered at session start, so a role
  started any other way relies on instructions. Say so in the run's decision row.
- `calibrate --split holdout` refuses a run directory whose name lacks `holdout`, so every holdout run is covered by
  the guard.
- `tests/test_boundaries.py` keeps auditor code from importing the generator or the grader.

### The holdout protocol

1. Finish the candidate on dev first: its changes are committed and its dev numbers recorded.
2. Run holdout **once** for that candidate, in a directory named for it (`runs/hc-v42-holdout`).
3. Record the headline in [results.md](results.md) and a row in [decisions.tsv](decisions.tsv). Compare with the
   production version's holdout headline and decide.
4. Do not change the candidate because of its holdout result. A failed candidate goes back to dev failures.
5. If anyone reads holdout details by mistake, record it in decisions.tsv. That dataset version's holdout no longer
   counts as unseen for later versions; plan the next dataset version.

### Two dev halves

Split dev into two halves (for v3: A = k02 k05 k08 k11 k14 k17, B = k03 k06 k09 k12 k15 k18). Diagnose and tune on A.
Run B only to confirm a candidate before its holdout run. A change that lifts A but not B is fitted to A's binders.

### When a dataset is used up

A dataset version is saturated when the best agent scores 0.95 or more on its holdout (the dashboard tags it). Then
the generator role builds the next version with harder cases and new held-out issue types (see
[benchmark-v3.md](benchmark-v3.md) for how v3 was built). New issue types are verified generator-side under
`src/oracle/synth/truth/` and the auditor gets no check for them until a dev failure and a cited source justify one.

## 2. The hill-climbing loop

One round produces one new agent version. Keep rounds small: one hypothesis per version.

1. **Run the production version on dev half A** (section 5). Read the misses and false positives on the Evaluations
   page, then the trace page for each.
2. **Write a failure report** for each failure worth fixing: binder, the finding missed or wrongly reported, the
   pages that show the truth, and what the trace shows the agent saw and did. This is all the `world-model` role gets.
3. **Find the layer** that failed (table below). Fix the earliest broken layer first: a wrong extracted fact makes
   every later step look wrong.
4. **Make the smallest general change.** It must name a class of failure, never a binder, person, date or number
   from a case. A new requirement or check needs a cited source in `docs/research/verified/`.
5. **Add a new agent version** in `src/oracle/agents.py` (`changes` lists every change in one sentence each; `base`
   names the parent when it isn't implied by the name). Never edit a released version: runs are pinned to its config.
6. **Prove it on dev.** `uv run pytest -q`, exact truth replay on every dataset, then half A, then half B. Compare
   with production on the same binders, same judge and fresh-priced extraction (section 4).
7. **Holdout once**, record, and promote if it wins (section 6).

### Where a failure lives

| Symptom in the trace | Layer | Where to change it |
| --- | --- | --- |
| A document typed wrong, a field null or wrong, a scan read as empty | Reading and extraction | `extract.py` variant: type descriptions, schema notes, preprocessing (OCR, date rejoin); normalizers in `binder.py` |
| Facts right, the rule fired wrong or not at all | Rules | `definitions.py`, `graph/requirements.py`, `checks/` (see AGENTS.md, "To add a check") |
| Rule right, the agent dropped or rejected the finding | Verification | prompt and skills (`verify-draft`), harness settings (`strict_rejections`, `reinstate`) |
| Agent never looked at the document or relation | Exploration | prompt principles, the `guided-review` skill, the world model |
| Correct issue, wrong tier or wrong order | Severity | `definitions.py` tiers; never the prompt |
| Valid issue the key lacks | Labels | a generator fix, through the `generator` role |

## 3. Choosing the mechanism

The system has several places a change can go. Each has a job. Put a change where its job is.

| Mechanism | In Oracle | Use it for | Not for |
| --- | --- | --- | --- |
| Deterministic code | definitions, rules, checks, harness settings | anything that must always hold: applicability, dates, windows, identity, severity, ranking, caps, rejection rules | judgment over messy text |
| Extraction | `extract.py` variants, `binder.py` normalizers | turning PDFs into the right typed facts | deciding whether a fact is a problem |
| Tools | harness tools (`run_checks`, `review_issues`, `correct_fact`, ...) | giving the agent an ability or a view it cannot get otherwise, or replacing a multi-step action it keeps getting wrong | instructions; a tool's description says what it does and when to use it, not policy |
| Skills | `skills` on the version (`triage`, `correct-extraction`, `guided-review`, `verify-draft`, `cite-evidence`) | a procedure needed in some situations, loaded when the situation arises | rules that apply to every session |
| System prompt | `prompts/auditor-*.md` | the role, the situation, the goal and the principles that apply throughout, with the reason for each | case specifics, checklists of known issues, emphasis in capitals |
| World model | the rendered ontology appended to the prompt | the domain's entities, roles, tasks, dated events and requirements the agent reasons with | procedure |
| Model and effort | `models`, `@effort` on the spec | a last resort once the cheaper layers are exhausted | papering over a reading or rule bug |

Rules of thumb:

- **LLMs read, code decides.** If a fact can be computed, compute it. Move judgment into code once it is understood.
- **Prefer the earliest layer that fixes the class of failure.** A normalizer beats a prompt sentence; a check beats
  asking the agent to notice.
- **Explain why, don't shout.** Current Claude models follow plain instructions closely; a reason generalizes, while
  emphatic wording makes a behavior trigger where it shouldn't.
- **Keep context small and high-signal.** The agent pulls documents through tools when it needs them instead of
  receiving the binder up front.
- **Design tools for the agent, as for a new colleague.** Few tools that each do a whole job, returns that carry
  meaning (names and pages, not ids), errors that say what to do next.
- **Add complexity only when a measured failure needs it.** Each new tool, skill or verification pass costs tokens
  and time on every binder; check cost and latency alongside score.
- **Read traces, not only scores.** A score moves for many reasons; the trace shows which one.

Further reading:

- [Prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) and the [prompt engineering overview](https://docs.claude.com/en/docs/build-with-claude/prompt-engineering/overview)
- [Building effective agents](https://www.anthropic.com/research/building-effective-agents)
- [Writing effective tools for AI agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
- [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview) and [skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)

## 4. Metrics, cost and latency

- **Score** is F2 of precision and tier-weighted recall (P0 8, P1 4, P2 2, P3 1), with half credit for a severity one
  class off and a quarter for further. A miss costs four times a false alarm.
- **Weighted recall** is the older headline, kept for continuity. **Precision** counts unmatched issues the judge
  rejects as false positives. **Severity accuracy** is the share of found issues at the key's tier.
- **Cost** is dollars per binder. Native Claude is priced by the CLI. Codex is priced from token usage at API list
  price (`CODEX_PRICES` in `llm.py`). Judge calls are not metered yet.
- **Agent cost and latency include a full extraction.** Sessions read extraction from a cache, so the paid amount
  understates it. Before comparing versions, price each binder's extraction from a cold cache:

  ```sh
  uv run python -m oracle.calibrate price agent-v6:claude:claude-haiku-5-5 --data data/v3 --split holdout
  ```

  This writes `.cache/extract-cost/<split>-<binder>-<backend>-<variant>.json` with dollars and seconds (about $0.15
  a binder). The dashboard swaps each session's paid extraction for that record. Cost shows n/a when no full price is
  known; never compare a run whose extraction was only partly priced.

### Extraction quality

A monitor, not a benchmark: it compares each extracted document with its truth document to find extraction gaps. It reads the extraction cache and calls no model unless `--fresh` is passed.

```bash
uv run python -m oracle.diagnose quality --data data/v4 --split dev --binders p03 p05 p14 --variant v4 \
  --extraction-model claude:claude-haiku-5-5 [--fresh] [--label name]
```

It writes `runs/extraction-quality/<label>.json` and [extraction.md](extraction.md) lists the runs by extraction version. It reports classification confusion, then per type and field the match rate (dates exact, people ignoring titles and degrees, lists as sets, entries matched by person or code), values missing or spurious, and null values in fields the rules read (found by running the rules on truth documents with attribute access recorded). Retyped documents count only in the confusion, not in field rates. Uncached documents are listed as cache misses, never extracted. `--fresh` extracts into an empty temporary cache and records cost and seconds. Each type is tagged as present in both splits or one (counted from truth); use `--split holdout` only at a milestone, and do not tune from it.

## 5. Commands

```sh
uv run pytest -q
uv run oracle eval --system oracle --split dev --data data/v3            # exact truth replay
uv run python -m oracle.synth.v3                                          # regenerate v3 (deterministic)

# one arm on dev half A, Sonnet judge (the default)
uv run python -m oracle.calibrate --data data/v3 --split dev \
  --binders k02,k05,k08,k11,k14,k17 \
  --models agent-v6:claude:claude-haiku-5-5@medium \
  --run-dir runs/hc-v43-v3-dev-a --max-usd 3

# holdout, once per candidate
uv run python -m oracle.calibrate --data data/v3 --split holdout \
  --models agent-v4.3:claude:claude-haiku-5-5@medium --run-dir runs/hc-v43-holdout --max-usd 3

uv run python -m oracle.calibrate rescore runs/<run>     # recompute a summary after a scoring change
```

- Rerunning the same command resumes pending sessions and judgments. The manifest pins models and judge, so give
  each new arm its own run directory.
- `--max-usd` reserves the session cap times the worker count up front, so a cap below that stops before starting.
- To regrade with another judge, copy the `*.session.json` files to a new run directory and pass `--judge`.
- `rescore` refuses a run whose binders are no longer in the dataset.

### Native baselines

Baselines measure the model with no Oracle harness: native Claude (`claude:claude-haiku-5-5@medium`) and native
Codex (`codex:gpt-6.1-terra@medium`). They get the same brief and a copy of the binder holding only its PDFs.

- Claude reads PDFs with its own file tool, text and page images together.
- Codex reads text through `../read-binder-pdf`. Pages with no text layer are rendered to images beside the binder,
  and the helper names the image for Codex to view, matching what Claude sees.
- A Codex session is rejected if any command reaches outside its binder copy (`outside_workspace`), since its
  sandbox can read the whole disk. A usage limit fails every remaining session with a reset time; rerun later.
- Arms are `claude:`, `codex:`, `anthropic:` (Anthropic API, needs `ANTHROPIC_API_KEY`, priced from list prices) or the optional `ollama:` (local, free, one request at a time; see the README for setup). The Ollama agent loop uses a derived `<model>-oracle-ctx32k` tag so the whole prompt reaches the model; check `model_calls[].input_tokens` in a session to confirm it exceeds 2,048. Calibrate defaults to one worker when any model is `ollama:`.

### Dashboard

Ports 8000 and 8001 serve `data/` from the worktree they start in and read that worktree's `runs/`. Restart both after
any change the dashboard shows. After a UI change, run `node tests/ui/audit.mjs` and look at screenshots at 1280 and
1700 wide.

## 6. Promotion and records

Promote a candidate when its holdout score beats production and no other headline number regresses without a
decision that accepts the trade. Set `PRODUCTION` in `agents.py`.

Record every round:

- [results.md](results.md): run directories, command, models, binders, headline numbers with denominators, cost and
  latency (and whether extraction was cold-priced), new misses or false positives on dev, and the decision.
- [decisions.tsv](decisions.tsv): one row per decision (`ts, phase, decision, why, evidence, result`).
- [learnings.md](learnings.md): any gotcha that will bite again.
- [plan.md](plan.md): the current production version, benchmark and next step.

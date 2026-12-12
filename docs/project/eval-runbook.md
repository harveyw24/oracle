# Dev evaluation runbook

Run these commands from the repo root. Start with one dev binder, save the smallest failing case, and expand to the full dev set after the targeted check passes. The [roadmap](plan.md) describes the next acceptance milestones.

## Reproduce a finding

The eval system name `oracle` means truth replay. It uses `truth.json` as input to the checker, bypassing the PDF reader and extraction model. It compares the exact `(check, subject)` pairs, including duplicate labels. It exits nonzero on disagreements or unreadable truth files. A clean replay establishes label agreement. Domain review establishes whether the labels and scenario are valid.

```sh
uv run oracle eval --system oracle --split dev --binder dev-04
uv run oracle eval --system oracle --split dev
```

Save both sides of the comparison in a fresh run directory. The second command in this example uses local Ollama, with the fixture dates passed explicitly.

```sh
mkdir -p runs
oracle_run_dir="$(mktemp -d runs/dev-04.XXXXXX)"
uv run oracle eval --system oracle --split dev --binder dev-04 --json > "$oracle_run_dir/truth-replay.json"
uv run oracle audit data/dev/dev-04/binder --as-of 2026-12-10 --activation-date 2027-01-05 \
  --model ollama:qwen3.5:9b --json > "$oracle_run_dir/audit.json"
```

1. Compare the expected finding and audit recommendation using the check ID and subject. For a mismatch on truth replay, inspect the source requirement, scenario, and checker before revising a label.
2. For a mismatch on the PDF workflow, open the cited PDF and inspect the relevant fields. Check classification, the extracted value or missing field, normalization and entity joins, then rule evaluation. For an absence finding, check which docs were inventoried and whether any failed extraction.
3. For a mismatch in chat, compare the tool arguments and returned workflow report with the chat response. Inspect binder context, tool choice, priority order, and evidence links.
4. For an unmatched calibration prediction, classify it as a real extra problem, a duplicate, or a false positive. Spot-check judge matches and severity on any claimed blocker. Record confirmed label or generator problems before tuning.

Dev-04 is the first extraction regression to reproduce. Compare the protocol signature page and the two investigator CVs with the extracted signature and date fields. The [recorded baselines](results.md) give the expected findings and observed outcome.

## Generate a dev candidate

Use a separate directory to preserve the benchmark inputs used by other experiments. The v1 writer replaces each generated binder directory at its destination.

```sh
mkdir -p runs
oracle_candidate="$(mktemp -d runs/dataset-dev.XXXXXX)"
uv run python - "$oracle_candidate" <<'PY'
from pathlib import Path
import sys

from oracle.synth.dataset import SPECS, write

root = Path(sys.argv[1])
for spec in SPECS:
    if spec.split == "dev":
        write(spec, root)
PY
uv run oracle eval --system oracle --data "$oracle_candidate" --split dev
```

Generate the same candidate twice and compare file contents before accepting regeneration changes. Review each changed case against the invariant checks and its cited requirement. Use the `--binder` option to isolate a case. Keep the versioned dev dataset fixed while comparing workflow changes. Holdout runs belong to milestone checks.

## Calibration smoke run

Replay the saved pilot's reporting offline before making fresh model calls. Its session and judge artifacts live under `runs/calibration-pilot/` in the original workspace. See the [recorded results](results.md) for the pilot counts.

```sh
uv run python - <<'PY'
import json
from pathlib import Path

from oracle.calibrate import summarize

run = Path("runs/calibration-pilot")
print(json.dumps(summarize(run, ["haiku"], [Path("data/dev/dev-04")]), indent=2))
PY
```

A fresh pilot uses Claude for both auditing and judging, with the judge configured as Opus. Record the selected model, binder cohort, and outcome with the run. Use `--run-dir` to resume the same inputs or create a fresh directory for a change.

```sh
uv run python -m oracle.calibrate --help
mkdir -p runs
oracle_calibration_dir="$(mktemp -d runs/calibration-dev-04.XXXXXX)"
uv run python -m oracle.calibrate --models haiku --split dev --binders dev-04 \
  --run-dir "$oracle_calibration_dir"
```

Before a full dev run, verify that the runner can report the requested, completed, and failed cases and distinguish severity-correct from issue recall. The current pilot summary provides completed binder IDs and severity confusion counts. Treat missing cases and judgments as incomplete runs when interpreting scores.

## Full local calibration

With Ollama running and the three models installed, run the full dev cohort without hosted calls. The auditors receive all extracted PDF text and filenames, plus the audit and activation dates. Claude's uninformed sessions browse a binder copy, so record the input method when comparing the two protocols.

```sh
uv run python -m oracle.calibrate --split dev \
  --models ollama:qwen3.5:9b,ollama:qwen3:8b --judge ollama:gemma4:12b \
  --run-dir runs/calibration-v1-dev-local-compact
```

Use a new run directory for a new cohort or settings. The manifest records hashes for binder inputs and the prompts. Rerunning the same command resumes pending sessions and judgments. A result counts as complete only when both artifacts exist. Local auditors have a 16-finding limit and a bounded retry for invalid JSON or output that reaches the generation limit. Review local judge matches and purported valid unlabelled findings before using them to revise labels. Reference-path overlap measures citation agreement with the truth replay at file level. Page and quote correctness need a separate check.

## Compare one change

1. Record the hypothesis, failing case and finding, baseline run, dataset identity, and proposed change. Classify the failure as data or labels, reading or extraction, resolution or checks, or chat and workflow use.
2. Run the baseline and candidate on the same binder snapshot. Hold grader and run settings fixed except for the variable under test. For a dataset or scorer change, rerun the baseline on the revised inputs. Preserve both outputs. Use a fresh extraction when measuring runtime and record whether caching was enabled.
3. Check the targeted case, exact truth replay, and the relevant dev regression set. Compare severity-correct blocker and critical-issue recall, false blocker counts, ranking, evidence accuracy, and latency and cost where measured. Report missing measurements explicitly. Run the full dev set before promoting a change to the baseline.
4. In [results.md](results.md), record run IDs, commands, model and settings, binder set, changed metric counts and denominators, new misses or false blockers, and the keep or revert decision. Promote a change only after examining critical regressions and documenting any accepted tradeoff.

## CLI backlog

| Command | First capability |
|---|---|
| `oracle eval --system oracle --split dev --binder ID --json` | **Available.** Exact truth replay with requested and completed binder IDs and missing or unexpected findings. |
| `oracle synth --split dev --out DIR` and `oracle validate --split dev --data DIR` | Generate a candidate, validate timelines and paths, and export coverage by requirement, variant, subject and trap. |
| `oracle eval --system pipeline` and `oracle eval --system naive` | Pin the data and model configuration, run a selected binder cohort, and save per-binder results plus a shared scorecard. |
| `oracle calibrate` | Expose the existing uninformed runner through the same CLI once completion, severity scoring, and resume accounting are verified. |
| `oracle inspect RUN --binder ID` and `oracle compare BASELINE CANDIDATE` | Inspect saved facts, evidence and tool traces. Show per-case deltas and flag incompatible data, scorer, or input settings. |
| `oracle eval --system agent` | Replay chat cases and score workflow choice, binder context, grounding, ranking, and incomplete-result handling. |

The run runner should record the dataset fingerprint and selected binder IDs, code revision or patch, command, model and settings, extraction and grader versions, completion status, and elapsed time and cost. Store one JSON per binder plus a summary under `runs/`. Keep raw extracted facts, evidence, tool calls and judge decisions where they help replay a failure. Keep shareable outcome notes in `results.md`, since the run directories are ignored by Git.

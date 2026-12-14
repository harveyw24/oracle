# Roadmap and status

Last updated 2026-12-14. Start here, then read [decisions.md](decisions.md) and the [evaluation runbook](eval-runbook.md). Baselines and experiment outcomes go in [results.md](results.md). Record significant decisions in [decisions.tsv](decisions.tsv) and reproducible gotchas in [learnings.md](learnings.md).

## Current focus

Hill climbing is paused for review. Agent v7 (Haiku 5.5) is production and dataset v4 (`data/v4`, 18 dev and 6 holdout) is the benchmark: on the v4 holdout v7 scores 89.8% F2 against 54.4% for native Haiku 5.5 and 59.9% for native Terra 6.1 (results.md). Datasets v1 (`data/dev`, `data/holdout`), v2 and v3 are frozen beside it.

The work is written up for the team in a one-pager (design, eval, development decisions, results and next steps) and can be browsed in the dashboard (Evaluations, Binders, Ontology, Chat). Every recorded run is committed under `runs/`, and the extraction cache ships as `artifacts/extract-cache.tar.gz` (README, Recorded runs).

Next, in order: trust the measurement (expert review of binders and keys, labelled unmatched findings, repeat runs with intervals), harder evals (device, multi-site and non-US studies, real-world scans, ambiguous binders), then cost and speed (model routing, caching, faster extraction) and production (Bedrock, per-site memory, eBinder integration).

The sections below are the history of how the project got here.

## Version rename (2026-12-13)

Agent versions were renamed so that promoted versions are whole numbers and variants hang under them. Production is v7. Records written before the rename (decisions.tsv, results.md, earlier sections here and in learnings.md) keep the old names; read them through this table. Extraction variants are a separate namespace and keep their names (v1 to v5.4).

| Old | New | | Old | New |
|---|---|---|---|---|
| v1, v2, v3, v4 | unchanged | | v5.2 | v6.3 |
| v3.1, v3.2 | unchanged | | v5.3 | v6.4 |
| v4.1 | v5 (promoted) | | v5.4 | v6.5 |
| v4.2 | v6 (promoted) | | v5.5 | v6.6 |
| v5 | v6.1 | | v5.6 | v7 (promoted, production) |
| v5.1 | v6.2 | | | |

## Product

Oracle is a conversational agent for a site regulatory coordinator. The coordinator selects an eBinder folder and supplies the planned activation date. Oracle returns what is missing, expired or expiring soon, and inconsistent, ranked by what will block activation first. Follow-up questions can inspect evidence, explain a finding or priority, or rerun a workflow against the binder. The first profile is a US single-site interventional drug study under an IND, with a non-IND variant to exercise conditional requirements.

The binder audit is the first workflow the agent can call. `oracle audit` and chat should call the same Python entry point and use the same structured findings and ranking. The conversational layer manages binder context, asks for missing inputs, chooses workflows, and explains their results. The audit owns extraction, verification, severity, and ranking. Benchmark labels are available to evaluator and developer tools. Product workflows receive the binder and audit context.

## Starting point

| Component | State | Reference |
|---|---|---|
| Facts, v1 verifier, and generator | Shared typed facts, 38 checks, 17 deterministic synthetic binders. Exact truth replay agrees on 12 dev binders and 31 labels. | `src/oracle/documents.py`, `src/oracle/checks/`, `src/oracle/synth/` |
| Binder audit workflow | Live local Ollama on dev-04 processed 37 PDFs, found both labels, and added three signature findings. Text and JSON output. | `src/oracle/agent.py`, `src/oracle/cli.py` |
| Eval and calibration | Truth replay, ranked answer key export, and contextual Codex directory audit available. The directory smoke case found both labels at the expected severity. Two prior local whole-text auditors ran the full v1 dev cohort. The repeatable frontier, pipeline, and informed single-prompt baselines are pending. | `src/oracle/evaluate.py`, `src/oracle/calibrate.py`, [results.md](results.md) |
| Graph audit | Opt-in NetworkX verifier with versioned US IND and non-IND profiles, shared terminology, and file evidence. The CLI and the agent workflow share one entry point. | [Graph audit runbook](graph-audit.md), [v2-design.md](v2-design.md) |
| Agent architecture | Draft: chat tools, run store, provenance, presentation, model roles. | [agent-architecture.md](agent-architecture.md) |
| Web | FastAPI binder and PDF viewer with a developer truth toggle. Evaluation Runs shows ranked keys, predictions, and saved or reviewed grades. The Agent tab is a placeholder. | `src/oracle/web/AGENTS.md` |

## Parallel workstreams

Synthetic data and evaluation validity are the critical path. Prioritize those two workstreams. The others can build against frozen fixtures and contracts while the candidate dev dataset changes.

| Workstream | Start now | Handoff |
|---|---|---|
| **Synthetic data and labels** | Add a world-invariant validator and prove it catches known v1 incoherence on dev. Repair causal defects and IRB history. Review PDFs against independent labels and requirement sources. | Versioned dev candidate, validator output, computed coverage, and reviewed examples. |
| **Evaluation and developer CLI** | Add a shared evaluation runner around truth replay. Fix calibration accounting using saved pilot artifacts. Add dataset validation and coverage commands and stable JSON artifacts. | Reproducible commands, shared scorecard, and an offline regression loop. Calibrate the candidate when the dataset handoff lands. |
| **Graph verification** | Use the opt-in property graph with the qualified dev cohort. Expand requirement and evidence coverage through separately researched profiles. | Each new profile has sourced rules, declared test cases, and a reproducible replay. Compare ranked findings and evidence against the PDF pipeline before changing the default verifier. |
| **Chat and workflow integration** | Define the binder/session contract and wire the existing Agent tab to the audit workflow using a stubbed audit report in tests. Reuse the viewer for evidence links. | One conversation selects a binder, collects dates, returns ranked findings, and supports evidence follow-up and re-audit. Accuracy claims wait for a calibrated eval. |
| **Extraction diagnostics** | See [extraction.md](extraction.md) for how extraction works, each version and how to measure it. Design saved extracted facts and page/quote evidence using the dev-04 signature cases. Check quotes against source page text. | A failed finding can be traced from the check to the relevant extracted field and page. Use the calibrated baseline before changing extraction behavior. |

Keep each workstream in a separate worktree or owned file area. Give each experiment its own run directory. The dataset workstream owns regenerated PDFs and labels. Coordinate shared schema and IRB history changes with the verifier workstream before merging. Use the same data snapshot for comparisons across workstreams.

## Milestones and dependencies

### 1. Qualify the synthetic dev cases

1. **Catch incoherence.** Validate event dates as of audit, interval order, approval versus approved-version dates, consent stamps against approval, and PI transitions. The old-version pairing in dev-03 and future training in dev-07 are useful early regressions. Check the clean generated world and the result after defects and traps. Keep legitimate future milestones and expiry dates valid.
2. **Repair the causes.** Update the date-shifting and PI replacement defects with their dependent records. Resolve the shared IRB continuing-review assumption in generator and checker using the cited research. Keep pre-audit lapse, lapse before activation, expiry on activation day, and expiry after activation explicit in case coverage. See the [synthetic realism review](../research/verified/synthetic-realism-review.md).
3. **Validate labels and exposure.** Preserve byte-identical regeneration from the same inputs and require exact truth replay. Review the strongest expected findings and the clean counterexamples against the PDFs and requirement sources. Replay combined defects to confirm each is still observable. Cover all variants of the five starter families in dev, with clean, trap, IND and non-IND cases. Record uncovered checks and add them as the supported scope expands.
4. **Add realism and scale.** Pair clean text fixtures with scanned or image signatures, multi-document PDFs, long documents, mixed date formats, and benign explanatory records. Improve form fidelity and expand toward 50 dev binders once the validator and label review are stable. Generic graph-driven operators and full v2 generation depend on the representation choice. Realism and fidelity work can begin on the existing typed facts.

### 2. Earn a repeatable calibration baseline

Pin the candidate dev dataset and its intended binder list. Smoke-test the runner on a single case. Then evaluate truth replay, the end-to-end audit, an informed single-prompt baseline, and contextual directory auditors. Give each directory auditor a fresh PDF-only binder copy, the situation, dates, and the reporting rubric. Use GPT-5.6 Sol or another verified capable grader to match the priority-ordered key to predictions, with a verified quote from each matched prediction. Evaluate the remaining predictions against the binder in a separate step. Use dev-03 and dev-04 as grader regressions for fabricated and swapped matches. The agreed Opus target is roughly 75% issue recall or lower on a qualified dev cohort. Check reading failures and case quality before using that target as a difficulty signal.

Report coverage and run completion, then the five headline numbers: the blocker-weighted score, top blocker first, F1, issues found over expected, and false positives. Add latency and cost where they are measured. Severity agreement is not scored. Record the measured baseline and run identity in [results.md](results.md). Holdout is for milestone checks. Track the seen-family holdout and the exploratory unseen-family slice as separate results.

### 3. Deliver the first agent workflow end to end

Connect chat to the same audit entry point as the CLI. Bind the session to a selected binder and audit context. Ask for the activation date when it is missing. Present structured findings in verifier order, link to the supporting documents, and surface incomplete extraction. On follow-up, reuse the matching run for explanations and inspect binder evidence when needed. Refresh the run when the binder or dates change. Use a product session test that selects a binder, audits it, follows an evidence link, and reruns after a change. Exercise binder switching and incomplete extraction in separate cases.

### 4. Iterate with the harness

Add pipeline and agent variants to the runner. Score the workflow and the conversation independently so errors can be attributed to extraction, verification, tool selection, or presentation. Give development agents a saved failing case, the runbook, and one change hypothesis. Compare each candidate with the baseline on the same dev inputs and a broader regression set. Add tools or skills when a measured failure calls for them. Initial examples are OCR for unreadable scans, targeted signature inspection for the dev-04 errors, and provenance-backed verification for conflicting records. Track accuracy and runtime or cost together. Provider expansion, including Bedrock, can proceed independently when needed for an experiment.

Use the same base model and audit report to test what taxonomy and requirement lookups add to the conversation. Measure evidence selection, explanations, and handling of unknowns on a protocol-dependent requirement. [Agent eval design](agent-architecture.md#measure-what-the-ontology-adds-to-the-agent)

Backlog for this stage:

- A knowledge-cutoff note in the prompt (Haiku 5.5 was trained on data to June 2026) that points the agent at the world model and get_requirements for current rules. Candidate v3.3, prompt only.
- Web search as an auditor tool, with its own cost and a reproducibility plan, since answers would depend on the live web.
- Ambiguity: a `needs_confirmation` flag on an issue the page leaves unclear, and in chat, asking the coordinator
  instead of guessing. Not scored in evals yet.
- Persisted memory per site (site notes, sponsor rules, coordinator preferences). Off in every benchmark run: memory
  carried across binders is tuning on the test set.
- Anthropic API access for extraction. Today every extraction call is a `claude -p` process (no API key). The API
  would remove per-call process start-up, allow explicit prompt caching of the shared type list and schemas, and the
  Batch API (half price, results within hours) for benchmark reruns, though not for interactive audits.
- Issue cap: passed in by the harness, returned with `total_found` and `truncated`, raised above the largest answer
  key but kept as a cost guard (native Haiku returned 50+ issues uncapped).

## Policy questions

- Does the initial profile need the Form 1572 coordinator nuance? Today's listing check uses delegated sub-investigators. See the [verified binder structure notes](../research/verified/ebinder-structure.md).
- Confirm the default tier policy for laboratory certification and credentials lapsing before activation. The current registry supplies v1 policy. The v2 registry will record class, owner, lead time, and cited source.

## Candidate requirements

Every requirement in `definitions.py` has a check. These were removed from the ontology on 2026-12-13 rather than kept as planned, because none has a generator, a defect or, for some, a cited rule. Add one back with all three when a dataset version exercises it.

- A professional license covers each licensed task for nurses and pharmacists. Needs a cited rule for which tasks need a license.
- Delegation log entries are re-signed on the sponsor's cycle. Needs a sponsor policy field.
- The lab director's CV is on file, and the director on the CLIA or CAP certificate matches the lab. Needs a generated lab director.
- The normal ranges on file are the lab's current revision. No verified source says how to tell a newer sheet exists.

## Agent v5.6 is production; dataset v4.2 is the benchmark (2026-12-13)

v5.6 (catalog world model, batched classification, extraction v5.4 with consent components, deviation, task
credential and task log checks) scored 0.898 on the v4.2 holdout against v5.4's 0.810 and v4.2's 0.652, with more
issues found (94/106) and fewer false positives (10), and 0.932 on dev set B. From a cold extraction cache it costs
$0.151 per binder against v4.2's $0.248 and finishes sooner (results.md). Native Haiku scores 0.544 on the same
holdout. Next: the native Terra holdout baseline on v4.2, then the consent family (assent, parental permission,
translation) with cited sources.

## Agent v4.2 was production; dataset v3 was the benchmark (2026-12-13)

v4.1 (extraction variant v3 with local OCR for image-only PDFs, stricter rejections, prompt v4.1) scored 1.000 on the
v2 holdout against v4's 0.849, so dataset v2 is saturated. Dataset v3 ([benchmark-v3.md](benchmark-v3.md), `data/v3`,
dev k01-k18, holdout m01-m06) adds three issue types written generator-side only (sponsor task matrix, IP
accountability, hazmat training). The v3 holdout baselines (runs/v3-holdout-baselines):

| Arm | Score (F2) | Weighted recall | Precision | FP / binder | Cost / binder |
| --- | --- | --- | --- | --- | --- |
| Oracle v4.1 on Haiku 5.5 | 0.88 | 0.85 | 1.00 | 0.0 | not priced (cache partly warm) |
| Native Claude, Haiku 5.5 | 0.652 | 0.92 | 0.47 | 10.0 | $0.48 |
| Native Codex, Terra 6.1 (4 of 6 binders) | 0.57 | 0.69 | 0.70 | 3.0 | $0.13 |

Terra failed m01 and m03: it ran the repo Python to rasterize scans and the binder isolation guard stopped it. The
extraction cache now prices each entry, so later runs report a full extraction cost; entries written before
2026-12-13 12:00 carry no price and the dashboard shows their cost as n/a.

v4.2 (wrapped-date rejoin, sponsor task matrix and IP accountability checks, prompt v4.2) scored 0.97 on the v3
holdout (61/64, 2 false positives) against v4.1's 0.88 (0 false positives), and 0.98-0.99 on both v3 dev halves. The
user promoted it on 2026-12-13 despite the two extra false positives. Two of v3's three held-out issue types now have
checks, so only hazmat training still measures unseen types.

Hill climbing is paused: the next session reviews the improvements, the eval runbook (stale: it still describes the
old headline metrics and a Codex judge), budget, goals and the datasets before another round.


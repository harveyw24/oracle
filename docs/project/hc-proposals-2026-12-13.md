# Hill-climb proposals (dev baseline hc-dev-baseline, Haiku 5.5, d01-d18)

Baseline: v3 80/83 found, 22 FP, F1 0.864, top-blocker-first 0.875. v3.2 79/83, 20 FP, F1 0.868, 0.938.
All 22/20 FPs are check-backed (none model-only), and both arms miss nearly the same items. The verifier (v3.2) had 0 model-only issues to judge in every binder (verdicts: []), so it is idle; its small gain is session noise. So the lever is the check inputs (extraction), not model-only judgment.

## Evidence tally (v3 arm; v3.2 nearly identical)
| Class | Items |
|---|---|
| Extraction noise: pregnancy-test range FP | ~16/18 binders (overseer is on it; also see key note A) |
| Extraction noise: CTA "not executed" FP | d03, d06, d13, d14, d17 (v3 5/5, v3.2 d03,d06,d14) |
| Extraction loss (doc-type confusion): unblinding procedure filed as ip_handling_instructions -> blinding.emergency_procedure_missing FP | d06, d10 |
| Extraction loss (doc-type confusion): non-delegation "Protocol_Deviation_Log.pdf" classified delegation_log with 0 entries -> delegation.log_missing never fires (missed) | d18 |
| Agent dropped a correct check finding | d03 cv.stale (both arms), d08 blinding (both arms), d09 blinding (v3.2 only). 3 of the 3-4 misses |
| Ranking | 2 binders v3, 1 v3.2 with top blocker not first (not analysed in depth; likely agent reordering) |

## Root causes found (verified against PDFs + cached extraction + truth.json)
- CTA FP: extraction prompt / Signature.signed description says signed = handwritten mark, "/s/ name" or e-signature statement. The renderer prints a bare typed name + Date under "Signed for the institution/sponsor" (d14 institution; d03/d13/d17 sponsor). Truth says signed=True; Haiku returns signed False, signer None. d06: institution "Sydney Murphy" bare, sponsor "Electronically signed by" -> only the bare one fails.
- Unblinding FP: PDF heading "BLINDING PROCEDURE", "Method: Emergency unblinding in the IRT", filed in 13_Pharmacy/. Haiku picks ip_handling_instructions (storage None). Truth: unblinding_procedure. Check `_blinding` in checks/startup.py then sees none.
- d18: Protocol_Deviation_Log.pdf (and the "log" in the name) extracted as delegation_log with entries [] and no PI/site/protocol. `if not b.delegation_log` is False, so delegation.log_missing is suppressed and the downstream delegation checks silently run on nothing.

## Ranked proposals

### 1. Deterministic normalizers for signature and doc-type noise (code, `binder.py`/`extract.py`) -- HIGHEST
Class: extraction noise + extraction loss (agent-independent; fixes FPs/misses before the agent runs, so it lifts every arm).
Changes (all in the normalizer layer, no prompt text):
 a. Signature block normalizer: for agreement/other signature docs, if the page text has `Signed for <party>\n<Name>\nDate\n<date>` (a name line between the heading and "Date") and extraction says signed False with signer None, set signed True, signer, signed_date. Blank block (heading then "Date" immediately) stays unsigned. Also widen `Signature.signed` description to "a printed name with a date under a signature heading".
 b. Doc-type sanity: (i) title/keyword router for the doc types with distinctive vocabulary ("unblind"/"unblinding"/"emergency unblind" in title or first 400 chars -> UNBLINDING_PROCEDURE over IP handling); (ii) a `delegation_log` with zero entries and no PI/site is demoted to `other` (so `delegation.log_missing` can fire). Strengthen the DocType description for delegation_log ("log of staff and delegated duties; not deviation, temperature, training or screening logs").
Effect: removes CTA FP (5 binders), unblinding FP (d06, d10), recovers d18 miss and probably d08/d09 context (not those, they are agent drops). Est. -7 FP, +1 found; recall unchanged elsewhere. Cost 0. Cache: if the normalizer runs post-extraction on cached facts there is no re-extraction; only the doc-type router edits `extract.py` post-processing (also post-cache) so no cache invalidation if kept outside the prompt/schema hash. If the Signature description changes, the cache key changes (~$1.4 to refresh 18 binders) -- avoid by keeping it in the normalizer.
Overfitting: low; rules are about printed conventions, each tied to a generator rendering and a real-world form. Add traps: blank signature block, "Signed for" with only "Date" -> must remain unsigned; a pharmacy IP-handling doc that mentions "blinded" -> stays ip_handling. Size: ~80 lines + tests (S, half a day).
Verify with truth replay: extraction vs truth.json diff for agreement and unblinding docs across all dev binders.

### 2. Reinstate-or-justify: code keeps every run_checks finding unless explicitly rejected with evidence (workflow structure, `harness.present`/answer schema) 
Class: agent dropping a correct check finding (d03 cv.stale x2 arms, d08 blinding x2 arms, d09 blinding v3.2): 5 of the misses across both arms, i.e. all non-extraction misses. The prompt itself pushes this: the v3 principle "An unsigned or older CV ... not defects unless a rule says so" collides with check `cv.stale`, which IS a rule; d03's final steps were `get_requirements cv` / `inspect_entity` and no review_issues.
Change: (a) answer schema gets `rejected_checks: [{check, subject, reason, citation(path,page,quote)}]`; code appends every current `checks_at_end` finding that is neither in `findings` nor in `rejected_checks` with a located quote, keeping engine order and tier; rejections that cite the page are accepted only if the quote verifies AND a correct_fact was applied for that document or the finding is an absence with search_documents hit (log in `dropped`/`reinstated`). (b) Remove/qualify the CV sentence in `auditor-v3` copy (`auditor-v4.md`): "an older CV is a defect only when the sponsor window check fires".
Effect: recall +3 to +5 of 83 (80->83/83 on v3 if extraction fixed), FP risk: reinstated findings that are genuinely extraction noise return, but those are what proposal 1 and 3 attack; net with 1 is positive. Latency/cost: none. Overfitting: low (principle: checks decide). Size: ~60 lines + test (S).
Also cap: answer limit 10 issues currently drops silently; make code truncate by engine rank, not model order (d06 returns exactly 10).

### 3. Show the evidence for the fact behind each check finding, selected by finding type (tool design, `run_checks`/`inspect_finding`)
Class: extraction noise that the agent fails to notice (CTA 5 binders, blinding 2, pregnancy test ~16). v3 agents in these sessions accepted the finding without opening the page in most cases (d06 3 turns total; d01 25 turns but still reported). v3.1 failed because it showed the page row only for fact-backed findings, not absence findings, and it pasted rows into review_issues rather than triage.
Change: new tool `inspect_finding(rank)` (replaces nothing; add to V4 toolset) returning, by finding kind, deterministic context: for signature/execution findings the signature-block text lines of the cited document next to the extracted Signature; for absence findings (`*_missing`) the top-3 documents whose text or filename matches the requirement's keywords (from definitions.py `Chip`/title terms, e.g. "unblind", "delegation") plus their extracted doc_type, ("filed as ip_handling_instructions, text contains 'Emergency unblinding'"); for list/coverage findings (ranges omit test X) the page lines containing X in each candidate lab doc. The prompt triage skill changes to "call inspect_finding on each finding before accepting"; the agent then calls `correct_fact`/new `reclassify_document(path, doc_type, quote)` (verified quote, same mechanism as correct_fact, checks rerun).
Effect: converts silent noise into correctable findings: expected -5 to -10 FP when proposal 1 does not cover the case (e.g. d14-style variants, new doc-type confusions), at +1 to +2 turns/binder (~+$0.003). Overfitting: medium-low, it is a generic evidence tool; avoid binder strings. Size: M (200 lines, tool + reclassify + tests).
Dependency: `reclassify_document` needs Document re-validation to the new schema (facts empty). For doc-type confusion it can only set type if fields can be extracted; safer variant: reclassification triggers a targeted re-extraction call of that single document with the doc-type forced (one cheap call).

### 4. Test-name canonicalization and coverage-by-any-lab for lab.normal_ranges_incomplete (rule normalizer) -- overseer is investigating
In d01 the pregnancy test is covered by a POC lab (`Urine pregnancy test` ranges at the POC lab) but the protocol "Pregnancy test (WOCBP)" is attributed to the local lab. Suggested: alias table (pregnancy / hCG / WOCBP / urine pregnancy -> `pregnancy_test`), and a protocol test counts as covered when any lab named for that protocol has ranges for it. I list it only to complete the picture; avoid duplicating the overseer's work.

### 5. Idle verifier: rebuild v3.2's verifier to review check findings, not model-only issues (lower priority)
v3.2 changed nothing (verdicts [] in all sessions); its -2 FP and the F1 difference are session variance. If proposal 3 is not built, repoint `verifier-v1` at check findings that have `inspect_finding`-style context (signature block, doc-type) and let it return `suspect_fact` verdicts; but this is an LLM call per binder for what proposal 1+3 settle in code. Size M, benefit unproven; defer.

## Bundle for v4 (different classes, separate attribution)
- Proposal 1 (normalizers; extraction noise/loss, not an agent version change, ships to all arms. Measure by replaying checks on truth vs. extraction first, then in the run).
- Proposal 2 (reinstate; agent-drop class; attribution: `reinstated` list in session.json).
- Proposal 3 (inspect_finding; noise the normalizer does not catch; attribution: tool calls + `corrections`/`reclassifications`).
Run arms: v3, v3+1 (v3 with normalizers only, to separate), v4 = 1+2+3. Because proposal 1 changes the baseline for everyone, re-baseline v3 after it (cheap: $0.01/session, cached extraction). Cohort: all 18 dev, Haiku.
Estimate: 18 binders x 2 arms x $0.01 + judge 36 x $0.02 = ~$1.1.

## Web research (4-search cap; 2 used)
- PRIME: logs each check and blocks conclusions the logged results do not support; supports "code enforces which findings survive" (proposals 2, 3): https://arxiv.org/pdf/2610.22426
- EAIR: auditor with a structured report contract had citations resolve for 80/81 findings vs 42/87 free text; supports the structured `rejected_checks` + citation contract: https://arxiv.org/pdf/2610.14800
- Code-as-Auditor: per-checklist-item factual and counterfactual questions over case evidence: https://arxiv.org/pdf/2609.19199
- ProPaRAG: per control assessment with evidence retrieval + structured reasoning are both needed in ablations (supports the keyword-candidate retrieval for absence findings): https://arxiv.org/pdf/2605.07515
- Anthropic, writing tools for agents (tool descriptions say when to use and what is not returned; few non-overlapping tools; actionable errors): https://anthropic.com/engineering/writing-tools-for-agents
Applied to tool design: give `inspect_finding` a description saying when to call it (before accepting any finding) and what it does not return; keep `get_facts`/`inspect_entity` unchanged to avoid overlap, and make errors say the expected doc types.

## Eval-harness / dataset / key problems
A. `lab.normal_ranges_incomplete` for the pregnancy test fires in ~16/18 binders with no key entry. Is "Pregnancy test (WOCBP)" in the protocol Schedule-of-Assessments table (longform.py:155) being extracted into local_lab_tests while the world has it at a POC lab or none? Generator/extraction ambiguity; the key lacks it. In d01 a POC lab has ranges for "Urine pregnancy test".
B. Judge labels every unmatched issue `false_positive` with reason "Not reviewed: no answer-key match." There is no valid_unlabeled path for check-backed issues, so FP counts mix key gaps and noise. Add a deterministic split: check-backed unmatched issues whose check fires on truth documents = key gap; whose check does not fire on truth = extraction noise. Report both.
C. Unblinding doc in the generator is headed "BLINDING PROCEDURE" with method "Emergency unblinding in the IRT": a plausible real title, but combined with folder 13_Pharmacy it is ambiguous. Keep (realistic) but note extraction needs a rule; do not reword to help the model.
D. d10 and d06 expected no blinding finding yet the check fires: key correct, extraction noise.
E. summary.json's `wall_seconds_this_invocation` and the resumed run mean v3 sessions at cost 0.08-0.12 (v3 arm) vs 0.004-0.014 (v3.2 arm) on the same binders (d18 0.098 vs 0.0039; d03 0.1255 vs 0.0139): the v3 arm's cost_usd appears to include extraction (the cache-hit cost accounting commit 1884300) while v3.2 does not. Compare costs only after fixing; do not read "v3.2 is 10x cheaper".
F. 10-issue cap and tier ordering: d06 has exactly 10 findings; any further finding would be truncated in model order.
G. The v3 prompt line "older CV ... not defects unless a rule says so" conflicts with the cv.stale rule and the sponsor currency requirement in the dev key (d03), a prompt/key inconsistency rather than agent error.

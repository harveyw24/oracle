# Prompting design note (agent v3)

Sources read on 2026-12-12: Anthropic's [prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices), the per-model pages for [Haiku 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5), [Sonnet 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-5) and [Opus 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5), and [Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools).

## What the guidance says that applies here

- **Give a role and the context behind instructions.** The guide's example: "NEVER use ellipses" works worse than explaining why. Claude generalizes from the reason. This is the case for principles over rules: one principle with a reason ("content outranks labels") covers cases that no rule listed.
- **Structure with XML tags** when a prompt mixes context, instructions and reference material. The v3 prompt uses `<situation>`, `<role>`, `<tasks>`, `<principles>`, `<skills>` and `<answer>`, and the world model follows as reference text.
- **Soften aggressive language.** Recent models follow the system prompt closely, and "CRITICAL: You MUST" causes over-triggering. Write "Use this tool when…" instead.
- **Tool descriptions matter most for tool performance.** Each should say what the tool does, when to use it and when not, what each parameter means, and what it does not return, in at least 3 to 4 sentences. Return only high-signal fields. Ask for evidence or a short explanation, not for reasoning, since a parameter asking for step-by-step reasoning can trigger a `reasoning_extraction` refusal.
- **Ground answers.** "Investigate before answering" and quote the source. Here each model-only issue must carry a verbatim quote, and code checks the quote.
- **Self-correction as a separate step.** Chaining draft, then review against criteria, then refine, is the guide's main reason to split calls. It lets us log and evaluate the review.
- **Skills.** Anthropic skills disclose instructions progressively. The Claude CLI arm runs with `--tools ""`, settings disabled and slash commands off, so real skills cannot load. In v3, "skills" are named workflows inside the prompt: triage, correct an extraction, guided review, verify the draft and cite evidence. If the prompt grows, move each skill body behind a tool (`get_skill(name)`) and keep only a one-line index in the prompt.

## Weaker versus stronger models

| | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---|---|---|
| Default effort | medium; low skips searches, checks and verification in long agent prompts | high for knowledge work, medium for well-specified tool use | medium matches older Opus at high |
| Long system prompts | Stops early more often with a long prompt at low effort. Add "keep working until done" or raise effort | Fine. At low or medium effort it may check in before finishing | Fine. Prompt the stops you want and those you do not |
| Structured output with tools | With thinking off plus a JSON schema it can skip a needed tool call. Keep adaptive thinking, or say the JSON is for the final answer only | Without thinking it may answer reasoning tasks too fast. "Think the problem through before you answer" helps | Thinking always on; remove instructions that stood in for thinking |
| Explicit steps | Benefits from an explicit order of work and a checklist | Follows principles well; steps can be shorter | Over-explores if told "if in doubt, use tool X". Use targeted rules, lower effort |
| Verification | Often skips self-checks at low effort, so a tool that forces the check (review_issues) or a separate pass helps most | Checks its work by default above low effort | Strong reviewer; good verifier for weaker auditors |

Consequences for per-step routing later:

1. **Extraction** stays a fixed, schema-bound call. Any model works. Haiku is enough except for long protocol requirement lists (see learnings).
2. **The auditor loop on Haiku** gets the explicit skill order and the checklist, the forced review_issues step, and code-side guards (quote check, severity from `CHECKS`, issue cap). On Sonnet or Opus the same prompt works. The checklist can shrink to principles, and the review step can become optional.
3. **The verifier** should be a different context and ideally a stronger model, so that it does not share the proposer's blind spots. It sees only the issues, the check findings and the cited pages (`prompts/verifier-v1.md`). It costs one call per binder and only runs when model-only issues exist.
4. **Keep the system prompt and tool list fixed within a session** for caching. Changing effort mid-session invalidates the cache on these models.

## Rules we keep few

The prompt has six principles. Each names a family of false positives, and specific cases appear only as examples of a principle. Examples are chosen from the most common observed false positives, never from one binder:

| Principle | Common observed cases it covers |
|---|---|
| The checks decide; you check their inputs | inventing a severity; dropping a check finding without contrary evidence |
| Suspect the extraction first | required-equipment lists, dates misread; a false and a missed finding from one misread |
| Content outranks labels | a "draft" or "revised" file name taken as the record's status |
| Requirements are conditional | licenses for staff, 1572 items in non-IND studies, training for people not delegated |
| Conventions are not defects | typed signatures, name variants, superseded copies, unsigned or older CVs |
| One problem, one issue | a "continuing review due" item repeating the IRB expiry check |

// Short "what this is and why" notes for each input to the agent. Shown in the trace deep dive and the Architecture view.

const AGENT_EXPLAINERS = {
  system_prompt: {
    title: "System prompt",
    what: "The standing instructions the model reads before the user's message: who it is, what to do, which principles to follow, and how to answer.",
    why: "It is the one place we state the job. Splitting it into named blocks lets us change one idea at a time and see what that change did to the score.",
  },
  situation: {
    title: "Situation",
    what: "Why the audit matters and who reads the answer.",
    why: "Stating the cost of a false alarm next to the cost of a miss makes the model weigh precision and recall the way the coordinator does.",
  },
  role: {
    title: "Role",
    what: "Defines the model as a reviewer working beside a deterministic rule engine.",
    why: "The engine owns severity, dates and ranking. Naming that boundary keeps the model on the part code cannot do: checking extracted facts against the pages and judging gaps no rule covers.",
  },
  tasks: {
    title: "Tasks",
    what: "The four-step order of work: run checks, correct misreads, walk the guided review, verify and answer.",
    why: "A short order of work helps weaker models finish the loop instead of stopping after the first tool call.",
  },
  principles: {
    title: "Principles",
    what: "Six reviewer principles, each with the reason behind it and a few examples.",
    why: "One principle with a reason covers many cases a rule list would miss. Each principle names a family of false positives seen in earlier runs.",
  },
  skills: {
    title: "Skills",
    what: "Named workflows written into the prompt: triage, correct an extraction, guided review, verify the draft, cite evidence.",
    why: "The CLI arm cannot load real skills, so each skill is a short procedure over the tools. If the prompt grows, each body can move behind a tool and leave a one-line index.",
  },
  answer: {
    title: "Answer format",
    what: "What each issue must contain and how citations work.",
    why: "A fixed shape lets code check the quotes, set severity from the check catalogue and drop uncited model-only issues.",
  },
  instructions: {
    title: "Instructions",
    what: "The whole prompt of an early version, written as a numbered list without named blocks.",
    why: "Kept so older runs stay readable. Later versions replaced it with the named blocks above.",
  },
  task: {
    title: "Task",
    what: "What the second reviewer must return for each proposed issue.",
    why: "The verifier works in a fresh context, so it does not share the proposing session's blind spots.",
  },
  world_model: {
    title: "World model (ontology in context)",
    what: "The ontology rendered as plain text: entities and relations, role slots, dated events, task codes, and every requirement the checks can raise, each with its rule id.",
    why: "The model reads findings that name rule ids and facts about people, versions and dates. The world model gives those terms one shared meaning, so it can tell which requirement applies to which role and study.",
  },
  tools: {
    title: "Tool definitions",
    what: "Each tool the model may call: a name, a description of when to use it, and a parameter schema.",
    why: "Tools are how the model reaches the binder. They are narrow and typed, and none takes free-form queries over the filesystem. The description is the model's only guide to when to call one.",
  },
  user_message: {
    title: "User message",
    what: "The request: today's date, the planned activation date and the coordinator's question.",
    why: "The two dates anchor every expiry and lead-time comparison, so the model never has to guess them.",
  },
  answer_schema: {
    title: "Answer schema",
    what: "The JSON schema the final answer must satisfy.",
    why: "A typed answer lets code, not the model, check citations and fix severities.",
  },
  steps: {
    title: "Tool calls",
    what: "Every tool call in order, with its arguments and what came back.",
    why: "This is the evidence for how the answer was reached: what the model looked at, what it doubted and what it fixed. Saved results are cut at 2,000 characters.",
  },
  verification: {
    title: "Verification",
    what: "The checks on the draft before it ships: the review_issues tool, any corrections the model made with a verified quote, code that drops uncited issues, and in some versions a separate verifier call.",
    why: "Models draft too confidently. A review step that runs in code, or in a fresh context, catches repeats of a check finding and issues with no quote behind them.",
  },
  output: {
    title: "Final output",
    what: "The ranked issues the coordinator sees, after code has set severities and attached page evidence.",
    why: "Severity and order come from the checks. The model contributes the explanation and the few issues no rule covers.",
  },
  usage: {
    title: "Tokens, cost and latency",
    what: "Totals for the whole session as the model provider reported them.",
    why: "A cheaper model is only better if recall holds. Runs saved before per-call logging show session totals only. Newer runs also list tokens and latency for every model call.",
  },
  models: {
    title: "Models",
    what: "Three roles can use different models: extraction reads documents, the auditor runs the loop, and the verifier reviews model-only issues.",
    why: "Extraction is high volume and schema-bound, so a small model is enough. The loop needs tool use and judgment. The verifier benefits from a different context and ideally a stronger model. In an evaluation, an arm sets one model for the auditor.",
  },
  grading: {
    title: "Grading data",
    what: "The answer key and the judge's matches for this binder.",
    why: "It scores the output after the fact. The model never saw it, and it is not part of any input shown above.",
  },
};

function explainer(id, version = null) {
  const note = AGENT_EXPLAINERS[id];
  if (!note) return null;
  return h("details", { class: "ag-explain" },
    h("summary", {}, "What this is and why"),
    h("div", { class: "ag-explain-body" },
      h("p", {}, h("strong", {}, "What. "), note.what),
      h("p", {}, h("strong", {}, "Why. "), note.why),
      h("a", { href: `#/agent/architecture/${version ?? ""}/${id}` }, "See it in the Architecture view")));
}

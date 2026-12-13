// Traces: how any answer was produced, from an evaluation run or a live chat. A browser of saved sessions, then one
// session's metadata, model inputs, every model call with its reasoning, text, tool calls and raw output, and the answer.
// Data: /api/agent/runs, /api/agent/runs/{run}/models/{model}/binders/{case}/trace.

const agentApi = {
  runs: () => fetchJson("/api/agent/runs", true),
  trace: (run, model, binder) => fetchJson(
    `/api/agent/runs/${encodeURIComponent(run)}/models/${encodeURIComponent(model)}/binders/${encodeURIComponent(binder)}/trace`, true),
};

const PREVIEW = 900;

function traceHash(run, model, binder) {
  return `#/trace/${[run, model, binder].map(encodeURIComponent).join("/")}`;
}

function routeParts() {
  return location.hash.split("/").slice(2).map(decodeHashPart);
}

function money(value) {
  if (value == null) return null;
  return value === 0 ? "$0" : `$${value.toFixed(value < 0.1 ? 3 : 2)}`;
}

const seconds = (value) => (value == null ? null : value >= 100 ? `${Math.round(value)}s` : `${value.toFixed(1)}s`);
const count = (n) => (n == null ? null : n >= 10000 ? `${(n / 1000).toFixed(0)}k` : n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n));

function inlineMarkup(text) {
  return text.split(/(\*\*.+?\*\*|`[^`]+`)/).map((part) => part.startsWith("**") && part.endsWith("**") ? h("strong", {}, part.slice(2, -2))
    : part.startsWith("`") && part.endsWith("`") && part.length > 1 ? h("code", {}, part.slice(1, -1)) : part);
}

function prose(text) {
  const blocks = [];
  for (const line of text.split("\n")) {
    const item = /^\s*(?:[-*]|\d+\.)\s+(.*)/.exec(line);
    const heading = /^#{1,4}\s+(.*)/.exec(line);
    const last = blocks.at(-1);
    if (!line.trim()) blocks.push({ kind: "gap" });
    else if (heading) blocks.push({ kind: "heading", text: heading[1] });
    else if (item) last?.kind === "list" ? last.items.push(item[1]) : blocks.push({ kind: "list", items: [item[1]] });
    else if (last?.kind === "list") last.items[last.items.length - 1] += ` ${line.trim()}`;
    else last?.kind === "text" ? last.lines.push(line) : blocks.push({ kind: "text", lines: [line] });
  }
  return h("div", { class: "prose" }, blocks.map((b) => b.kind === "list" ? h("ul", {}, b.items.map((i) => h("li", {}, inlineMarkup(i))))
    : b.kind === "heading" ? h("h4", {}, inlineMarkup(b.text))
      : b.kind === "text" ? h("p", {}, inlineMarkup(b.lines.join(" "))) : null));
}

function expandable(text, cls = "code") {
  const long = text.length > PREVIEW;
  const pre = h("pre", { class: cls }, long ? `${text.slice(0, PREVIEW)}…` : text);
  if (!long) return pre;
  const button = h("button", { type: "button", class: "btn-sm btn-ghost" }, `Show all ${text.length.toLocaleString()} characters`);
  button.addEventListener("click", () => {
    const open = button.dataset.open !== "1";
    button.dataset.open = open ? "1" : "0";
    pre.textContent = open ? text : `${text.slice(0, PREVIEW)}…`;
    button.textContent = open ? "Collapse" : `Show all ${text.length.toLocaleString()} characters`;
  });
  return h("div", {}, pre, button);
}

function docLink(binder, path, page = null) {
  return h("a", { class: "doc-chip", href: binderHash(binder, path.replace(/^\.\//, ""), page), title: path, onclick: (e) => e.stopPropagation() },
    h("span", { class: "file-icon file-icon-pdf", "aria-hidden": "true" }), page ? `${basename(path)} p.${page}` : basename(path));
}

function severityBadge(severity) {
  const tier = { blocker: "P0", critical: "P1", important: "P2", warning: "P3" }[severity];
  return tier ? h("span", { class: `tier tier-${tier}`, title: humanize(severity) }, tier) : h("span", { class: "badge" }, humanize(severity ?? "unknown"));
}

function issueRow(issue, index, binder, verdict = null) {
  return h("li", { class: "issue" },
    h("div", { class: "issue-top" }, h("span", { class: "issue-rank" }, index + 1), severityBadge(issue.severity), h("strong", { class: "issue-title" }, issue.title), verdict),
    issue.description ? h("p", { class: "issue-desc" }, issue.description) : null,
    (issue.documents ?? []).length ? h("div", { class: "key-docs" }, issue.documents.map((path) => docLink(binder, path))) : null,
    (issue.evidence ?? []).map((cite) => h("blockquote", { class: "quote" }, `“${cite.quote}”`, docLink(binder, cite.path, cite.page))));
}

function armTitle(trace) {
  return trace.kind === "native" ? trace.identity.label : `Agent ${trace.version.name ?? "?"}`;
}

function factLine(trace) {
  const usage = trace.usage;
  const tokensIn = usage.models.reduce((n, m) => n + (m.input ?? 0) + (m.cache_read ?? 0) + (m.cache_write ?? 0), 0);
  const tokensOut = usage.models.reduce((n, m) => n + (m.output ?? 0), 0);
  const extraction = trace.extraction_model
    ? `${trace.extraction_model}${usage.extraction_cost_usd != null ? ` (${money(usage.extraction_cost_usd)})` : ""}` : null;
  const facts = [
    [trace.auditor_model ?? trace.model, null],
    [seconds(usage.wall_seconds), "wall clock"],
    [money(usage.session_cost_usd) ?? "not metered", usage.session_cost_usd == null ? null : "cost"],
    [tokensIn || tokensOut ? `${count(tokensIn)} → ${count(tokensOut)}` : null, "tokens"],
    [usage.calls.length || usage.num_turns, "model calls"],
    [trace.steps.length, "tool calls"],
    [extraction, "extraction"],
  ].filter(([value]) => value != null && value !== "");
  return h("p", { class: "tr-facts" }, facts.map(([value, label]) => h("span", {}, h("strong", {}, value), label ? ` ${label}` : null)));
}

function openReader(title, note, body) {
  const dialog = h("dialog", { class: "ev-dialog tr-reader-dialog", onclose: () => dialog.remove() });
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  dialog.append(
    h("header", { class: "ev-dialog-head" }, h("div", {}, h("h2", {}, title), note ? h("p", { class: "muted small" }, note) : null),
      h("button", { type: "button", class: "btn", onclick: () => dialog.close() }, "Close")),
    h("div", { class: "ev-dialog-body" }, body));
  document.body.append(dialog);
  dialog.showModal();
}

function toolDoc(tool) {
  const props = Object.entries(tool.parameters?.properties ?? {});
  const required = new Set(tool.parameters?.required ?? []);
  return h("section", { class: "tr-tool" },
    h("div", { class: "mono tool-name" }, tool.name),
    h("p", { class: "tr-tool-desc" }, tool.description),
    props.length ? h("table", { class: "tr-params" }, h("tbody", {}, props.map(([name, schema]) => h("tr", {},
      h("td", { class: "mono" }, name, required.has(name) ? null : h("span", { class: "muted" }, "?")),
      h("td", { class: "mono muted" }, schema.type ?? (schema.anyOf ? schema.anyOf.map((s) => s.type).join(" | ") : "any")),
      h("td", { class: "muted" }, schema.description ?? "")))))
      : h("p", { class: "muted small" }, "No arguments."));
}

function toolsTab(tools) {
  let json = false;
  const body = h("div", {});
  const toggle = h("div", { class: "segmented seg-sm" });
  const paint = () => {
    toggle.replaceChildren(h("button", { type: "button", class: json ? null : "active", onclick: () => { json = false; paint(); } }, "Readable"),
      h("button", { type: "button", class: json ? "active" : null, onclick: () => { json = true; paint(); } }, "JSON"));
    body.replaceChildren(json ? h("pre", { class: "code" }, JSON.stringify(tools, null, 2)) : h("div", { class: "tr-tools" }, tools.map(toolDoc)));
  };
  paint();
  return h("div", { class: "tr-tab-stack" }, h("div", { class: "tr-fold-bar" }, toggle), body);
}

function skillsTab(skills) {
  if (!skills.length) return h("p", { class: "muted" }, "No skills in this prompt.");
  return h("div", { class: "tr-skills" }, skills.map((skill) => h("button", {
    type: "button", class: "tr-skill",
    onclick: () => openReader(skill.title, `Skill · ${skill.text.length.toLocaleString()} characters`, h("div", { class: "tr-reader" }, prose(skill.text))),
  }, h("strong", {}, skill.title), h("span", { class: "tr-skill-text" }, skill.text), h("span", { class: "tr-skill-open small" }, "Read in full →"))));
}

function corePrompt(sections) {
  let raw = false;
  const body = h("div", {});
  const toggle = h("div", { class: "segmented seg-sm" });
  const paint = () => {
    toggle.replaceChildren(h("button", { type: "button", class: raw ? null : "active", onclick: () => { raw = false; paint(); } }, "Formatted"),
      h("button", { type: "button", class: raw ? "active" : null, onclick: () => { raw = true; paint(); } }, "Raw"));
    body.replaceChildren(...sections.map((s) => h("section", { class: "tr-prompt-section" }, h("h4", {}, s.title), raw ? h("pre", { class: "code" }, s.text) : prose(s.text))));
  };
  paint();
  return h("div", { class: "tr-tab-stack" }, h("div", { class: "tr-fold-bar" }, toggle), body);
}

function inputTabs(trace) {
  const schema = trace.answer_schema ? h("pre", { class: "code" }, JSON.stringify(trace.answer_schema, null, 2)) : h("p", { class: "muted" }, "Not saved.");
  const user = h("div", { class: "bubble user" }, prose(trace.user_message ?? "Not saved."));
  if (trace.kind === "native") return [
    ["user", "User message", user],
    ["tools", "Built-in tools", h("div", { class: "tr-tab-stack" }, h("p", { class: "notice" }, trace.absent.system_prompt, " ", trace.absent.tools),
      h("div", { class: "chip-row" }, trace.builtin_tools.map((t) => h("span", { class: "badge mono" }, t))))],
    ["schema", "Answer schema", schema],
  ];
  const prompt = trace.system_prompt;
  const world = prompt.world_model;
  return [
    ["prompt", "Core prompt", prompt.prompt?.length ? corePrompt(prompt.prompt) : h("p", { class: "muted" }, "Not saved.")],
    ["context", world ? "World model" : "Context", world
      ? h("div", { class: "tr-tab-stack" }, h("p", { class: "muted small" }, `Inserted after the core prompt: the rendered ontology, ${world.length.toLocaleString()} characters.`), h("pre", { class: "code" }, world))
      : h("p", { class: "muted" }, "No world model. The agent sees only the core prompt and what its tools return.")],
    ["skills", `Skills (${prompt.skills?.length ?? 0})`, skillsTab(prompt.skills ?? [])],
    ["tools", `Tools (${trace.tools.length})`, toolsTab(trace.tools)],
    ["user", "User message", user],
    ["schema", "Answer schema", schema],
  ];
}

function inputsCard(trace) {
  const tabs = inputTabs(trace);
  let current = tabs[0][0];
  const bar = h("div", { class: "segmented", role: "tablist" });
  const body = h("div", { class: "tr-tab-body" });
  const paint = () => {
    bar.replaceChildren(...tabs.map(([id, label]) => h("button", { type: "button", role: "tab", class: id === current ? "active" : null, onclick: () => { current = id; paint(); } }, label)));
    body.replaceChildren(tabs.find(([id]) => id === current)[2]);
  };
  paint();
  const total = trace.system_prompt?.text?.length;
  return h("section", { class: "card card-pad tr-section" },
    h("div", { class: "card-head" }, h("h2", {}, "Model inputs"),
      h("p", {}, total ? `Everything the model was given before its first call. The system prompt is ${total.toLocaleString()} characters: the core prompt with the world model and skills inserted.` : "Everything the model was given before its first call.")),
    bar, body);
}

function rawView(value) {
  if (value == null) return h("p", { class: "muted small" }, "Not saved. Sessions record the raw answer from 13 December 2026 on.");
  return expandable(typeof value === "string" ? value : JSON.stringify(value, null, 2));
}

function resultView(step) {
  const result = step.result;
  if (!result) return h("p", { class: "muted small" }, step.exit_code === undefined ? "No result saved." : `Output not saved. Exit code ${step.exit_code}.`);
  if (result.kind === "findings") return h("ul", { class: "tool-findings" }, result.findings.map((row) => h("li", {}, h("span", { class: `tier tier-${row.priority}` }, row.priority), h("span", { class: "mono small" }, row.check), h("span", { class: "small" }, row.message))));
  if (result.kind === "pdf") return h("div", {}, expandable(result.text), h("p", { class: "muted small" }, "The PDF was attached to the model. Only this header was saved."));
  if (result.kind === "json") return expandable(JSON.stringify(result.value, null, 2));
  return expandable(result.text ?? "");
}

function toolStep(step) {
  const args = step.input && Object.keys(step.input).length ? JSON.stringify(step.input, null, 2) : null;
  return h("details", { class: "tool-step" },
    h("summary", {}, h("span", { class: "tool-icon", "aria-hidden": "true" }), h("span", { class: "mono tool-name" }, step.tool.replace(/^mcp__\w+__/, "")),
      h("span", { class: "tool-summary mono", title: step.summary }, step.summary), step.latency_s != null ? h("span", { class: "muted small" }, seconds(step.latency_s)) : null),
    h("div", { class: "tool-step-body" }, args ? h("div", {}, h("div", { class: "field-label" }, "Input"), expandable(args)) : null,
      h("div", {}, h("div", { class: "field-label" }, "Result"), resultView(step))));
}

function callStep(call, steps, number, last) {
  const context = (call.input ?? 0) + (call.cache_read ?? 0) + (call.cache_write ?? 0);
  const quiet = !call.text && !call.thinking && !steps.length && !call.structured;
  return h("li", { class: "tr-step" },
    h("div", { class: "tr-step-head" }, h("span", { class: "tr-step-n" }, number), h("strong", {}, quiet && last ? "Final answer" : `Model call ${number}`),
      h("span", { class: "muted small" }, [seconds(call.latency_s), context ? `${count(context)} tokens in` : null, call.output != null ? `${count(call.output)} out` : null].filter(Boolean).join(" · "))),
    h("div", { class: "tr-step-body" },
      call.thinking ? h("details", { class: "thinking" }, h("summary", {}, "Reasoning"), prose(call.thinking)) : null,
      call.text ? h("div", { class: "bubble assistant" }, prose(call.text)) : null,
      steps.map(toolStep),
      call.structured ? h("details", { class: "tool-step" }, h("summary", {}, h("span", { class: "tool-icon", "aria-hidden": "true" }),
        h("span", { class: "mono tool-name" }, "StructuredOutput"), h("span", { class: "tool-summary" }, "the answer, exactly as the model returned it")),
        h("div", { class: "tool-step-body" }, rawView(call.structured))) : null,
      quiet ? h("p", { class: "muted small" }, last ? "Wrote the structured answer shown below. This session predates saving it per call." : "No text or tool calls saved.") : null));
}

function trajectory(trace) {
  const calls = trace.usage.calls;
  const byCall = new Map();
  for (const step of trace.steps) {
    if (step.model_call == null) continue;
    if (!byCall.has(step.model_call)) byCall.set(step.model_call, []);
    byCall.get(step.model_call).push(step);
  }
  const loose = trace.steps.filter((step) => step.model_call == null);
  const saved = calls.some((c) => c.text || c.thinking);
  return h("section", { class: "card card-pad tr-section" },
    h("div", { class: "card-head" }, h("h2", {}, "Trajectory"),
      h("p", {}, calls.length ? `${calls.length} model calls, ${trace.steps.length} tool calls` : `${trace.steps.length} steps`)),
    calls.length && !saved ? h("p", { class: "notice small" }, "This session predates reasoning and text logging, so each call shows only the tools it asked for.") : null,
    calls.length ? h("ol", { class: "tr-steps" }, calls.map((call, i) => callStep(call, byCall.get(call.index) ?? [], i + 1, i === calls.length - 1)))
      : h("div", { class: "tr-flat" }, trace.steps.map(toolStep)),
    calls.length && loose.length ? h("div", { class: "tr-flat" }, loose.map(toolStep)) : null);
}

function verificationCard(trace) {
  const check = trace.verification;
  if (!check) return null;
  const dropped = check.dropped ?? [];
  const pass = check.pass;
  if (!trace.corrections.length && !dropped.length && !pass) return null;
  return h("section", { class: "card card-pad tr-section" },
    h("div", { class: "card-head" }, h("h2", {}, "Corrections and verification"), h("p", {}, `Verification: ${check.mode}`)),
    trace.corrections.length ? h("ul", { class: "plain-list" }, trace.corrections.map((row) => h("li", {},
      h("strong", {}, `${basename(row.path)} · ${row.field}`),
      h("span", { class: "mono small" }, ` ${JSON.stringify(row.old) ?? "Previous value unavailable"} → ${JSON.stringify(row.new) ?? "New value unavailable"}`),
      row.quote ? h("blockquote", { class: "quote" }, `“${row.quote}”`) : null))) : null,
    dropped.length ? h("div", {}, h("h3", {}, "Dropped by code"), h("ul", { class: "plain-list" }, dropped.map((row) => h("li", {}, h("strong", {}, row.title), h("div", { class: "muted small" }, row.reason))))) : null,
    pass ? h("details", { class: "tr-fold" }, h("summary", {}, h("strong", {}, "Verifier pass"), h("span", { class: "muted small" }, `${pass.verdicts.length} verdicts · ${pass.dropped.length} dropped`)),
      h("div", { class: "tr-fold-body" }, expandable(JSON.stringify(pass, null, 2)))) : null);
}

function answerCard(trace) {
  const issues = trace.output.findings ?? [];
  let raw = false;
  const body = h("div", { class: "tr-tab-stack" });
  const toggle = h("div", { class: "segmented seg-sm" });
  const paint = () => {
    toggle.replaceChildren(h("button", { type: "button", class: raw ? null : "active", onclick: () => { raw = false; paint(); } }, "Parsed"),
      h("button", { type: "button", class: raw ? "active" : null, onclick: () => { raw = true; paint(); } }, "Raw model output"));
    body.replaceChildren(...(raw ? [rawView(trace.output.raw)] : [
      trace.reply ? h("div", { class: "bubble assistant" }, prose(trace.reply)) : null,
      issues.length ? h("ol", { class: "issue-list" }, issues.map((issue, i) => issueRow(issue, i, trace.binder))) : h("p", { class: "muted" }, "No issues returned."),
    ].filter(Boolean)));
  };
  paint();
  return h("section", { class: "card card-pad tr-section" },
    h("div", { class: "card-head tr-answer-head" }, h("div", {}, h("h2", {}, "Final answer"),
      h("p", {}, `${issues.length} issue${issues.length === 1 ? "" : "s"} after code checks, most urgent first`)), toggle),
    trace.output.error ? h("p", { class: "notice notice-warn" }, `The session ended with an error: ${trace.output.error}`) : null,
    body);
}

function traceView(trace) {
  const graded = trace.gradable ? runHash(trace.run, trace.model, trace.case) : null;
  return h("div", { class: "page-inner tr" },
    h("a", { href: "#/trace", class: "eyebrow" }, "← All traces"),
    h("header", { class: "tr-head" },
      h("div", {}, h("h1", {}, armTitle(trace), h("span", { class: "muted tr-on" }, ` on ${trace.binder}`)),
        h("p", { class: "muted small mono" }, `${trace.run}${trace.turn > 1 ? ` · turn ${trace.turn}` : ""}`), factLine(trace)),
      h("div", { class: "tr-actions" }, h("a", { class: "btn btn-sm", href: binderHash(trace.binder) }, "Open binder"),
        graded ? h("a", { class: "btn btn-sm btn-primary", href: graded }, "Open in Evaluations") : null)),
    inputsCard(trace), trajectory(trace), verificationCard(trace), answerCard(trace));
}

function sessionRows(runs) {
  const rows = runs.flatMap((run) => run.arms.flatMap((arm) => arm.cases.map((c) => ({ run, arm, c }))));
  return h("table", { class: "table" },
    h("thead", {}, h("tr", {}, ["Binder", "Agent", "Run", "Issues", "Cost", "Latency"].map((t, i) => h("th", { class: i > 2 ? "right" : null }, t)))),
    h("tbody", {}, rows.map(({ run, arm, c }) => h("tr", { class: "clickable", onclick: () => (location.hash = traceHash(run.id, arm.name, c.binder)) },
      h("td", { class: "mono" }, c.binder_id, c.turn > 1 ? h("span", { class: "muted" }, ` turn ${c.turn}`) : null),
      h("td", {}, h("span", { class: `kind-dot ${arm.kind}` }), arm.label),
      h("td", { class: "mono small muted" }, run.id),
      h("td", { class: "right" }, c.error ? h("span", { class: "badge badge-bad" }, "error") : c.issues),
      h("td", { class: "right" }, money(c.cost_usd) ?? "n/a"), h("td", { class: "right" }, seconds(c.wall_seconds) ?? "n/a")))));
}

function traceIndex(runs) {
  const live = runs.filter((r) => r.live);
  const archived = runs.filter((r) => !r.live && r.legacy);
  const sessions = (list) => list.reduce((n, r) => n + r.arms.reduce((m, a) => m + a.cases.length, 0), 0);
  const group = (title, note, list) => h("section", { class: "tr-group" }, h("div", { class: "card-head" }, h("h2", {}, title), h("p", {}, note)),
    list.length ? h("div", { class: "card table-card" }, sessionRows(list)) : h("p", { class: "muted small" }, "None yet."));
  return h("div", { class: "page-inner" },
    h("header", { class: "page-head" }, h("h1", {}, "Traces"), h("p", { class: "muted" }, "Live chat sessions and archived runs: every model call and tool call, and the final output.")),
    group("Live chats", "Turns from the Chat page.", live),
    h("p", { class: "muted small" }, "Evaluation sessions open from their binder on ", h("a", { href: "#/runs" }, "Evaluations"), "."),
    archived.length ? h("details", { class: "ev-archive" }, h("summary", {}, `Archived sessions on retired binders (${sessions(archived)})`),
      h("div", { class: "card table-card" }, sessionRows(archived))) : null);
}

async function tracePage() {
  const [run, model, binder] = routeParts();
  if (!run || !model || !binder) return h("div", { class: "page" }, traceIndex(await agentApi.runs()));
  const trace = await agentApi.trace(run, model, binder).catch(() => null);
  return h("div", { class: "page" }, trace ? traceView(trace) : h("p", { class: "muted" }, "No saved session matches this link."));
}

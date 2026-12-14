// Trace: how one answer was produced, opened from a chat turn or an evaluation case. The session's metadata, where
// the time went, the model's inputs, every step with its reasoning, text and tool calls, and the answer.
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
  const quotes = issue.evidence ?? [];
  const quoted = new Set(quotes.map((cite) => cite.path.replace(/^\.\//, "")));
  const others = (issue.documents ?? []).filter((path) => !quoted.has(path.replace(/^\.\//, "")));
  return h("li", { class: "issue" },
    h("div", { class: "issue-top" }, h("span", { class: "issue-rank" }, index + 1), severityBadge(issue.severity), h("strong", { class: "issue-title" }, issue.title), verdict),
    issue.description ? h("p", { class: "issue-desc" }, issue.description) : null,
    quotes.length ? h("div", { class: "tr-quotes" }, h("div", { class: "field-label" }, "Quoted from the binder"),
      quotes.map((cite) => h("div", { class: "tr-quote" }, docLink(binder, cite.path, cite.page), h("blockquote", { class: "quote" }, `“${cite.quote}”`)))) : null,
    others.length ? h("div", { class: "key-docs" }, h("span", { class: "field-label" }, quotes.length ? "Also cites" : "Cites"), others.map((path) => docLink(binder, path))) : null);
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

function workflowsTab(workflows) {
  return h("div", { class: "tr-workflows" }, workflows.map((flow) => h("button", {
    type: "button", class: "tr-workflow",
    onclick: () => openReader(flow.title, `Workflow · ${flow.text.length.toLocaleString()} characters`, h("div", { class: "tr-reader" }, prose(flow.text))),
  }, h("strong", {}, flow.title), h("span", { class: "tr-workflow-text" }, flow.text), h("span", { class: "tr-workflow-open small" }, "Read in full →"))));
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
  const history = trace.history ?? [];
  return [
    ...(history.length ? [["history", `Earlier turns (${history.length})`, historyTab(history)]] : []),
    ["prompt", "Core prompt", prompt.prompt?.length ? corePrompt(prompt.prompt) : h("p", { class: "muted" }, "Not saved.")],
    ["context", world ? "World model" : "Context", world
      ? h("div", { class: "tr-tab-stack" }, h("p", { class: "muted small" }, `Inserted after the core prompt: the rendered ontology, ${world.length.toLocaleString()} characters.`), h("pre", { class: "code" }, world))
      : h("p", { class: "muted" }, "No world model. The agent sees only the core prompt and what its tools return.")],
    ...(prompt.workflows?.length ? [["workflows", `Workflows (${prompt.workflows.length})`, workflowsTab(prompt.workflows)]] : []),
    ["tools", `Tools (${trace.tools.length})`, toolsTab(trace.tools)],
    ["user", "User message", user],
    ["schema", "Answer schema", schema],
  ];
}

function historyTab(history) {
  return h("div", { class: "tr-tab-stack" }, h("p", { class: "muted small" }, "Earlier turns of this conversation, which the model sees before this turn's message."),
    h("div", { class: "tr-thread" }, history.map((row) => [
      h("div", { class: "tr-thread-user" }, h("span", { class: "tr-thread-who" }, `You · turn ${row.turn}`), h("div", { class: "bubble user" }, prose(row.message ?? "Not saved."))),
      h("div", { class: "tr-thread-agent" }, h("span", { class: "tr-thread-who" }, "Oracle"),
        h("div", { class: "tr-history-reply" },
          row.reply ? prose(row.reply) : h("p", { class: "muted small" }, `${row.findings} finding${row.findings === 1 ? "" : "s"} returned, no written reply.`),
          row.tools?.length ? h("details", { class: "tr-thread-tools" }, h("summary", {}, `${row.tools.length} tool call${row.tools.length === 1 ? "" : "s"}`),
            h("ol", {}, row.tools.map((call) => h("li", {}, h("span", { class: "mono" }, call.tool), call.summary ? h("span", { class: "muted small" }, ` ${call.summary}`) : null)))) : null)),
    ])));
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
  const note = [total ? `System prompt ${total.toLocaleString()} characters` : null, trace.tools?.length ? `${trace.tools.length} tools` : null,
    trace.turn > 1 ? `plus turns 1 to ${trace.turn - 1} of this conversation` : null].filter(Boolean).join(" · ");
  return h("section", { class: "card card-pad tr-section tr-inputs" },
    h("div", { class: "card-head" }, h("h2", {}, trace.turn ? `Model inputs, turn ${trace.turn}` : "Model inputs"),
      h("p", {}, note || "What the model was given before its first step")),
    h("div", { class: "tr-turn-input" },
      h("span", { class: "tr-turn-label" }, trace.turn > 1 ? "This turn's message" : "This turn's input"),
      h("div", { class: "bubble user" }, prose(trace.user_message ?? "Not saved."))),
    h("details", { class: "tr-inputs-full" },
      h("summary", {}, "Show full model inputs"),
      h("p", { class: "muted small" }, trace.turn > 1
        ? "The same agent version as turn 1. Each step also sees the earlier turns of the conversation and every tool result so far."
        : "Given once at the start. Each later step also sees every tool result so far."),
      bar, body));
}

function waterfall(trace) {
  const calls = trace.usage.calls;
  if (!calls.length || calls.every((c) => c.latency_s == null)) return null;
  const rows = [];
  let at = 0;
  calls.forEach((call, i) => {
    const steps = trace.steps.filter((s) => s.model_call === call.index);
    rows.push({ label: `${i + 1}`, kind: "model", start: at, width: call.latency_s ?? 0, title: `Step ${i + 1} model turn: ${seconds(call.latency_s)}` });
    at += call.latency_s ?? 0;
    const longest = Math.max(0, ...steps.map((s) => s.latency_s ?? 0));
    steps.forEach((s) => rows.push({ label: "", kind: "tool", start: at, width: s.latency_s ?? 0, title: `${s.tool.replace(/^mcp__\w+__/, "")}: ${seconds(s.latency_s ?? 0)}`, name: s.tool.replace(/^mcp__\w+__/, "") }));
    at += longest;
  });
  const wall = Math.max(trace.usage.wall_seconds ?? at, at);
  const model = calls.reduce((n, c) => n + (c.latency_s ?? 0), 0), tools = at - model, other = Math.max(0, wall - at);
  const pctOf = (v) => `${(v / wall) * 100}%`;
  return h("details", { class: "card card-pad tr-section tr-timeline", open: true },
    h("summary", { class: "card-head" }, h("h2", {}, trace.turn ? `Turn ${trace.turn} timeline` : "Timeline"),
      h("p", {}, [`${seconds(model)} model`, `${seconds(tools)} tools`, other > 1 ? `${seconds(other)} other, such as reading PDFs` : null, `${seconds(wall)} total`].filter(Boolean).join(" · "))),
    h("div", { class: "tr-wf-legend small muted" }, h("span", {}, h("i", { class: "tr-wf-swatch model" }), "model turn"), h("span", {}, h("i", { class: "tr-wf-swatch tool" }), "tool call"),
      h("span", {}, "Tools a step asks for are drawn side by side from when the turn ends.")),
    h("div", { class: "tr-wf" }, rows.map((row) => h("div", { class: "tr-wf-row", title: row.title },
      h("span", { class: "tr-wf-label mono small" }, row.kind === "model" ? row.label : row.name),
      h("span", { class: "tr-wf-track" }, h("span", { class: `tr-wf-bar ${row.kind}`, style: `left:${pctOf(row.start)};width:max(2px, ${pctOf(row.width)})` }))))));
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

function scalar(value) {
  return value == null ? "—" : typeof value === "object" ? JSON.stringify(value) : String(value);
}

function fieldList(object) {
  return h("dl", { class: "tr-fields" }, Object.entries(object).flatMap(([key, value]) => [h("dt", {}, humanize(key)),
    h("dd", {}, Array.isArray(value) && value.every((v) => typeof v !== "object") ? value.join(", ") || "—" : scalar(value))]));
}

function formattedResult(step) {
  const result = step.result;
  if (result?.kind !== "json") return resultView(step);
  const value = result.value;
  if (Array.isArray(value) && value.length && value.every((row) => row && typeof row === "object")) {
    return h("ol", { class: "tr-records" }, value.slice(0, 50).map((row) => h("li", {}, row.message || row.title
      ? [h("div", {}, row.severity ? severityBadge(row.severity) : null, " ", h("span", {}, row.message ?? row.title)),
        h("div", { class: "muted small mono" }, [row.check, row.subject, ...(row.documents ?? []).map(basename)].filter(Boolean).join(" · "))]
      : fieldList(row))), value.length > 50 ? h("li", { class: "muted small" }, `${value.length - 50} more in the raw view`) : null);
  }
  if (value && typeof value === "object" && !Array.isArray(value)) return fieldList(value);
  return resultView(step);
}

function toolStep(step) {
  const hasArgs = Boolean(step.input && typeof step.input === "object" && Object.keys(step.input).length);
  let raw = false;
  const body = h("div", { class: "tool-step-body" });
  const paint = () => body.replaceChildren(
    h("div", { class: "segmented seg-sm tr-raw-toggle" }, ["Formatted", "Raw"].map((label) => h("button", { type: "button", class: (label === "Raw") === raw ? "active" : null,
      onclick: (ev) => { ev.preventDefault(); raw = label === "Raw"; paint(); } }, label))),
    ...(hasArgs ? [h("div", {}, h("div", { class: "field-label" }, "Input"), raw ? expandable(JSON.stringify(step.input, null, 2)) : fieldList(step.input))] : []),
    h("div", {}, h("div", { class: "field-label" }, "Result"), raw ? resultView(step) : formattedResult(step)));
  paint();
  return h("details", { class: "tool-step" },
    h("summary", {}, h("span", { class: "tool-icon", "aria-hidden": "true" }), h("span", { class: "mono tool-name" }, step.tool.replace(/^mcp__\w+__/, "")),
      h("span", { class: "tool-summary mono", title: step.summary }, step.summary), step.latency_s != null ? h("span", { class: "muted small" }, seconds(step.latency_s)) : null),
    body);
}

function stepLabel(call, steps, last) {
  const names = [...new Set(steps.map((s) => s.tool.replace(/^mcp__\w+__/, "")))];
  if (names.length) return `Calls ${names.slice(0, 3).join(", ")}${names.length > 3 ? ` and ${names.length - 3} more` : ""}`;
  if (call.structured || last) return "Writes the answer";
  if (call.text) return "Writes a reply";
  return call.thinking ? "Reasons" : "Model turn";
}

function callStep(call, steps, number, last) {
  const context = (call.input ?? 0) + (call.cache_read ?? 0) + (call.cache_write ?? 0);
  const quiet = !call.text && !call.thinking && !steps.length && !call.structured;
  return h("li", { class: "tr-step" },
    h("div", { class: "tr-step-head" }, h("span", { class: "tr-step-n" }, number), h("strong", {}, stepLabel(call, steps, last)),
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
      h("p", {}, calls.length ? `${calls.length} model turns and ${trace.steps.length} tool calls. Each numbered step is one model turn and the tools it asked for.` : `${trace.steps.length} steps`)),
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
      trace.reply || trace.output.raw?.overview ? h("div", { class: "bubble assistant" }, renderChatMarkdown(trace.reply || trace.output.raw.overview, trace.binder)) : null,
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
  const back = trace.run.startsWith("live-") ? [`#/chat/${encodeURIComponent(trace.run)}`, "← Back to the chat"] : graded ? [graded, "← Back to Evaluations"] : ["#/runs", "← Evaluations"];
  return h("div", { class: "page-inner tr" },
    h("a", { href: back[0], class: "eyebrow" }, back[1]),
    h("header", { class: "tr-head" },
      h("div", {}, h("h1", {}, armTitle(trace), h("span", { class: "muted tr-on" }, ` on ${trace.binder}`), trace.turn ? h("span", { class: "badge badge-good tr-turn" }, `Turn ${trace.turn}`) : null),
        h("p", { class: "muted small mono" }, `${trace.run}${trace.turn > 1 ? ` · turn ${trace.turn}` : ""}`), factLine(trace)),
      h("div", { class: "tr-actions" }, h("a", { class: "btn btn-sm", href: binderHash(trace.binder) }, "Open binder"),
        graded ? h("a", { class: "btn btn-sm btn-primary", href: graded }, "Open in Evaluations") : null)),
    waterfall(trace), inputsCard(trace), trajectory(trace), verificationCard(trace), answerCard(trace));
}

async function tracePage() {
  const [run, model, binder] = routeParts();
  if (!run || !model || !binder) {
    location.replace("#/chat");
    return h("div", { class: "page" });
  }
  const trace = await agentApi.trace(run, model, binder).catch(() => null);
  return h("div", { class: "page" }, trace ? traceView(trace) : h("p", { class: "muted" }, "No saved session matches this link."));
}

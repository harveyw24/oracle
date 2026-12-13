// The Agent page: replay of a captured audit, the trace deep dive behind each response, and a static Architecture view.
// Data: /api/agent/runs, /api/agent/runs/{run}/models/{model}/binders/{binder}/trace, /api/agent/architecture.

const agentApi = {
  runs: () => fetchJson("/api/agent/runs", true),
  trace: (run, model, binder) => fetchJson(
    `/api/agent/runs/${encodeURIComponent(run)}/models/${encodeURIComponent(model)}/binders/${encodeURIComponent(binder)}/trace`, true),
  versions: () => fetchJson("/api/agent/versions", true),
  architecture: (version) => fetchJson(`/api/agent/architecture${version ? `?version=${encodeURIComponent(version)}` : ""}`),
};

const VERIFY_MODES = {
  none: "None. The first answer is the final answer.",
  "in-loop": "In the loop. The model calls review_issues on its draft before answering.",
  "in-loop+pass": "In the loop, then a separate verifier call that keeps or drops each model-only issue.",
};
const AGENT_VIEWS = [["chat", "Replay", "#/agent"], ["live", "Live chat", "#/agent/live"], ["architecture", "Architecture", "#/agent/architecture"]];

function agentHash(view, ...parts) {
  return `#/agent/${view}${parts.map((part) => `/${encodeURIComponent(part)}`).join("")}`;
}

function agentRoute() {
  const [view = "chat", ...rest] = location.hash.split("/").slice(2).map(decodeURIComponent);
  return { view: view || "chat", rest };
}

function agentCaseHash(view, run, arm, binder) {
  return agentHash(view, run.id, arm.name, binder);
}

function pickCase(runs, rest) {
  const [runId, model, binder] = rest;
  const run = runs.find((row) => row.id === runId) ?? runs.find((row) => row.arms.some((arm) => arm.kind === "agent")) ?? runs[0];
  const arm = run?.arms.find((row) => row.name === model) ?? run?.arms.find((row) => row.kind === "agent") ?? run?.arms[0];
  const found = arm?.cases.find((row) => row.binder === binder) ?? arm?.cases[0];
  return found ? { run, arm, binder: found.binder } : null;
}

function inlineMarkup(text) {
  return text.split(/\*\*(.+?)\*\*/).map((part, i) => (i % 2 ? h("strong", {}, part) : part));
}

function prose(text) {
  const blocks = [];
  for (const line of text.split("\n")) {
    const item = /^\s*(?:-|\d+\.)\s+(.*)/.exec(line);
    const last = blocks.at(-1);
    if (!line.trim()) blocks.push({ kind: "gap" });
    else if (item) last?.kind === "list" ? last.items.push(item[1]) : blocks.push({ kind: "list", items: [item[1]] });
    else if (last?.kind === "list") last.items[last.items.length - 1] += ` ${line.trim()}`;
    else last?.kind === "text" ? last.lines.push(line) : blocks.push({ kind: "text", lines: [line] });
  }
  return h("div", { class: "ag-prose" }, blocks.map((block) => block.kind === "list" ? h("ul", {}, block.items.map((i) => h("li", {}, inlineMarkup(i))))
    : block.kind === "text" ? h("p", {}, inlineMarkup(block.lines.join(" "))) : null));
}

function section(id, title, tag, ...body) {
  return h("section", { class: "run-card ag-section", id }, h("div", { class: "ag-section-head" }, h("h2", {}, title), tag ? h("span", { class: "ag-tag" }, tag) : null), body);
}

function chips(rows) {
  return h("div", { class: "ag-chips" }, rows.filter(([, value]) => value != null && value !== "").map(([label, value]) => h("span", { class: "chip" }, `${label} ${value}`)));
}

function money(value) {
  if (value == null) return null;
  return value === 0 ? "$0" : `$${value.toFixed(value < 0.1 ? 4 : 2)}`;
}

function docLinks(binder, paths) {
  return h("ul", { class: "run-evidence" }, (paths ?? []).map((path) => h("li", {}, h("a", { href: binderHash(binder, path.replace(/^\.\//, "")), title: path, onclick: (e) => e.stopPropagation() }, basename(path)))));
}

function issueCard(issue, index, binder) {
  return h("article", { class: "mt-card ag-issue" },
    h("div", { class: "finding-head" }, h("span", { class: "mt-rank" }, `#${index + 1}`), severityBadge(issue.severity), h("strong", {}, issue.title)),
    issue.description ? h("p", { class: "ag-desc small" }, issue.description) : null,
    issue.check ? h("p", { class: "small muted mono" }, issue.check) : issue.description ? null : h("p", { class: "small muted" }, "Model-only issue, no check behind it"),
    docLinks(binder, issue.documents),
    (issue.evidence ?? []).map((cite) => h("blockquote", { class: "ag-quote" }, `"${cite.quote}"`, h("span", { class: "small muted" }, ` ${basename(cite.path)} p.${cite.page}`))),
    issue.requirement ? h("p", { class: "small muted" }, `Requirement: ${issue.requirement.statement}`) : null);
}

function agentHeader(route, version) {
  return h("div", { class: "ag-head" },
    h("div", {}, h("h1", {}, "Agent"), h("p", { class: "muted" }, "Oracle's binder audit agent, replayed from saved runs. Open a response to see exactly how it was produced.")),
    h("nav", { class: "ag-tabs", "aria-label": "Agent views" }, AGENT_VIEWS.map(([key, label, href]) => h("a", {
      href, class: route.view === key || (key === "chat" && route.view === "trace") ? "active" : "",
    }, label)), h("a", { href: "#/runs" }, "Version trends")),
    version);
}

function liveChatNotice() {
  return h("p", { class: "small muted ag-live-note" }, "Saved runs hold one audit answer per binder. To ask follow-up questions, ",
    h("a", { href: "#/agent/live" }, "start a live chat"), " with a local Ollama model by default.");
}

function agentField(label, control) {
  return h("label", { class: "cg-field" }, h("span", { class: "cg-field-label" }, label), control);
}

function armGroups(runs) {
  const groups = new Map();
  for (const run of runs) for (const arm of run.arms) {
    if (!groups.has(arm.name)) groups.set(arm.name, { arm, options: [] });
    groups.get(arm.name).options.push({ run, arm });
  }
  const order = (group) => (group.arm.kind === "agent" ? 0 : 1);
  return [...groups.values()].sort((a, b) => order(a) - order(b) || a.arm.label.localeCompare(b.arm.label, undefined, { numeric: true }));
}

function picker(runs, selected) {
  const go = (run, arm, binder) => { location.hash = agentCaseHash("chat", run, arm, binder); };
  const groups = armGroups(runs);
  const options = groups.flatMap((group) => group.options);
  const armSelect = h("select", { class: "cg-select", "aria-label": "Agent run", onchange: (e) => {
    const { run, arm } = options[e.target.value];
    go(run, arm, arm.cases.find((row) => row.binder === selected.binder)?.binder ?? arm.cases[0].binder);
  } }, groups.map((group) => h("optgroup", { label: armLabel(group.arm) }, group.options.map(({ run, arm }) =>
    h("option", { value: options.findIndex((row) => row.run === run && row.arm === arm), selected: run === selected.run && arm === selected.arm },
      `${run.id} · ${arm.cases.length} ${arm.cases.length === 1 ? "binder" : "binders"}`)))));
  const binderSelect = h("select", { class: "cg-select", "aria-label": "Binder", onchange: (e) => go(selected.run, selected.arm, e.target.value) },
    selected.arm.cases.map((row) => h("option", { value: row.binder, selected: row.binder === selected.binder }, `${row.binder} · ${row.issues} issues`)));
  return h("div", { class: "cg-toolbar" }, agentField("Binder", binderSelect), agentField("Agent run", armSelect), armFacts(selected.arm));
}

const pct = (value) => `${Math.round(value * 100)}%`;
const METRIC_COLUMNS = [
  ["f1", "F1", (v) => v.toFixed(2)],
  ["false_positives_per_binder", "False pos. / binder", (v) => v.toFixed(1)],
  ["top_blocker_first", "Top blocker first", pct],
  ["usd_per_binder", "Cost / binder", (v) => `$${v.toFixed(3)}`],
  ["turns_per_binder", "Turns / binder", (v) => v.toFixed(1)],
];
const metricText = (metrics, [key, , format]) => (metrics?.[key] == null ? "n/a" : format(metrics[key]));

function armFacts(arm) {
  if (!arm.metrics) return h("div", { class: "cg-facts" }, h("span", { class: "small muted" }, "This run was not graded."));
  return h("div", { class: "cg-facts" }, METRIC_COLUMNS.map((column) => h("span", { class: "cg-fact" },
    h("span", { class: "cg-field-label" }, column[1]), h("strong", {}, metricText(arm.metrics, column)))));
}

function armLabel(arm) {
  return arm.version ? `Agent ${arm.version} · ${arm.backend}` : arm.label;
}

const isNative = (trace) => trace.kind === "native";

function absentCard(title, note) {
  return h("section", { class: "run-card ag-section ag-absent" }, h("div", { class: "ag-section-head" }, h("h2", {}, title), h("span", { class: "ag-tag" }, "not given to this arm")), h("p", { class: "small" }, note));
}

function responseBubble(trace, selected, turn = null) {
  const open = () => { location.hash = agentCaseHash("trace", selected.run, selected.arm, selected.binder); };
  const issues = trace.output.findings ?? [];
  const usage = trace.usage;
  return h("article", { class: "ag-bubble ag-response", tabindex: 0, role: "link", "aria-label": "Open the trace for this response",
    onclick: (e) => { if (!e.target.closest("a, button")) open(); }, onkeydown: (e) => { if (e.key === "Enter") open(); } },
    h("div", { class: "ag-bubble-head" }, h("strong", {}, isNative(trace) ? "Native CLI" : "Oracle"), h("span", { class: "chip" }, isNative(trace) ? trace.identity.label : `agent ${trace.version.name ?? "?"}`), isNative(trace) ? null : h("span", { class: "chip mono" }, trace.auditor_model ?? trace.model)),
    trace.output.error ? h("p", { class: "bad" }, `The session ended with an error: ${trace.output.error}`) : null,
    trace.reply ? prose(trace.reply)
      : issues.length ? h("p", {}, `${issues.length} ${issues.length === 1 ? "issue" : "issues"} to fix before activation, most urgent first.`) : h("p", { class: "muted" }, "The agent returned no issues."),
    h("div", { class: "mt-cards" }, issues.map((issue, i) => issueCard(issue, i, trace.binder))),
    h("div", { class: "ag-bubble-foot" },
      chips([[isNative(trace) ? "steps" : "tool calls", trace.steps.length], ...(turn ? turnCost(turn) : [["cost", money(usage.session_cost_usd)]]),
        ["latency", usage.wall_seconds != null ? `${usage.wall_seconds.toFixed(0)}s` : null]]),
      h("button", { type: "button", class: "run-button small", onclick: open }, "How was this generated?")));
}

async function chatView(runs, route) {
  const selected = pickCase(runs, route.rest);
  if (!selected) return h("div", { class: "ag-empty" }, h("p", { class: "muted" }, "No saved agent sessions were found in the runs folder."), liveChatNotice());
  const trace = await agentApi.trace(selected.run.id, selected.arm.name, selected.binder);
  return h("div", { class: "ag-chat" }, picker(runs, selected),
    h("div", { class: "ag-thread" },
      h("article", { class: "ag-bubble ag-user" }, h("div", { class: "ag-bubble-head" }, h("strong", {}, "Coordinator"), h("a", { class: "small", href: binderHash(selected.binder) }, `Binder ${selected.binder}`)), h("p", { class: "ag-ask" }, trace.user_message ?? "")),
      responseBubble(trace, selected)),
    liveChatNotice());
}

function promptSections(sections, version) {
  let raw = false;
  const body = h("div", { class: "ag-sections" });
  const bar = h("div", { class: "mt-bar" });
  const paint = () => {
    bar.replaceChildren(mtToggle("Rendered", !raw, () => { raw = false; paint(); }), mtToggle("Raw", raw, () => { raw = true; paint(); }));
    body.replaceChildren(...sections.filter((row) => row.id !== "world_model").map((row) => h("div", { class: "ag-block", id: `sec-${row.id}` },
      h("h3", {}, AGENT_EXPLAINERS[row.id]?.title ?? row.title), explainer(row.id, version), raw ? h("pre", { class: "mt-pre ag-pre" }, row.text) : prose(row.text))));
  };
  paint();
  return h("div", {}, h("div", { class: "ag-toolbar" }, bar), body);
}

function worldModel(sections, version) {
  const model = sections.find((row) => row.id === "world_model");
  if (!model) return h("p", { class: "muted" }, "This version had no world model in its prompt.");
  return h("div", {}, explainer("world_model", version), h("pre", { class: "mt-pre ag-pre ag-scroll" }, model.text));
}

function schemaType(schema) {
  if (schema.type) return schema.type === "array" ? `${schemaType(schema.items ?? {})}[]` : schema.type;
  if (schema.$ref) return schema.$ref.split("/").pop();
  return schema.anyOf ? schema.anyOf.map(schemaType).join(" | ") : "any";
}

function toolCard(tool) {
  const properties = Object.entries(tool.parameters?.properties ?? {});
  const required = new Set(tool.parameters?.required ?? []);
  return h("details", { class: "ag-tool" },
    h("summary", {}, h("span", { class: "mt-tool" }, tool.name), h("span", { class: "small muted" }, tool.description.split("\n")[0])),
    h("div", { class: "ag-tool-body" }, h("p", { class: "ag-desc" }, tool.description),
      properties.length ? h("table", { class: "fact-table" }, h("thead", {}, h("tr", {}, ["Parameter", "Type", "Required"].map((t) => h("th", {}, t)))),
        h("tbody", {}, properties.map(([name, schema]) => h("tr", {}, h("td", { class: "mono" }, name), h("td", {}, schemaType(schema)), h("td", {}, required.has(name) ? "yes" : "no")))))
        : h("p", { class: "small muted" }, "Takes no parameters.")));
}

function toolList(tools, version, source = "rebuilt") {
  return h("div", {}, explainer("tools", version),
    h("p", { class: "small muted" }, source === "saved" ? "These are the definitions the run saved: the tools exactly as the model was offered them."
      : "Descriptions and parameter schemas are rebuilt from the harness code in this checkout. This run recorded only which tools were allowed."),
    h("div", { class: "ag-tools" }, tools.map(toolCard)));
}

const seconds = (value) => (value == null ? null : `${value.toFixed(1)}s`);

function callChip(call) {
  const context = (call.input ?? 0) + (call.cache_read ?? 0) + (call.cache_write ?? 0);
  const parts = [context ? `${context.toLocaleString()} context` : null, call.output != null ? `${call.output.toLocaleString()} out` : null, seconds(call.latency_s)];
  return h("span", { class: "chip ag-call-chip", title: "Tokens and latency of the model call that requested this tool" }, parts.filter(Boolean).join(" · "));
}

function stepWithCall(step, index, trace) {
  const element = modelTrace.step(step, index);
  const call = trace.usage.calls.find((row) => row.index === step.model_call);
  if (call) element.querySelector("summary").append(callChip(call));
  if (step.latency_s != null) element.querySelector("summary").append(h("span", { class: "chip", title: "Time from the request to the tool's result" }, `tool ${seconds(step.latency_s)}`));
  return element;
}

function stepCounts(steps) {
  const counts = new Map();
  for (const step of steps) counts.set(step.tool, (counts.get(step.tool) ?? 0) + 1);
  return h("div", { class: "ag-chips" }, [...counts].map(([tool, n]) => h("span", { class: "chip mono" }, `${tool} ×${n}`)));
}

function correctionList(corrections, binder) {
  if (!corrections.length) return h("p", { class: "muted" }, "The agent corrected no extracted facts.");
  return h("ul", { class: "ag-list" }, corrections.map((row) => h("li", {},
    h("strong", {}, `${basename(row.path)} · ${row.field}`), h("span", { class: "small muted" }, ` page ${row.page}`),
    h("div", { class: "mono small" }, `${JSON.stringify(row.old)} → ${JSON.stringify(row.new)}`),
    h("blockquote", { class: "ag-quote" }, `"${row.quote}"`),
    (row.findings_removed ?? []).map((f) => h("div", { class: "small" }, flag("Finding removed", "good"), ` ${f.check} ${f.subject}`)),
    (row.findings_added ?? []).map((f) => h("div", { class: "small" }, flag("Finding added", "warn"), ` ${f.check} ${f.subject}`)))));
}

function verificationBody(trace) {
  const check = trace.verification;
  const mode = check.mode ?? "none";
  const pass = check.pass;
  return h("div", {}, explainer("verification", trace.version.name),
    h("p", {}, h("strong", {}, `${mode}. `), VERIFY_MODES[mode] ?? ""),
    h("h3", {}, "Draft review"),
    check.review_steps.length ? h("p", {}, `review_issues ran at turn ${check.review_steps.map((i) => i + 1).join(", ")}. It compares each drafted issue with the current checks, flags repeats and looks for each citation quote on its page.`)
      : h("p", { class: "muted" }, "The agent never called review_issues."),
    h("h3", {}, "Corrections the agent made"), correctionList(trace.corrections, trace.binder),
    h("h3", {}, "Dropped by code"),
    check.dropped.length ? h("ul", { class: "ag-list" }, check.dropped.map((row) => h("li", {}, h("strong", {}, row.title), h("div", { class: "small muted" }, row.reason)))) : h("p", { class: "muted" }, "No issue was dropped."),
    pass ? h("div", {}, h("h3", {}, "Verifier pass"),
      h("p", { class: "small muted" }, `${pass.verdicts.length} verdicts · ${pass.dropped.length} dropped${pass.cost_usd != null ? ` · ${money(pass.cost_usd)}` : ""}`),
      pass.verdicts.length || pass.dropped.length ? mtPre(JSON.stringify({ verdicts: pass.verdicts, dropped: pass.dropped }, null, 2)) : h("p", { class: "muted" }, "No model-only issues needed a verdict."),
      check.verifier_prompt ? h("details", { class: "ag-tool" }, h("summary", {}, "Verifier prompt"), h("pre", { class: "mt-pre ag-pre ag-scroll" }, check.verifier_prompt)) : null) : null,
    trace.checks_at_end.length ? h("div", {}, h("h3", {}, "Checks at the end of the session"),
      h("ol", { class: "ag-list" }, trace.checks_at_end.map((row) => h("li", {}, severityBadge(row.severity), " ", h("span", { class: "mono small" }, row.check), " ", h("span", { class: "small" }, row.message))))) : null);
}

function gradingPanel(trace) {
  if (!trace.gradable) return h("p", { class: "small muted" }, "This run has no answer key, so it is not graded.");
  const slot = h("div", {});
  const button = h("button", { type: "button", class: "run-button small", onclick: async () => {
    button.disabled = true;
    slot.replaceChildren(h("div", { class: "ag-grading" }, h("p", { class: "ag-warn" }, h("strong", {}, "Grading data. "), "The answer key and judge matches below were never given to the model."),
      modelTrace.output(await api.runCase(trace.run, trace.model, trace.binder))));
    button.remove();
  } }, "Show grading against the answer key");
  return h("div", { class: "ag-grading-box" }, explainer("grading", trace.version.name), button, slot);
}

function usageBody(trace) {
  const usage = trace.usage;
  const rows = usage.models;
  return h("div", {}, explainer("usage", trace.version.name),
    chips([["latency", usage.wall_seconds != null ? `${usage.wall_seconds.toFixed(1)}s` : null], ["turns", usage.num_turns], ["session cost", money(usage.session_cost_usd)],
      ["extraction cost", money(usage.extraction_cost_usd)], ["extraction calls", usage.extraction_calls]]),
    rows.length ? h("table", { class: "fact-table" }, h("thead", {}, h("tr", {}, ["Model", "Input", "Output", "Thinking", "Cache read", "Cache write", "Cost"].map((t) => h("th", {}, t)))),
      h("tbody", {}, rows.map((row) => h("tr", {}, h("td", { class: "mono" }, row.model),
        [row.input, row.output, row.thinking, row.cache_read, row.cache_write].map((n) => h("td", {}, n?.toLocaleString() ?? "n/a")), h("td", {}, money(row.cost_usd) ?? "n/a")))))
      : h("p", { class: "muted" }, "No token counts were saved."),
    callTable(usage));
}

function callTable(usage) {
  const calls = usage.calls;
  if (!calls.length) return h("p", { class: "small muted" }, "This run saved totals only. Runs made after the logging change list every model call here.");
  const number = (n) => n?.toLocaleString() ?? "n/a";
  const total = usage.models.reduce((sum, row) => sum + (row.output ?? 0), 0);
  const streamed = calls.reduce((sum, row) => sum + (row.output ?? 0), 0);
  return h("div", {}, h("h3", {}, "Per model call"),
    streamed < total ? h("p", { class: "small muted" }, `Output counts per call come from the model's stream, which reports a partial count (${streamed.toLocaleString()} of ${total.toLocaleString()} in total). The session totals above are exact; input and cache counts per call are exact.`) : null,
    h("table", { class: "fact-table" }, h("thead", {}, h("tr", {}, ["Call", "Asked for", "Input", "Output", "Cache read", "Cache write", "Latency"].map((t) => h("th", {}, t)))),
      h("tbody", {}, calls.map((call) => h("tr", {}, h("td", {}, call.index + 1), h("td", { class: "mono small" }, call.tools.length ? call.tools.join(", ") : "final answer"),
        [call.input, call.output, call.cache_read, call.cache_write].map((n) => h("td", {}, number(n))), h("td", {}, seconds(call.latency_s) ?? "n/a"))))));
}

const TRACE_NAV = [["inputs", "Inputs"], ["steps", "Tool calls"], ["verification", "Verification"], ["output", "Output"], ["usage", "Usage"]];

function modelInputs(trace, version) {
  const user = section("user-message", "User message", "sent to the model", explainer("user_message", version), h("pre", { class: "mt-pre ag-pre" }, trace.user_message ?? "Not saved."));
  const schema = trace.answer_schema ? section("answer-schema", "Answer schema", "sent to the model", explainer("answer_schema", version), mtPre(JSON.stringify(trace.answer_schema, null, 2))) : null;
  if (isNative(trace)) {
    return [absentCard("System prompt", trace.absent.system_prompt), absentCard("World model", trace.absent.world_model), absentCard("Tool definitions", trace.absent.tools),
      section("builtin-tools", "Built-in tools", "provided by the CLI", chips(trace.builtin_tools.map((tool) => ["tool", tool]))), user, schema];
  }
  const sections = trace.system_prompt.sections;
  return [section("system-prompt", "System prompt", "sent to the model", explainer("system_prompt", version), promptSections(sections, version)),
    section("world-model", "World model", "inside the system prompt", worldModel(sections, version)),
    section("tools", "Tool definitions", "sent to the model", toolList(trace.tools, version, trace.tools_source)), user, schema];
}

function traceView(trace, selected) {
  const version = trace.version.name;
  const native = isNative(trace);
  return h("div", { class: "ag-trace" },
    h("div", { class: "ag-trace-head" },
      h("a", { href: agentCaseHash("chat", selected.run, selected.arm, selected.binder) }, "← Back to the response"),
      h("h2", {}, native ? `How ${trace.identity.label} answered ${trace.binder}` : `How agent ${version ?? "?"} answered ${trace.binder}`),
      chips([["run", trace.run], ["auditor", trace.auditor_model], ["extraction", trace.extraction_model], ["cost", money(trace.usage.session_cost_usd)],
        ["latency", trace.usage.wall_seconds != null ? `${trace.usage.wall_seconds.toFixed(0)}s` : null]]),
      h("nav", { class: "ag-jump" }, TRACE_NAV.map(([id, label]) => h("a", { href: "#", onclick: (e) => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }); } }, label)))),
    h("div", { class: "ag-group", id: "inputs" }, h("h2", { class: "ag-group-title" }, "Model inputs"), modelInputs(trace, version)),
    h("div", { id: "steps" }, section("steps-body", native ? "Steps" : "Tool calls", `${trace.steps.length} in order`, explainer("steps", version), stepCounts(trace.steps),
      trace.steps.length ? h("div", { class: "mt-steps ag-steps" }, trace.steps.map((step, i) => stepWithCall(step, i, trace))) : h("p", { class: "muted" }, "No tool calls were saved."))),
    h("div", { id: "verification" }, native ? absentCard("Verification", trace.absent.verification) : section("verification-body", "Verification", "code and model", verificationBody(trace))),
    h("div", { id: "output" }, section("output-body", "Final output", "what the coordinator sees", explainer("output", version),
      (trace.output.findings ?? []).length ? h("div", { class: "mt-cards" }, trace.output.findings.map((issue, i) => issueCard(issue, i, trace.binder))) : h("p", { class: "muted" }, "No issues were returned."),
      gradingPanel(trace))),
    h("div", { id: "usage" }, section("usage-body", "Tokens, cost and latency", "as reported", usageBody(trace))));
}

function pipeline(stages) {
  return h("ol", { class: "ag-pipeline" }, stages.map((stage, i) => h("li", { class: "ag-stage" },
    h("span", { class: "ag-stage-n" }, i + 1), h("strong", {}, stage.title), h("span", { class: "ag-tag" }, stage.actor), h("p", { class: "small" }, stage.text))));
}

function versionTable(view, metrics) {
  const cohort = metrics.cohort;
  return h("div", {},
    h("table", { class: "fact-table ag-versions" }, h("thead", {}, h("tr", {}, ["Version", "Parent", "Tools", "Verification", ...METRIC_COLUMNS.map((c) => c[1]), "What changed"].map((t) => h("th", {}, t)))),
      h("tbody", {}, view.versions.map((row) => h("tr", { class: row.name === view.selected.name ? "ag-selected" : "" },
        h("td", {}, h("a", { href: agentHash("architecture", row.name) }, row.name)), h("td", {}, row.parent ?? "none"), h("td", {}, row.tools.length),
        h("td", {}, row.verify), METRIC_COLUMNS.map((column) => h("td", {}, metricText(metrics.versions[row.name], column))), h("td", { class: "ag-wrap" }, h("details", {}, h("summary", {}, `${row.changes.length} ${row.changes.length === 1 ? "change" : "changes"}`), row.changes.join(" "))))))),
    h("p", { class: "small muted" }, cohort
      ? `Metrics are means over the ${cohort.split} binders ${cohort.binders[0]} to ${cohort.binders.at(-1)} (${cohort.binders.length}), the largest set graded for several versions. n/a means the version was not graded on that set. Cost is per binder including extraction. Recall is omitted because every version finds nearly all issues.`
      : "No graded agent runs were found."));
}

function modelRoles(view) {
  return h("div", {}, explainer("models", view.selected.name),
    h("table", { class: "fact-table" }, h("thead", {}, h("tr", {}, ["Role", "Setting", "What it does"].map((t) => h("th", {}, t)))),
      h("tbody", {}, view.model_roles.map((row) => h("tr", {}, h("td", {}, row.role), h("td", {}, row.setting === "arm" ? "the model under test" : row.setting), h("td", { class: "ag-wrap" }, row.note))))),
    h("p", { class: "small muted" }, "Planned assignments: local Ollama models for development, Haiku 5.5 for extraction and Sonnet 5.5 for the chat agent in hosted runs. The saved runs used Haiku 5.5 for every role."));
}

async function architectureView(route) {
  const [version, anchor] = route.rest;
  const [view, metrics] = await Promise.all([agentApi.architecture(version || null), agentApi.versions()]);
  const name = view.selected.name;
  const sections = view.system_prompt.sections;
  const page = h("div", { class: "ag-arch" },
    h("p", { class: "muted" }, "Everything below is read from the code and prompts in this checkout. To see the same parts as one run used them, open a response from the Chat view."),
    section("pipeline", "How an audit runs", null, pipeline(view.stages)),
    section("versions", "Agent versions", `showing ${name}`, versionTable(view, metrics)),
    section("system-prompt", "System prompt", "sent to the model", explainer("system_prompt", name), promptSections(sections, name)),
    section("world-model", "World model", "inside the system prompt", worldModel(sections, name)),
    section("tools", "Tool definitions", `${view.tools.length} tools`, toolList(view.tools, name)),
    section("verification", "Verification", view.selected.verify, explainer("verification", name), h("p", {}, VERIFY_MODES[view.selected.verify] ?? ""),
      view.verifier_prompt ? h("details", { class: "ag-tool" }, h("summary", {}, "Verifier prompt"), h("pre", { class: "mt-pre ag-pre ag-scroll" }, view.verifier_prompt)) : null),
    section("models", "Models", null, modelRoles(view)));
  if (anchor) requestAnimationFrame(() => (document.getElementById(`sec-${anchor}`) ?? document.getElementById(anchor.replaceAll("_", "-")))?.scrollIntoView({ block: "start" }));
  return page;
}

async function agentPage() {
  const route = agentRoute();
  const runs = await agentApi.runs();
  let body;
  if (route.view === "architecture") body = await architectureView(route);
  else if (route.view === "live") body = await liveView(route);
  else if (route.view === "trace") {
    const selected = pickCase(runs, route.rest);
    body = selected ? traceView(await agentApi.trace(selected.run.id, selected.arm.name, selected.binder), selected) : h("p", { class: "muted" }, "No saved agent session matches this link.");
  } else body = await chatView(runs, route);
  return h("div", { class: "page agent-page" }, agentHeader(route), body);
}

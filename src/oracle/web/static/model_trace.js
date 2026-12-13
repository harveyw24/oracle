const TEXT_PREVIEW = 1200;

function mtToggle(label, on, set) {
  return h("button", { type: "button", class: `run-button small ${on ? "selected" : ""}`, onclick: set }, label);
}

function mtPre(text) {
  const long = text.length > TEXT_PREVIEW;
  const pre = h("pre", { class: "mt-pre" }, long ? `${text.slice(0, TEXT_PREVIEW)}…` : text);
  if (!long) return pre;
  const button = h("button", { type: "button", class: "run-button small" }, `Show all ${text.length.toLocaleString()} characters`);
  button.addEventListener("click", () => {
    const open = button.dataset.open !== "1";
    button.dataset.open = open ? "1" : "0";
    pre.textContent = open ? text : `${text.slice(0, TEXT_PREVIEW)}…`;
    button.textContent = open ? "Collapse" : `Show all ${text.length.toLocaleString()} characters`;
  });
  return h("div", {}, pre, button);
}

function mtPrompt(prompt) {
  let raw = false;
  const body = h("div", { class: "mt-prompt" });
  const bar = h("div", { class: "mt-bar" });
  const paint = () => {
    bar.replaceChildren(mtToggle("Formatted", !raw, () => { raw = false; paint(); }), mtToggle("Raw", raw, () => { raw = true; paint(); }));
    body.className = `mt-prompt ${raw ? "raw" : ""}`;
    body.replaceChildren(...(raw ? [h("pre", {}, prompt)] : prompt.split(/\n{2,}/).map((part) => h("p", {}, part))));
  };
  paint();
  return h("section", { class: "mt-section" }, h("div", { class: "mt-bar-row" }, h("h3", {}, "Input prompt"), bar), body);
}

function mtFindings(rows) {
  return h("ul", { class: "mt-findings" }, rows.map((row) => h("li", {},
    tierBadge(row.priority), " ", h("span", { class: "mono small" }, row.check), " ", h("span", { class: "mono small muted" }, row.subject),
    h("div", {}, row.message))));
}

function mtResult(step) {
  const result = step.result;
  if (!result) {
    return step.exit_code === undefined ? h("p", { class: "small muted" }, "No result was saved for this step.")
      : h("p", { class: "small muted" }, `Output not saved. Exit code ${step.exit_code}.`);
  }
  const note = result.truncated ? h("p", { class: "small muted" }, "The saved result was cut off at 2,000 characters.") : null;
  if (result.kind === "findings") return h("div", {}, mtFindings(result.findings), note);
  if (result.kind === "pdf") return h("div", {}, mtPre(result.text), h("p", { class: "small muted" }, "The PDF itself is attached to the model as base64. Only this header was saved."));
  if (result.kind === "json") return h("div", {}, mtPre(JSON.stringify(result.value, null, 2)), note);
  return h("div", {}, mtPre(result.text ?? ""), note);
}

function mtArgs(step) {
  const input = step.input;
  if (!input || !Object.keys(input).length || ["Read", "Glob", "shell"].includes(step.tool)) return null;
  return h("pre", { class: "mt-pre mt-args" }, JSON.stringify(input, null, 2));
}

function mtStep(step, index) {
  const failed = step.exit_code != null && step.exit_code !== 0;
  return h("details", { class: "mt-step" },
    h("summary", {},
      h("span", { class: "mt-turn" }, `Turn ${index + 1}`),
      h("span", { class: "mt-tool" }, step.tool.replace(/^mcp__/, "").replace("__", ":")),
      h("span", { class: "mt-summary mono" }, step.summary),
      failed ? flag(`exit ${step.exit_code}`, "bad") : null),
    h("div", { class: "mt-step-body" }, step.input?.file_path ? h("p", { class: "small muted mono" }, step.input.file_path) : null, mtArgs(step), mtResult(step)),
  );
}

function mtVerdict(index, grades, labels) {
  return grades.map((grade) => {
    const hit = grade.matches.find((row) => row.prediction === index);
    const extra = grade.extras.find((row) => row.prediction === index);
    const source = scoreSource(grade.source);
    if (hit) {
      return h("div", { class: "mt-verdict good" }, flag("Matches key", "good"), " ", h("strong", {}, labels.get(hit.index)?.title ?? `Expected finding ${hit.index + 1}`),
        h("span", { class: "small muted" }, ` · ${source}`),
        hit.reason ? h("div", { class: "small" }, hit.reason) : null, hit.quote ? h("blockquote", {}, hit.quote) : null);
    }
    return h("div", { class: `mt-verdict ${extra?.label === "false_positive" ? "bad" : ""}` },
      flag(humanize(extra?.label ?? "no match"), extra?.label === "false_positive" ? "bad" : "warn"),
      h("span", { class: "small muted" }, ` ${source}`), extra?.reason ? h("div", { class: "small" }, extra.reason) : null);
  });
}

function mtOutput(result) {
  const labels = new Map(result.key?.expected_findings.map((row) => [row.index, row]) ?? []);
  const predictions = result.predictions;
  if (!predictions) return h("p", { class: "muted" }, "No findings were saved for this case.");
  if (!predictions.length) return h("p", { class: "muted" }, "The auditor returned no findings.");
  const missed = result.grades[0]?.matches.filter((row) => row.prediction == null) ?? [];
  return h("div", {},
    h("div", { class: "mt-cards" }, predictions.map((row, i) => h("article", { class: "mt-card", id: `prediction-${i}` },
      h("div", { class: "finding-head" }, h("span", { class: "mt-rank" }, `#${i + 1}`), severityBadge(row.severity), h("strong", {}, row.title ?? `Prediction ${i + 1}`)),
      row.description ? h("p", {}, row.description) : null,
      runEvidence(result, row.documents ?? []),
      mtVerdict(i, result.grades, labels)))),
    missed.length ? h("p", { class: "small muted" }, `Missed key items: ${missed.map((row) => labels.get(row.index)?.title ?? row.index + 1).join("; ")}`) : null);
}

function modelTraceView(result) {
  const first = result.trace?.turns?.[0]?.input;
  const prompt = result.prompt ?? (typeof first === "string" ? first : first?.prompt) ?? null;
  const steps = result.steps ?? [];
  const usage = result.usage ?? {};
  return h("section", { class: "run-card model-trace" },
    h("div", { class: "model-trace-heading" }, h("h2", {}, "Model trace"),
      h("span", { class: "model-trace-count" }, `${steps.length} ${steps.length === 1 ? "turn" : "turns"}${usage.cost_usd != null ? ` · $${usage.cost_usd.toFixed(2)}` : ""}`)),
    prompt ? mtPrompt(prompt) : h("p", { class: "muted" }, "The prompt was not saved for this case."),
    h("section", { class: "mt-section" }, h("h3", {}, "Steps"),
      steps.length ? h("div", { class: "mt-steps" }, steps.map(mtStep)) : h("p", { class: "muted" }, "No tool calls or commands were saved for this case.")),
    h("section", { class: "mt-section" }, h("h3", {}, "Final output"), mtOutput(result)),
  );
}

window.modelTraceView = modelTraceView;
window.modelTrace = { step: mtStep, output: mtOutput };

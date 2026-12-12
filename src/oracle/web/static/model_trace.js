function modelTraceValue(value) {
  if (value === null) return "null";
  if (value === undefined) return "undefined";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

function modelTracePayload(label, value, className = "") {
  return h(
    "section",
    { class: `model-trace-payload ${className}`.trim() },
    h("h4", {}, label),
    h("pre", {}, modelTraceValue(value)),
  );
}

function modelTraceInputKind(kind) {
  const labels = {
    captured: "Captured prompt",
    saved_brief: "Saved brief",
    unavailable: "Prompt unavailable",
  };
  return labels[kind] ?? "Input kind unknown";
}

function modelTraceTurn(turn, index) {
  const kind = ["captured", "saved_brief", "unavailable"].includes(turn?.input_kind)
    ? turn.input_kind
    : "unavailable";
  const stage = turn?.stage || `Stage ${index + 1}`;
  return h(
    "details",
    { class: "model-trace-turn", open: index === 0 },
    h(
      "summary",
      {},
      h("span", { class: "model-trace-stage" }, stage),
      h("span", { class: `model-trace-kind model-trace-kind-${kind}` }, modelTraceInputKind(kind)),
      turn?.model ? h("span", { class: "model-trace-model mono" }, turn.model) : null,
    ),
    h(
      "div",
      { class: "model-trace-turn-body" },
      kind === "unavailable"
        ? h("p", { class: "model-trace-notice" }, "The original prompt was not saved for this turn.")
        : null,
      h(
        "div",
        { class: "model-trace-payloads" },
        modelTracePayload("Input", turn?.input, `model-trace-input model-trace-input-${kind}`),
        modelTracePayload("Output", turn?.output, "model-trace-output"),
      ),
    ),
  );
}

function modelTraceView(trace) {
  const turns = Array.isArray(trace?.turns) ? trace.turns : [];
  return h(
    "section",
    { class: "run-card model-trace", "aria-labelledby": "model-trace-heading" },
    h(
      "div",
      { class: "model-trace-heading" },
      h("div", {},
        h("h2", { id: "model-trace-heading" }, "Model trace"),
        h("p", { class: "small muted" }, "Expand a stage to inspect the exact input and output values."),
      ),
      h("span", { class: "model-trace-count" }, `${turns.length} ${turns.length === 1 ? "stage" : "stages"}`),
    ),
    turns.length
      ? h("div", { class: "model-trace-turns" }, turns.map(modelTraceTurn))
      : h("p", { class: "muted model-trace-empty" }, "No model trace was saved for this case."),
  );
}

window.modelTraceView = modelTraceView;

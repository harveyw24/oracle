// Live chat on the Agent page. Each turn runs the harness and is saved as a run, so it opens in the same deep dive.
// Data: /api/agent/chat/{options,estimate,turns,jobs,conversations}.

const liveApi = {
  options: () => fetchJson("/api/agent/chat/options", true),
  estimate: (model, kind) => fetchJson(`/api/agent/chat/estimate?model=${encodeURIComponent(model)}&kind=${kind}`, true),
  conversation: (id) => fetchJson(`/api/agent/chat/conversations/${encodeURIComponent(id)}`, true),
  job: (id) => fetchJson(`/api/agent/chat/jobs/${id}`, true),
  async turn(body) {
    const response = await fetch("/api/agent/chat/turns", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail ?? `${response.status}`);
    return data;
  },
};

const sleepMs = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function turnCost(turn) {
  const actual = turn.actual_usd == null ? "not metered" : money(turn.actual_usd);
  return [["estimated", money(turn.estimated_usd) ?? "n/a"], ["actual", actual]];
}

function estimateLine(estimate) {
  if (!estimate) return null;
  return h("p", { class: "small ag-estimate" }, h("strong", {}, `Estimated cost of the next turn: ${money(estimate.usd) ?? "unknown"}. `), h("span", { class: "muted" }, estimate.basis));
}

async function liveView(route) {
  const options = await liveApi.options();
  const [conversationId] = route.rest;
  const existing = conversationId ? await liveApi.conversation(conversationId) : null;
  const state = { id: conversationId ?? null, turns: existing?.turns ?? [], running: false, error: null, estimate: null, traces: new Map() };
  const root = h("div", { class: "ag-chat ag-live" });
  const binderSelect = h("select", { class: "cg-select", "aria-label": "Binder", disabled: !!existing },
    options.binders.map((row) => h("option", { value: row.id, selected: row.id === (existing?.binder ?? "hard-03") }, `${row.id} · ${row.split}`)));
  const modelSelect = h("select", { class: "cg-select", "aria-label": "Model", disabled: !!existing, onchange: () => { syncHosted(); refreshEstimate(); } },
    options.models.map((row) => h("option", { value: row.id, selected: row.id === (existing?.model ?? options.default_model) }, row.label)));
  const hosted = h("input", { type: "checkbox", id: "allow-hosted", onchange: () => paint() });
  const hostedLabel = h("label", { class: "ag-hosted", for: "allow-hosted" }, hosted, " Allow hosted spend");
  const input = h("input", { type: "text", placeholder: "Ask a follow-up question about this audit", "aria-label": "Follow-up question", onkeydown: (e) => { if (e.key === "Enter") send(); } });
  const sendButton = h("button", { type: "button", class: "run-button", onclick: () => send() }, "Send");
  const thread = h("div", { class: "ag-thread" });
  const status = h("div", { class: "ag-composer-note" });
  const isHosted = () => options.models.find((row) => row.id === modelSelect.value)?.hosted;

  const modelNote = () => {
    const note = options.models.find((row) => row.id === modelSelect.value)?.note;
    return note ? h("p", { class: "small muted" }, note) : null;
  };

  function syncHosted() {
    hosted.disabled = !isHosted();
    if (!isHosted()) hosted.checked = false;
  }

  async function refreshEstimate() {
    state.estimate = await liveApi.estimate(modelSelect.value, state.turns.length ? "follow_up" : "audit");
    paint();
  }

  async function traceFor(turn) {
    const arm = `agent-v3:${modelSelect.value}`;
    if (!state.traces.has(turn.case)) state.traces.set(turn.case, await agentApi.trace(state.id, arm, turn.case));
    return { trace: state.traces.get(turn.case), selected: { run: { id: state.id }, arm: { name: arm }, binder: turn.case } };
  }

  async function paintThread() {
    const nodes = [];
    for (const turn of state.turns) {
      const { trace, selected } = await traceFor(turn);
      nodes.push(h("article", { class: "ag-bubble ag-user" }, h("div", { class: "ag-bubble-head" }, h("strong", {}, "Coordinator"), h("span", { class: "small muted" }, `turn ${turn.turn}`)),
        h("p", { class: "ag-ask" }, turn.message ?? `Audit binder ${trace.binder}: what do we need to fix before activation?`)),
        responseBubble(trace, selected, turn));
    }
    if (state.running) nodes.push(h("article", { class: "ag-bubble ag-working" }, h("p", { class: "muted" }, "Working. A local model reading a binder can take several minutes.")));
    thread.replaceChildren(...nodes);
  }

  function paint() {
    const first = !state.turns.length;
    const blocked = isHosted() && !hosted.checked;
    sendButton.textContent = first ? "Run the audit" : "Send";
    input.hidden = first;
    sendButton.disabled = state.running || blocked;
    input.disabled = state.running;
    status.replaceChildren(...[estimateLine(state.estimate), modelNote(),
      blocked ? h("p", { class: "ag-warn" }, "This model spends money or plan credits. Tick Allow hosted spend to use it.") : null,
      state.error ? h("p", { class: "bad small" }, state.error) : null].filter(Boolean));
    paintThread();
  }

  async function send() {
    const first = !state.turns.length;
    const message = input.value.trim();
    if (state.running || (!first && !message)) return;
    state.running = true;
    state.error = null;
    paint();
    try {
      const started = await liveApi.turn({ binder: binderSelect.value, model: modelSelect.value, conversation: state.id, message: first ? null : message, allow_hosted: hosted.checked });
      state.id = started.conversation;
      let job = started;
      while (job.status === "running") {
        await sleepMs(1500);
        job = await liveApi.job(started.job);
      }
      if (job.status === "error") throw new Error(job.error);
      state.turns = (await liveApi.conversation(state.id)).turns;
      if (job.turn_record.error && !state.turns.some((row) => row.case === job.turn_record.case)) throw new Error(job.turn_record.error);
      history.replaceState(null, "", agentHash("live", state.id));
      input.value = "";
    } catch (error) {
      state.error = error.message;
    }
    state.running = false;
    binderSelect.disabled = modelSelect.disabled = state.turns.length > 0;
    await refreshEstimate();
  }

  syncHosted();
  root.append(h("div", { class: "cg-toolbar" }, agentField("Binder", binderSelect), agentField("Model", modelSelect), h("div", { class: "cg-field" }, h("span", { class: "cg-field-label" }, "Hosted models"), hostedLabel),
    h("div", { class: "cg-facts" }, h("span", { class: "cg-fact" }, h("span", { class: "cg-field-label" }, "Cap per hosted turn"), h("strong", {}, money(options.cap_usd))))),
    thread, h("div", { class: "ag-composer" }, input, sendButton, status));
  await refreshEstimate();
  return root;
}

// Chat: talk to the Oracle agent about one binder. The first turn audits it; later turns resume the same session.
// Every turn is saved as a run, so "View trace" opens it on the Traces page.
// Data: /api/agent/chat/{options,estimate,turns,jobs,conversations}.

const chatApi = {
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

const SUGGESTIONS = [
  "What must we fix before activation?",
  "Who still needs training on the current protocol?",
  "Which documents expire within 90 days of activation?",
];

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function chatPage() {
  const options = await chatApi.options();
  const [route, requestedBinder] = routeParts();
  const conversationId = route === "new" ? null : route;
  const existing = conversationId ? await chatApi.conversation(conversationId).catch(() => null) : null;
  const chat = {
    id: existing ? conversationId : null,
    arm: existing?.arm,
    version: existing ? existing.agent_version : options.agent_version,
    turns: existing?.turns ?? [],
    running: false,
    pending: null,
    error: conversationId && !existing ? "This conversation could not be loaded." : null,
    estimate: null,
    traces: new Map(),
  };

  const binderId = existing?.binder ?? requestedBinder ?? options.binders[0]?.id;
  const missingBinder = !options.binders.some((row) => row.id === binderId);
  const binderSelect = h("select", { "aria-label": "Binder", onchange: paintContext },
    missingBinder ? h("option", { value: "", selected: true, disabled: true },
      existing ? `Binder ${binderId}` : "Choose a binder") : null,
    options.binders.map((row) => h("option", { value: row.id, selected: row.id === binderId }, `Binder ${row.id}`)));
  const modelSelect = h("select", { "aria-label": "Model", onchange: () => { syncHosted(); refreshEstimate(); } },
    options.models.map((row) => h("option", { value: row.id, selected: row.id === (existing?.model ?? options.default_model) }, row.label)));
  const hosted = h("input", { type: "checkbox", id: "allow-hosted", onchange: () => paint() });
  const input = h("textarea", { rows: 1, placeholder: "Ask about this binder", "aria-label": "Message",
    oninput: () => { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 180)}px`; },
    onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } } });
  const sendButton = h("button", { type: "button", class: "btn-primary chat-send", "aria-label": "Send", onclick: () => send() }, "↑");
  const thread = h("div", { class: "chat-thread" });
  const footnote = h("div", { class: "chat-foot" });
  const context = h("div", { class: "chat-context muted small", "aria-label": "Audit context" });
  const isHosted = () => options.models.find((row) => row.id === modelSelect.value)?.hosted;

  function paintContext() {
    const binder = options.binders.find((row) => row.id === binderSelect.value);
    const items = [chat.version ? h("span", {}, `Agent ${chat.version}`) : null];
    if (binder) {
      items.push(h("span", {}, "Planned activation ", h("time", { datetime: binder.activation }, binder.activation)));
      items.push(h("a", { href: binderHash(binder.id) }, "Open binder"));
    } else if (requestedBinder || existing) {
      items.push(h("span", {}, "This binder is unavailable in the current dataset."));
    }
    context.replaceChildren(...items.filter(Boolean));
    sendButton.disabled = chat.running || !binder || (isHosted() && !hosted.checked);
  }

  function syncHosted() {
    hosted.disabled = !isHosted();
    if (!isHosted()) hosted.checked = false;
  }

  async function refreshEstimate() {
    chat.estimate = await chatApi.estimate(modelSelect.value, chat.turns.length ? "follow_up" : "audit");
    paint();
  }

  async function traceFor(turn) {
    if (!chat.arm) return null;
    if (!chat.traces.has(turn.case)) {
      chat.traces.set(turn.case, await agentApi.trace(chat.id, chat.arm, turn.case).catch(() => null));
    }
    return chat.traces.get(turn.case);
  }

  function userBubble(text) {
    return h("div", { class: "chat-row user" }, h("div", { class: "bubble user" }, prose(text)));
  }

  function answerBubble(turn, trace) {
    const issues = trace?.output.findings ?? [];
    const facts = [turn.wall_seconds != null ? seconds(turn.wall_seconds) : null, turn.actual_usd != null ? money(turn.actual_usd) : null,
      turn.model_calls ? `${turn.model_calls} model calls` : null].filter(Boolean).join(" · ");
    return h("div", { class: "chat-row assistant" },
      h("div", { class: "chat-avatar", "aria-hidden": "true" }),
      h("div", { class: "chat-answer" },
        turn.error && !trace ? h("p", { class: "notice notice-warn" }, turn.error) : null,
        trace?.reply || turn.reply ? prose(trace?.reply ?? turn.reply) : issues.length ? h("p", {}, `${issues.length} issue${issues.length === 1 ? "" : "s"} to fix before activation, most urgent first.`) : null,
        issues.length && turn.turn === 1 ? h("ol", { class: "issue-list" }, issues.map((issue, i) => issueRow(issue, i, trace.binder))) : null,
        h("div", { class: "chat-meta" }, h("span", { class: "muted small" }, facts),
          chat.arm ? h("a", { class: "btn btn-sm btn-ghost", href: traceHash(chat.id, chat.arm, turn.case) }, "View trace →") : null)));
  }

  async function paintThread() {
    const nodes = [];
    for (const turn of chat.turns) {
      const trace = await traceFor(turn);
      nodes.push(userBubble(turn.message ?? `Audit binder ${existing?.binder ?? binderSelect.value}. What must we fix before activation?`), answerBubble(turn, trace));
    }
    if (chat.pending) nodes.push(userBubble(chat.pending), h("div", { class: "chat-row assistant" }, h("div", { class: "chat-avatar working", "aria-hidden": "true" }),
      h("div", { class: "chat-answer muted" }, chat.turns.length ? "Thinking…" : "Reading the binder. A first audit takes a few minutes.")));
    if (!nodes.length) {
      nodes.push(h("div", { class: "chat-empty" }, h("div", { class: "chat-logo", "aria-hidden": "true" }), h("h1", {}, "Ask Oracle about a binder"),
        h("p", { class: "muted" }, "The first message audits the binder. Follow-ups continue the same session, so the agent remembers what it read."),
        h("div", { class: "chat-suggestions" }, SUGGESTIONS.map((text) => h("button", { type: "button", onclick: () => { input.value = text; send(); } }, text)))));
    }
    thread.replaceChildren(...nodes);
    thread.scrollTop = thread.scrollHeight;
  }

  function paint() {
    paintContext();
    input.disabled = chat.running;
    binderSelect.disabled = modelSelect.disabled = chat.turns.length > 0 || chat.running;
    const estimate = chat.estimate;
    footnote.replaceChildren(...[
      isHosted() ? h("label", { class: "chat-hosted", for: "allow-hosted" }, hosted, ` Allow hosted spend (cap ${money(options.cap_usd)} per turn)`) : h("span", {}, "Runs locally. No charge."),
      isHosted() && estimate?.usd != null ? h("span", { title: estimate.basis }, `Next turn about ${money(estimate.usd)}`) : null,
      chat.error ? h("span", { class: "chat-error" }, chat.error) : null].filter(Boolean));
    paintThread();
  }

  async function send() {
    const message = input.value.trim();
    if (sendButton.disabled || (chat.turns.length && !message)) return;
    chat.running = true;
    chat.error = null;
    chat.pending = message || `Audit binder ${binderSelect.value}. What must we fix before activation?`;
    input.value = "";
    paint();
    try {
      const started = await chatApi.turn({ binder: binderSelect.value, model: modelSelect.value, conversation: chat.id, message: message || null, allow_hosted: hosted.checked });
      chat.id = started.conversation;
      let job = started;
      while (job.status === "running") {
        await pause(1500);
        job = await chatApi.job(started.job);
      }
      if (job.status === "error") throw new Error(job.error);
      const saved = await chatApi.conversation(chat.id);
      chat.turns = saved.turns;
      chat.arm = saved.arm;
      chat.version = saved.agent_version;
      if (page.isConnected) history.replaceState(null, "", `#/chat/${encodeURIComponent(chat.id)}`);
    } catch (error) {
      chat.error = error.message;
      input.value = message;
    }
    chat.running = false;
    chat.pending = null;
    await refreshEstimate();
  }

  syncHosted();
  const page = h("div", { class: "chat" },
    h("div", { class: "chat-bar" }, binderSelect, modelSelect, context,
      h("a", { class: "btn", href: "#/chat", onclick: () => setTimeout(render) }, "New chat")),
    thread,
    h("div", { class: "chat-composer" }, h("div", { class: "chat-box" }, input, sendButton), footnote));
  await refreshEstimate();
  return page;
}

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
  "Is every sub-investigator on the 1572 trained and delegated?",
  "Which documents expire within 90 days of activation?",
];

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function chatPage() {
  const options = await chatApi.options();
  const [conversationId] = routeParts();
  const existing = conversationId ? await chatApi.conversation(conversationId).catch(() => null) : null;
  const chat = { id: existing ? conversationId : null, turns: existing?.turns ?? [], running: false, pending: null, error: null, estimate: null, traces: new Map() };

  const binders = existing && !options.binders.some((row) => row.id === existing.binder) ? [{ id: existing.binder }, ...options.binders] : options.binders;
  const binderSelect = h("select", { "aria-label": "Binder" },
    binders.map((row) => h("option", { value: row.id, selected: row.id === (existing?.binder ?? options.binders[0]?.id) }, `Binder ${row.id}`)));
  const modelSelect = h("select", { "aria-label": "Model", onchange: () => { syncHosted(); refreshEstimate(); } },
    options.models.map((row) => h("option", { value: row.id, selected: row.id === (existing?.model ?? options.default_model) }, row.label)));
  const hosted = h("input", { type: "checkbox", id: "allow-hosted", onchange: () => paint() });
  const input = h("textarea", { rows: 1, placeholder: "Ask about this binder", "aria-label": "Message",
    oninput: () => { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 180)}px`; },
    onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } } });
  const sendButton = h("button", { type: "button", class: "btn-primary chat-send", "aria-label": "Send", onclick: () => send() }, "↑");
  const thread = h("div", { class: "chat-thread" });
  const footnote = h("div", { class: "chat-foot" });
  const isHosted = () => options.models.find((row) => row.id === modelSelect.value)?.hosted;

  function syncHosted() {
    hosted.disabled = !isHosted();
    if (!isHosted()) hosted.checked = false;
  }

  async function refreshEstimate() {
    chat.estimate = await chatApi.estimate(modelSelect.value, chat.turns.length ? "follow_up" : "audit");
    paint();
  }

  async function traceFor(turn) {
    const arm = `agent-v3:${modelSelect.value}`;
    if (!chat.traces.has(turn.case)) chat.traces.set(turn.case, await agentApi.trace(chat.id, arm, turn.case).catch(() => null));
    return { trace: chat.traces.get(turn.case), arm };
  }

  function userBubble(text) {
    return h("div", { class: "chat-row user" }, h("div", { class: "bubble user" }, prose(text)));
  }

  function answerBubble(turn, trace, arm) {
    const issues = trace?.output.findings ?? [];
    const facts = [turn.wall_seconds != null ? seconds(turn.wall_seconds) : null, turn.actual_usd != null ? money(turn.actual_usd) : null,
      turn.model_calls ? `${turn.model_calls} model calls` : null].filter(Boolean).join(" · ");
    return h("div", { class: "chat-row assistant" },
      h("div", { class: "chat-avatar", "aria-hidden": "true" }),
      h("div", { class: "chat-answer" },
        turn.error && !trace ? h("p", { class: "notice notice-warn" }, turn.error) : null,
        trace?.reply ? prose(trace.reply) : issues.length ? h("p", {}, `${issues.length} issue${issues.length === 1 ? "" : "s"} to fix before activation, most urgent first.`) : null,
        issues.length && turn.turn === 1 ? h("ol", { class: "issue-list" }, issues.map((issue, i) => issueRow(issue, i, trace.binder))) : null,
        h("div", { class: "chat-meta" }, h("span", { class: "muted small" }, facts),
          h("a", { class: "btn btn-sm btn-ghost", href: traceHash(chat.id, arm, turn.case) }, "View trace →"))));
  }

  async function paintThread() {
    const nodes = [];
    for (const turn of chat.turns) {
      const { trace, arm } = await traceFor(turn);
      nodes.push(userBubble(turn.message ?? `Audit binder ${existing?.binder ?? binderSelect.value}. What must we fix before activation?`), answerBubble(turn, trace, arm));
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
    const blocked = isHosted() && !hosted.checked;
    sendButton.disabled = chat.running || blocked;
    input.disabled = chat.running;
    binderSelect.disabled = modelSelect.disabled = chat.turns.length > 0 || chat.running;
    const estimate = chat.estimate;
    footnote.replaceChildren(...[
      isHosted() ? h("label", { class: "chat-hosted", for: "allow-hosted" }, hosted, ` Allow hosted spend (cap ${money(options.cap_usd)} per turn)`) : h("span", {}, "Runs locally. No charge."),
      estimate?.usd != null ? h("span", { title: estimate.basis }, `Next turn about ${money(estimate.usd)}`) : null,
      chat.error ? h("span", { class: "chat-error" }, chat.error) : null].filter(Boolean));
    paintThread();
  }

  async function send() {
    const message = input.value.trim();
    if (chat.running || (chat.turns.length && !message)) return;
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
      chat.turns = (await chatApi.conversation(chat.id)).turns;
      history.replaceState(null, "", `#/chat/${encodeURIComponent(chat.id)}`);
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
    h("div", { class: "chat-bar" }, binderSelect, modelSelect, h("a", { class: "btn btn-sm", href: "#/chat", onclick: () => setTimeout(render) }, "New chat")),
    thread,
    h("div", { class: "chat-composer" }, h("div", { class: "chat-box" }, input, sendButton), footnote));
  await refreshEstimate();
  return page;
}

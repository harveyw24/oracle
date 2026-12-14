const CHAT_PROMPTS = {
  audit: [
    "What must we fix before activation?",
    "Which documents expire soon?",
    "Who is the principal investigator?",
    "Which protocol version did the IRB approve?",
  ],
  followUp: [
    "What should we do first?",
    "Show me the supporting documents.",
    "Who is on the delegation log?",
  ],
};

const chatSessions = new Map();

function toast(text) {
  document.querySelector(".toast")?.remove();
  const close = h("button", { type: "button", class: "toast-close", "aria-label": "Dismiss", onclick: () => note.remove() }, "×");
  const note = h("div", { class: "toast", role: "status" }, h("span", {}, text), close);
  document.body.append(note);
  setTimeout(() => note.remove(), 9000);
}

function hostedToast(model, cap) {
  const spend = model.id.startsWith("codex:") ? "hosted plan credits" : `hosted API spend (cap ${money(cap)} per turn)`;
  toast(`${model.name} uses ${spend}. Choosing it allows that for this conversation.`);
}

async function chatRequest(path, dataset, body, method = body ? "POST" : "GET") {
  const url = new URL(`/api/agent/chat/${path}`, location.origin);
  if (dataset) url.searchParams.set("dataset", dataset);
  const response = await fetch(url, body ? {
    method,
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  } : { method, cache: "no-store" }).catch(() => {
    throw new Error("The Oracle server could not be reached. It may be restarting. Try again in a moment.");
  });
  const data = await response.json().catch(() => null);
  if (response.ok && data) return data;
  const message = typeof data?.detail === "string" ? data.detail : `Chat request failed (${response.status}).`;
  throw Object.assign(new Error(message), { status: response.status });
}

function chatStorage(dataset, value) {
  const key = `oracle.chat.${dataset || "default"}`;
  try {
    if (value) sessionStorage.setItem(key, JSON.stringify(value));
    else return JSON.parse(sessionStorage.getItem(key));
  } catch {
    return null;
  }
}

function chatSession(dataset, route, binder, options) {
  const active = chatSessions.get(dataset);
  const stored = active ?? chatStorage(dataset);
  if (active && route !== "new" && (!route || route === active.id)) return active;
  const restore = route !== "new" && (!route || route === stored?.id) ? stored : null;
  const session = {
    id: route && route !== "new" ? route : restore?.id ?? null,
    binder: binder ?? restore?.binder ?? "",
    model: restore?.model ?? options.default_model,
    version: restore?.version ?? options.agent_version,
    draft: restore?.draft ?? "",
    pending: restore?.pending ?? null,
    error: restore?.error ?? null,
    turns: [],
    arm: null,
  };
  chatSessions.set(dataset, session);
  return session;
}

function chatSave(dataset, session) {
  if (chatSessions.get(dataset) !== session) return;
  const { id, binder, model, version, draft, pending, error } = session;
  const job = pending && { turn: pending.turn, message: pending.message, id: pending.id };
  chatStorage(dataset, { id, binder, model, version, draft, pending: job, error });
}

function chatMenu({ label, name, rows: source, onSelect, onDelete = null, icon = null, placement = "above", empty = "Nothing to choose" }) {
  const current = h("span", { class: "chat-menu-current" });
  const button = h("button", {
    type: "button", class: icon ? "chat-icon-button" : "chat-menu-button", "aria-haspopup": "listbox",
    "aria-expanded": "false", ...(icon ? { "aria-label": label, title: label } : {}),
    onclick: () => (list.hidden ? open() : close()),
    onkeydown: (event) => {
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
      event.preventDefault();
      open();
    },
  }, icon ?? [current, h("span", { class: "chat-menu-caret", "aria-hidden": "true" })]);
  const list = h("ul", {
    class: `chat-menu-list chat-menu-${placement}`, role: "listbox", "aria-label": label, tabindex: -1, hidden: true,
    onkeydown: (event) => {
      const moves = { ArrowDown: active + 1, ArrowUp: active - 1, Home: 0, End: rows.length - 1 };
      if (!rows.length && event.key !== "Escape" && event.key !== "Tab") return event.preventDefault();
      if (event.key in moves) highlight(Math.max(0, Math.min(rows.length - 1, moves[event.key])));
      else if (onDelete && event.key === "Delete" && rows[active]?.deletable) confirming(rows[active], true);
      else if (event.key === "Escape" && rows[active]?.confirming) confirming(rows[active], false);
      else if (event.key === "Enter" && rows[active]?.confirming) remove(rows[active]);
      else if (event.key === "Enter" || event.key === " ") choose(rows[active].id);
      else if (event.key === "Escape") close();
      else if (event.key === "Tab") close(false);
      else return;
      event.preventDefault();
    },
  });
  const root = h("div", { class: "chat-menu", onfocusout: (event) => { if (!root.contains(event.relatedTarget)) close(false); } },
    button, list);
  const idPrefix = `chat-menu-${label.toLowerCase().replace(/\W+/g, "-")}`;
  let rows = typeof source === "function" ? [] : source;
  let selected = null;
  let active = 0;

  function draw() {
    if (!rows.length) {
      list.replaceChildren(h("li", { class: "chat-menu-empty", role: "option", "aria-disabled": "true" }, empty));
      return;
    }
    list.replaceChildren(...rows.map((row, index) => h("li", {
      id: `${idPrefix}-${index}`, role: "option", class: "chat-menu-option", "aria-selected": String(row.id === selected),
      onmousedown: (event) => event.preventDefault(),
      onmousemove: () => highlight(index),
      onclick: () => (row.confirming ? null : choose(row.id)),
      ...(row.disabled ? { "aria-disabled": "true", class: "chat-menu-option disabled" } : {}),
    }, h("span", { class: "chat-menu-option-name" }, row.name,
      row.badge ? h("span", { class: "chat-menu-badge" }, row.badge) : null),
    row.detail ? h("span", { class: "chat-menu-option-detail" }, row.detail) : null,
    onDelete && row.deletable && !row.confirming ? h("button", {
      type: "button", class: "chat-menu-delete", "aria-label": `Delete chat: ${row.name}`, title: "Delete this chat",
      onclick: (event) => { event.stopPropagation(); confirming(row, true); },
    }, "×") : null,
    row.confirming ? h("span", { class: "chat-menu-confirm", role: "alert" },
      h("span", {}, "Delete this chat for good?"),
      h("button", { type: "button", class: "btn btn-sm chat-menu-confirm-yes", onclick: (event) => { event.stopPropagation(); remove(row); } }, "Delete"),
      h("button", { type: "button", class: "btn btn-sm", onclick: (event) => { event.stopPropagation(); confirming(row, false); } }, "Cancel")) : null,
    row.error ? h("span", { class: "chat-menu-error", role: "alert" }, row.error) : null)));
  }

  function confirming(row, on) {
    row.confirming = on;
    row.error = null;
    draw();
    highlight(rows.indexOf(row));
  }

  async function remove(row) {
    row.confirming = false;
    try {
      await onDelete(row.id);
      rows = rows.filter((candidate) => candidate !== row);
      active = Math.min(active, Math.max(0, rows.length - 1));
      draw();
      if (rows.length) highlight(active);
    } catch (error) {
      row.error = error.message;
      draw();
    }
  }

  function highlight(index) {
    active = index;
    [...list.children].forEach((item, at) => item.classList.toggle("active", at === index));
    list.setAttribute("aria-activedescendant", `${idPrefix}-${index}`);
    list.children[index]?.scrollIntoView({ block: "nearest" });
  }

  async function open() {
    if (button.disabled) return;
    if (typeof source === "function") {
      try {
        rows = await source();
      } catch {
        rows = [];
      }
    }
    draw();
    list.hidden = false;
    button.setAttribute("aria-expanded", "true");
    if (rows.length) highlight(Math.max(0, rows.findIndex((row) => row.id === selected)));
    list.focus();
  }

  function close(focusButton = true) {
    if (list.hidden) return;
    list.hidden = true;
    button.setAttribute("aria-expanded", "false");
    if (focusButton) button.focus();
  }

  function choose(id) {
    if (rows.find((row) => row.id === id)?.disabled) return;
    close();
    if (id !== selected) onSelect(id);
  }

  return {
    root,
    set(id, disabled) {
      selected = id;
      const row = rows.find((candidate) => candidate.id === id);
      current.textContent = row ? row.short ?? row.name : `${name} unavailable`;
      button.disabled = disabled;
      button.setAttribute("aria-label", row ? `${name}: ${row.name}` : `${name} unavailable`);
      button.title = row ? [row.name, row.detail].filter(Boolean).join(" · ") : `${name} unavailable`;
      if (disabled) close(false);
    },
    mark(id) {
      selected = id;
    },
  };
}

function chatIcon(paths) {
  return svg("svg", { viewBox: "0 0 20 20", width: 18, height: 18, fill: "none", stroke: "currentColor", "stroke-width": 1.6,
    "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" }, paths.map((d) => svg("path", { d })));
}

function chatWhen(seconds) {
  const date = new Date(seconds * 1000);
  const sameDay = date.toDateString() === new Date().toDateString();
  return sameDay
    ? date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
    : date.toLocaleDateString([], { month: "short", day: "numeric" });
}

function chatAvatar() {
  return h("span", { class: "chat-avatar", "aria-hidden": "true" });
}

function chatMessage(text) {
  return h("article", { class: "chat-user", "aria-label": "Your message" }, h("div", { class: "bubble user" }, text));
}

function duration(value) {
  const whole = Math.floor(value);
  return whole < 60 ? `${whole}s` : `${Math.floor(whole / 60)}m ${String(whole % 60).padStart(2, "0")}s`;
}

function chatActivity() {
  const list = h("ol", { class: "chat-activity-list" });
  const countLabel = h("span", { class: "muted" });
  const content = h("details", { class: "chat-activity", hidden: true },
    h("summary", {}, "Activity", countLabel), list);
  const rows = new Map();
  function update(events) {
    content.hidden = !events.length;
    const label = `${events.length} ${events.length === 1 ? "step" : "steps"}`;
    if (countLabel.textContent !== label) countLabel.textContent = label;
    const ids = new Set(events.map((event) => event.id));
    for (const [id, row] of rows) {
      if (ids.has(id)) continue;
      row.item.remove();
      rows.delete(id);
    }
    for (const event of events) {
      let row = rows.get(event.id);
      if (!row) {
        const label = h("span", {});
        const time = h("span", { class: "chat-activity-time" });
        const item = h("li", { "data-kind": event.kind }, label, time);
        row = { item, label, time };
        rows.set(event.id, row);
        list.append(item);
      }
      if (row.label.textContent !== event.label) row.label.textContent = event.label;
      const elapsed = event.elapsed_seconds != null ? seconds(event.elapsed_seconds) : "";
      if (row.time.textContent !== elapsed) row.time.textContent = elapsed;
    }
  }
  return { content, update };
}

const FINDINGS_SHOWN = 5;

function chatFindings(findings, binder) {
  const rows = findings.map((issue, i) => issueRow(issue, i, binder));
  const list = h("ol", { class: "issue-list" }, rows.slice(0, FINDINGS_SHOWN));
  if (rows.length <= FINDINGS_SHOWN) return list;
  let all = false;
  const toggle = h("button", { type: "button", class: "btn btn-sm chat-findings-more", "aria-expanded": "false" });
  const paint = () => {
    list.replaceChildren(...(all ? rows : rows.slice(0, FINDINGS_SHOWN)));
    toggle.textContent = all ? "Show less" : `Show ${rows.length - FINDINGS_SHOWN} more`;
    toggle.setAttribute("aria-expanded", String(all));
  };
  toggle.addEventListener("click", () => { all = !all; paint(); if (!all) list.closest(".chat-findings")?.scrollIntoView({ block: "nearest" }); });
  paint();
  return h("div", { class: "chat-findings-list" }, list, toggle);
}

function chatSavedFindings(id, arm, turn, binder, reply) {
  const body = h("div", { class: "chat-findings-body" });
  const details = h("details", { class: "chat-findings" },
    h("summary", {}, turn.issues ? `Ranked findings (${turn.issues})` : "Saved answer"), body);
  let loaded = false;
  async function read() {
    if (!details.open || loaded) return;
    loaded = true;
    body.replaceChildren(h("p", { class: "muted small", role: "status" }, "Loading saved findings…"));
    try {
      const trace = await agentApi.trace(id, arm, turn.case);
      const findings = trace.output?.findings ?? [];
      if (!turn.reply && trace.reply) reply.replaceChildren(renderChatMarkdown(trace.reply, binder));
      body.replaceChildren(findings.length ? chatFindings(findings, binder) : h("p", { class: "muted small" }, "No findings in this turn."));
    } catch {
      body.replaceChildren(h("p", { role: "status" }, "The saved answer could not be loaded."),
        h("button", { type: "button", class: "btn btn-sm", onclick: () => { loaded = false; read(); } }, "Try again"));
    }
  }
  details.addEventListener("toggle", read);
  return details;
}

function chatAnswer(session, turn, activity) {
  const reply = h("div", {},
    turn.reply ? renderChatMarkdown(turn.reply, session.binder) : null);
  const findings = turn.findings?.length
    ? h("section", { class: "chat-findings chat-findings-card", "aria-label": "Ranked findings" },
      h("h3", { class: "chat-findings-title" }, "Ranked findings", h("span", { class: "chat-findings-count" }, String(turn.findings.length))),
      h("div", { class: "chat-findings-body" }, chatFindings(turn.findings, session.binder)))
    : !turn.findings && (turn.issues || !turn.reply) && session.arm
      ? chatSavedFindings(session.id, session.arm, turn, session.binder, reply) : null;
  if (!turn.reply && !findings && !turn.error) {
    reply.append(h("p", {}, "No findings were returned."));
  }
  const facts = [
    seconds(turn.wall_seconds),
    turn.actual_usd > 0 ? money(turn.actual_usd) : null,
    turn.model_calls ? `${turn.model_calls} model ${turn.model_calls === 1 ? "call" : "calls"}` : null,
  ].filter(Boolean).join(" · ");
  return h("article", { class: "chat-answer", "aria-label": "Assistant reply" },
    activity,
    turn.error ? h("p", { class: "notice notice-warn" }, turn.error) : null,
    reply,
    findings,
    h("div", { class: "chat-meta" },
      facts ? h("span", { class: "muted small" }, facts) : null,
      session.arm ? h("a", { href: traceHash(session.id, session.arm, turn.case) }, "View trace ↗") : null));
}

async function chatPage() {
  const viewVersion = renderVersion;
  let viewHash = location.hash;
  let route = null;
  let requestedBinder = null;
  let routeError = null;
  try {
    [route, requestedBinder] = routeParts();
  } catch {
    route = "new";
    routeError = { text: "This chat link could not be read." };
  }
  const cookie = document.cookie.split("; ").find((part) => part.startsWith("dataset="));
  const options = await chatRequest("options");
  if (viewVersion !== renderVersion) return h("div");
  const dataset = options.dataset ?? cookie?.slice("dataset=".length) ?? "";
  const session = chatSession(dataset, route, requestedBinder, options);
  const binders = new Map(options.binders.map((row) => [row.id, row]));
  const models = new Map(options.models.map((row) => [row.id, row]));
  const versions = new Map(options.versions.map((row) => [row.id, row]));
  const request = (path, body, method) => chatRequest(path, dataset, body, method);
  const readConversation = () => request(`conversations/${encodeURIComponent(session.id)}`);
  const save = () => chatSave(dataset, session);
  let conversationUnavailable = false;
  let estimateVersion = 0;
  let waitingFor = null;
  let activityTurn = null;
  let completedActivity = null;

  if (session.id) {
    try {
      const saved = await readConversation();
      if (viewVersion !== renderVersion) return h("div");
      if (!binders.has(saved.binder)) throw Object.assign(new Error(), { status: 404 });
      applyConversation(saved);
      if (!session.pending && session.error?.reconnect) session.error = null;
      if (!saved.active_job && session.pending && !session.sending && !session.pending.id) {
        failTurn("The request was interrupted. Reload this chat to see whether the turn finished before you retry.");
      }
    } catch (error) {
      if (viewVersion !== renderVersion) return h("div");
      if (error.status === 404) {
        const draft = session.draft || session.pending?.message || "";
        Object.assign(session, {
          id: null, turns: [], pending: null, arm: null, draft, version: options.agent_version,
          error: { text: "This conversation is unavailable in the current dataset." },
        });
      } else {
        conversationUnavailable = true;
        session.error = { text: "The conversation could not be loaded.", reconnect: true };
      }
    }
  } else if (session.pending && !session.sending) {
    failTurn("The request was interrupted. Reload this chat to see whether the turn finished before you retry.");
  }
  if (routeError) session.error = routeError;
  if (!session.id && session.binder && !binders.has(session.binder)) {
    session.binder = "";
    session.error ??= { text: "This binder is unavailable in the current dataset. Choose another binder to continue." };
  }
  if (!session.id && !models.get(session.model)?.available) session.model = options.default_model;
  if (!session.id && !versions.has(session.version)) session.version = options.agent_version;
  save();

  const binderPicker = h("button", {
    type: "button", class: "chat-menu-button chat-binder-required", "aria-haspopup": "dialog", "aria-required": "true",
    "aria-describedby": "chat-binder-need",
    onclick: () => openChatBinderPicker({
      binders: options.binders, selected: session.binder, opener: binderPicker,
      onSelect: (id) => {
        session.binder = id;
        session.error = null;
        save();
        paintControls();
        paintError();
        warmBinder();
      },
    }),
  }, h("span", { class: "chat-menu-current" }, "Choose a binder"),
  h("span", { class: "chat-menu-caret", "aria-hidden": "true" }));
  const binderLabel = h("span", { class: "chat-binder-label" });
  const binderChip = h("button", {
    type: "button", class: "chat-binder-chip", "aria-haspopup": "dialog",
    onclick: () => openChatBinderPreview({ binder: binders.get(session.binder), opener: binderChip }),
  }, h("span", { class: "file-icon file-icon-folder", "aria-hidden": "true" }), binderLabel);
  const binderClear = h("button", {
    type: "button", class: "chat-binder-clear", "aria-label": "Remove binder", title: "Remove binder",
    onclick: () => {
      session.binder = "";
      session.error = null;
      save();
      paintControls();
      paintError();
      binderPicker.focus();
    },
  }, h("span", { "aria-hidden": "true" }, "×"));
  const binderRow = h("div", { class: "chat-binder-row", hidden: true, "data-ui-allow": "control-heights" }, binderChip, binderClear);
  const versionMenu = chatMenu({
    label: "Agent versions", name: "Agent",
    rows: options.versions.map((row) => ({
      id: row.id, short: `Agent ${row.id}`, name: row.id, detail: row.title, badge: row.production ? "Production" : null,
    })),
    onSelect: (id) => choose({ version: id }),
  });
  const modelMenu = chatMenu({
    label: "Models", name: "Model", onSelect: (id) => choose({ model: id }),
    rows: options.models.map((row) => (row.available ? row : { ...row, detail: row.enable, disabled: true })),
  });
  const activation = h("time");
  const activationContext = h("span", { class: "chat-context" }, "Planned activation ", activation);
  const estimate = h("span", { class: "chat-estimate", hidden: true });
  const unavailable = h("span", { class: "chat-unavailable", role: "status", hidden: true });
  const binderHint = h("span", { class: "chat-hint", id: "chat-binder-need", role: "status", hidden: true }, "Choose a binder to start the audit");
  const sendWhy = h("span", { class: "chat-send-why", id: "chat-send-why" });
  const errorBox = h("div", { class: "chat-error-box", hidden: true });
  const errorText = h("span", { role: "status" });
  const retry = h("button", { type: "button", class: "btn btn-sm", onclick: () => retryTurn() });
  errorBox.append(errorText, retry);
  const input = h("textarea", {
    rows: 1, "aria-label": "Message", oninput: updateDraft,
    onkeydown: (event) => {
      if (event.key !== "Enter" || event.shiftKey || event.isComposing || event.keyCode === 229) return;
      event.preventDefault();
      send();
    },
  });
  input.value = session.draft;
  const sendButton = h("button", { type: "submit", class: "btn-primary chat-send", "aria-label": "Send", "aria-describedby": "chat-send-why" },
    h("span", { "aria-hidden": "true" }, "↑"));
  const sendWrap = h("span", { class: "chat-send-wrap" }, sendButton, sendWhy);
  const stateLine = h("p", { class: "chat-state", role: "status" });
  const followUp = chatPrompts(CHAT_PROMPTS.followUp, "Suggested follow-up questions");
  const empty = h("div", { class: "chat-empty" }, chatAvatar(),
    h("h2", {}, "Ask about a binder"),
    h("p", {}, "Choose a binder and ask about activation readiness or anything in its documents."),
    chatPrompts(CHAT_PROMPTS.audit, "Suggested questions"));
  const historyList = h("div", { class: "chat-history" });
  const pendingList = h("div", { class: "chat-pending" });
  const thread = h("div", { class: "chat-thread", "aria-label": "Conversation", tabindex: 0 },
    h("div", { class: "chat-stage" }, empty, historyList, pendingList, followUp));
  const historyMenu = chatMenu({
    label: "Chat history", name: "Chat", placement: "below", empty: "No saved chats on this dataset yet",
    icon: chatIcon(["M3.5 10a6.5 6.5 0 1 0 1.9-4.6", "M3.5 3.5v3h3", "M10 6.5V10l2.5 1.5"]),
    rows: async () => (await request("conversations")).map((row) => ({
      id: row.id,
      name: row.title,
      badge: row.example ? "Example" : null,
      deletable: !row.example,
      detail: [`Binder ${row.binder}`, `Agent ${row.agent_version}`, models.get(row.model)?.name ?? row.model,
        `${row.turns} ${row.turns === 1 ? "turn" : "turns"}`, chatWhen(row.updated)].join(" · "),
    })),
    onSelect: (id) => { location.hash = `#/chat/${encodeURIComponent(id)}`; },
    onDelete: async (id) => {
      await request(`conversations/${encodeURIComponent(id)}`, null, "DELETE");
      if (id === session.id) newChat();
    },
  });
  const newButton = h("button", {
    type: "button", class: "chat-icon-button chat-new", "aria-label": "New chat", title: "New chat", onclick: () => newChat(),
  }, chatIcon(["M15 10.5V15a1.5 1.5 0 0 1-1.5 1.5h-8A1.5 1.5 0 0 1 4 15V7a1.5 1.5 0 0 1 1.5-1.5H10", "M13.5 3.5l3 3-6 6H7.5v-3z"]));
  const page = h("section", { class: "chat", "aria-label": "Binder chat" },
    h("div", { class: "chat-actions" }, historyMenu.root, newButton),
    thread,
    h("div", { class: "chat-composer" }, errorBox,
      h("form", { class: "chat-box", onsubmit: (event) => { event.preventDefault(); send(); } },
        input,
        h("div", { class: "chat-tools" }, binderPicker, binderRow, versionMenu.root, modelMenu.root, sendWrap)),
      h("div", { class: "chat-foot" }, binderHint, activationContext, estimate, unavailable)));
  let lastAnswer = null;
  let renderedTurns = 0;

  function mounted() {
    return page.isConnected && renderVersion === viewVersion && location.hash === viewHash && chatSessions.get(dataset) === session;
  }

  function updateHash() {
    const nextHash = session.id ? `#/chat/${encodeURIComponent(session.id)}` : "#/chat";
    if (viewHash !== nextHash) {
      history.replaceState(null, "", nextHash);
      viewHash = nextHash;
    }
  }

  function warmBinder() {
    if (session.binder && !session.id) request(`binders/${encodeURIComponent(session.binder)}/prepare`, {}).catch(() => {});
  }

  function choose(change) {
    const picked = models.get(change.model);
    if (picked?.hosted && picked.available && change.model !== session.model) hostedToast(picked, options.cap_usd);
    if (session.id) {
      const next = chatSession(dataset, "new", session.binder, options);
      Object.assign(next, change, { draft: session.draft });
      chatSave(dataset, next);
      if (location.hash === "#/chat") render();
      else location.hash = "#/chat";
      return;
    }
    Object.assign(session, change, { error: null });
    save();
    paintControls();
    paintError();
    refreshEstimate();
  }

  function paintControls() {
    const binder = binders.get(session.binder);
    const model = models.get(session.model);
    const follow = Boolean(session.turns.length);
    const locked = Boolean(session.id || session.pending || conversationUnavailable);
    const frozen = Boolean(session.pending || conversationUnavailable);
    historyMenu.mark(session.id);
    versionMenu.set(session.version, frozen);
    modelMenu.set(session.model, frozen);
    if (session.id && !frozen) {
      modelMenu.root.firstElementChild.title += " · choosing another starts a new chat";
      versionMenu.root.firstElementChild.title += " · choosing another starts a new chat";
    }
    binderPicker.disabled = locked || !options.binders.length;
    binderPicker.title = options.binders.length ? "A binder is required to start" : "No binders available";
    binderPicker.hidden = Boolean(binder);
    binderRow.hidden = !binder;
    binderChip.hidden = !binder;
    binderClear.hidden = locked;
    binderLabel.textContent = binder ? `Binder ${binder.id}` : "";
    binderChip.title = binder ? `Browse documents in ${binderLabel.textContent}${locked ? ". Start a new chat to change binders" : ""}` : "";
    activationContext.hidden = !binder?.activation;
    activation.textContent = binder?.activation ?? "";
    activation.dateTime = binder?.activation ?? "";
    const ready = Boolean(model?.available);
    binderHint.hidden = Boolean(binder) || Boolean(session.id) || !ready;
    unavailable.hidden = ready;
    unavailable.textContent = ready ? "" : options.models.some((row) => row.available)
      ? `${model?.name ?? "This model"} is unavailable. ${model?.enable ?? "Choose another model."}`
      : window.ORACLE_STATIC ? "Chat needs the local server."
      : "No chat model is available. Set ANTHROPIC_API_KEY and restart to chat. Saved examples are read-only.";
    page.querySelectorAll(".chat-suggestions button").forEach((button) => { button.disabled = !ready; });
    input.disabled = conversationUnavailable || !ready;
    input.placeholder = ready ? (follow ? "Ask a follow-up" : "Ask about activation readiness") : "Chat is unavailable";
    paintComposer();
  }

  function paintComposer() {
    const available = binders.has(session.binder) && models.get(session.model)?.available && versions.has(session.version);
    sendButton.disabled = !available || conversationUnavailable || Boolean(session.pending) || !session.draft.trim();
    const why = !sendButton.disabled ? "Send"
      : !binders.has(session.binder) ? "Choose a binder to start"
      : session.pending ? "Waiting for the answer"
      : !models.get(session.model)?.available ? "Chat is unavailable"
      : !session.draft.trim() ? "Type a message to send" : "Send is unavailable";
    sendWhy.textContent = why;
    sendWrap.title = why;
  }

  function paintError() {
    const error = session.error;
    errorBox.hidden = !error;
    errorText.textContent = error?.text ?? "";
    retry.hidden = !(error?.reconnect || error?.message != null);
    retry.textContent = error?.reconnect ? "Reconnect" : "Restore message";
  }

  function resizeInput() {
    input.style.height = "auto";
    if (input.isConnected) input.style.height = `${Math.min(input.scrollHeight, 128)}px`;
  }

  function updateDraft() {
    session.draft = input.value;
    save();
    resizeInput();
    paintComposer();
  }

  function chatPrompts(prompts, label) {
    return h("div", { class: "chat-suggestions", role: "group", "aria-label": label },
      prompts.map((text) => h("button", { type: "button", onclick: () => {
        input.value = text;
        updateDraft();
        input.focus();
      } }, text)));
  }

  function scrollTo(node) {
    if (!node || !mounted()) return;
    thread.scrollTop += node.getBoundingClientRect().top - thread.getBoundingClientRect().top - 22;
  }

  function paintThread() {
    const nearEnd = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 80;
    const pending = session.pending;
    empty.hidden = Boolean(session.turns.length || pending);
    followUp.hidden = !session.turns.length || Boolean(pending) || conversationUnavailable;
    const newTurns = session.turns.slice(renderedTurns);
    for (const turn of newTurns) {
      const message = turn.message || CHAT_PROMPTS.audit[0];
      let activity = completedActivity?.turn === turn.turn ? completedActivity.content : null;
      if (!activity && turn.activity?.length) {
        const saved = chatActivity();
        saved.update(turn.activity);
        activity = saved.content;
      }
      lastAnswer = chatAnswer(session, turn, activity);
      historyList.append(chatMessage(message), lastAnswer);
      renderedTurns++;
    }
    if (!pending && activityTurn) {
      pendingList.replaceChildren();
      activityTurn = null;
    } else if (pending && activityTurn?.pending !== pending) {
      activityTurn = { pending, ...chatActivity() };
      pendingList.replaceChildren(
        chatMessage(pending.message || CHAT_PROMPTS.audit[0]),
        h("div", { class: "chat-answer", "aria-label": "Assistant activity" }, stateLine, activityTurn.content),
      );
      requestAnimationFrame(() => {
        if (activityTurn?.pending === pending) scrollTo(pendingList);
      });
    }
    if (pending) paintActivity(pending);
    else if (newTurns.length && nearEnd) {
      requestAnimationFrame(() => scrollTo(lastAnswer));
    }
  }

  function paintActivity(pending) {
    const activity = pending.activity ?? [];
    const step = activity.at(-1)?.label ?? (pending.turn === 1 ? "Auditing the binder…" : "Answering your follow-up…");
    const status = pending.paused ? "Activity updates paused." : !pending.id ? "Starting the request…" :
      pending.elapsed != null ? `${step} · ${duration(pending.elapsed)}` : step;
    if (stateLine.textContent !== status) {
      stateLine.textContent = status;
      stateLine.classList.toggle("paused", Boolean(pending.paused));
    }
    activityTurn.update(activity);
  }

  function paint() {
    if (!mounted()) return;
    if (input.value !== session.draft) {
      input.value = session.draft;
      resizeInput();
    }
    updateHash();
    paintControls();
    paintError();
    paintThread();
    poll();
  }

  async function refreshEstimate() {
    const version = ++estimateVersion;
    estimate.hidden = true;
    if (!models.get(session.model)?.hosted || !models.get(session.model).available) return;
    const params = new URLSearchParams({
      model: session.model, version: session.version, kind: session.turns.length ? "follow_up" : "audit",
    });
    try {
      const data = await request(`estimate?${params}`);
      if (!mounted() || version !== estimateVersion) return;
      estimate.textContent = data.usd == null ? data.basis : `Estimated next turn ${money(data.usd)}`;
      estimate.title = data.basis;
      estimate.hidden = !estimate.textContent;
    } catch {
      return;
    }
  }

  function applyConversation(saved) {
    if (saved.turns.length >= session.turns.length) session.turns = saved.turns;
    session.arm = saved.arm;
    session.version = saved.agent_version;
    session.binder = saved.binder;
    session.model = saved.model;
    if (session.pending && session.turns.length >= session.pending.turn) {
      session.pending = null;
      session.error = null;
    }
    if (saved.active_job?.turn > session.turns.length) {
      const { job, turn, message, activity } = saved.active_job;
      if (session.pending?.id === job) Object.assign(session.pending, { activity, paused: false });
      else session.pending = { id: job, turn, message: message ?? "", activity };
      session.error = null;
    }
  }

  function failTurn(text) {
    const message = session.pending?.message ?? "";
    const restore = Boolean(session.draft && message);
    if (!session.draft) session.draft = message;
    session.error = { text, message: restore ? message : null };
    session.pending = null;
  }

  async function recordJob(job, pending) {
    pending.turn = job.turn ?? pending.turn;
    pending.activity = job.activity ?? pending.activity;
    pending.elapsed = job.elapsed_seconds ?? pending.elapsed;
    if (job.status === "running") return;
    if (job.status === "error") {
      failTurn(job.error || "Oracle could not complete this turn.");
      return;
    }
    const turn = job.turn_record;
    if (turn?.error && !turn.reply && !turn.issues) {
      failTurn(turn.error);
      return;
    }
    if (turn?.turn === session.turns.length + 1) {
      session.arm = turn.arm ?? session.arm;
      session.turns = [...session.turns, turn];
    } else if (!turn || turn.turn > session.turns.length) {
      applyConversation(await readConversation());
      if (session.turns.length < pending.turn) throw new Error("The completed turn could not be loaded.");
    }
    if (activityTurn?.pending === pending) {
      activityTurn.update(pending.activity ?? []);
      completedActivity = { turn: pending.turn, content: activityTurn.content };
    }
    session.pending = null;
    session.error = null;
    if (mounted()) refreshEstimate();
  }

  async function poll() {
    const pending = session.pending;
    if (!pending?.id || pending.paused || waitingFor || !mounted()) return;
    waitingFor = pending;
    while (mounted() && session.pending === pending && !pending.paused) {
      await new Promise((resolve) => setTimeout(resolve, 1200));
      if (!mounted() || session.pending !== pending) break;
      try {
        const job = await request(`jobs/${encodeURIComponent(pending.id)}`);
        if (!mounted() || session.pending !== pending) break;
        await recordJob(job, pending);
        if (job.status === "running") {
          paintActivity(pending);
          continue;
        }
      } catch (error) {
        if (!mounted() || session.pending !== pending) break;
        if (error.status === 404) {
          try {
            applyConversation(await readConversation());
            if (session.pending === pending) failTurn("Oracle stopped before saving an answer. You can retry the message.");
          } catch {
            pending.paused = true;
          }
        } else {
          pending.paused = true;
        }
        if (pending.paused) session.error = { text: "Could not check the request's progress.", reconnect: true };
      }
      if (session.pending !== pending || pending.paused) save();
      paint();
    }
    waitingFor = null;
    if (session.pending !== pending) poll();
  }

  function retryTurn() {
    if (conversationUnavailable) {
      render();
      return;
    }
    if (session.error?.reconnect && session.pending) {
      session.pending.paused = false;
      session.error = null;
      save();
      paint();
      return;
    }
    if (session.error?.message != null) {
      input.value = session.error.message;
      session.error = null;
      updateDraft();
      paintError();
      input.focus();
    }
  }

  async function send() {
    if (!mounted() || sendButton.disabled) return;
    const message = session.draft.trim();
    const pending = { turn: session.turns.length + 1, message, id: null };
    const allowHosted = models.get(session.model)?.hosted;
    session.sending = true;
    session.pending = pending;
    session.error = null;
    session.draft = "";
    save();
    paint();
    input.focus();
    try {
      const job = await request("turns", {
        binder: session.binder, model: session.model, version: session.version, conversation: session.id, message,
        allow_hosted: Boolean(allowHosted),
      });
      session.id = job.conversation;
      pending.id = job.job;
      await recordJob(job, pending);
    } catch (error) {
      if ((error.status === 409 || !error.status) && session.id) {
        try {
          applyConversation(await readConversation());
        } catch {
          session.error = { text: "The conversation could not be refreshed.", reconnect: true };
        }
      }
      if (session.pending === pending) failTurn(error.message);
      else if (error.status === 409 && !session.draft) session.draft = message;
    } finally {
      session.sending = false;
      save();
      session.repaint?.();
    }
  }

  function newChat() {
    const next = chatSession(dataset, "new", null, options);
    chatSave(dataset, next);
    if (location.hash === "#/chat") render();
    else location.hash = "#/chat";
  }

  session.repaint = paint;
  warmBinder();
  paintControls();
  paintError();
  paintThread();
  requestAnimationFrame(() => {
    if (!mounted()) return;
    resizeInput();
    if (session.pending?.paused) {
      session.pending.paused = false;
      session.error = null;
    }
    paint();
    refreshEstimate();
  });
  return page;
}

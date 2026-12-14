function chatBinderLabel(binder) {
  return `Binder ${binder.id}`;
}

function chatBinderDialog({ opener, className, title, body }) {
  const headingId = `${className}-title`;
  const dialog = h("dialog", { class: `chat-binder-dialog ${className}`, "aria-labelledby": headingId });
  dialog.append(h("header", { class: "chat-binder-dialog-head" },
    h("h2", { id: headingId }, title),
    h("button", { type: "button", class: "btn btn-ghost", onclick: () => dialog.close() }, "Close")), body);
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  dialog.addEventListener("close", () => {
    dialog.remove();
    if (opener.isConnected) opener.focus();
  });
  opener.closest(".chat").append(dialog);
  dialog.showModal();
  return dialog;
}

function binderCategories(summary, limit = 4) {
  const counts = new Map();
  for (const finding of summary.expected) {
    const key = finding.check.split(".")[0];
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return [...counts].sort((a, b) => b[1] - a[1]).slice(0, limit).map(([key, count]) => `${window.CATEGORY_NAMES?.[key] ?? humanize(key)} ${count}`);
}

function openChatBinderPicker({ binders, selected, onSelect, opener }) {
  const query = h("input", { type: "search", placeholder: "Search binders, issues or categories", "aria-label": "Search binders" });
  const list = h("ul", { class: "chat-binder-options" });
  const status = h("p", { class: "chat-binder-picker-status muted small", role: "status", hidden: true });
  const dialog = chatBinderDialog({ opener, className: "chat-binder-picker", title: "Choose a binder",
    body: h("div", { class: "chat-binder-picker-body" }, query, list, status) });
  let details = new Map();

  function row(binder) {
    const info = details.get(binder.id);
    const tiers = info ? TIERS.map((t) => [t, info.expected.filter((f) => f.tier === t).length]).filter(([, count]) => count) : [];
    const categories = info ? binderCategories(info) : [];
    return h("li", {}, h("button", {
      type: "button", class: "chat-binder-option", "data-binder": binder.id,
      "aria-current": binder.id === selected ? "true" : null,
      onclick: () => {
        onSelect(binder.id);
        dialog.close();
      },
    },
    h("span", { class: "chat-binder-option-main" },
      h("span", { class: "chat-binder-option-id mono" }, binder.id),
      h("span", { class: "chat-binder-option-name" }, info?.title ?? chatBinderLabel(binder)),
      info ? h("span", { class: "badge badge-outline" }, info.under_ind ? "IND" : "Non-IND") : null),
    h("span", { class: "chat-binder-option-key" }, info
      ? (info.expected.length
        ? [h("strong", {}, `${info.expected.length} issues`), tiers.map(([t, count]) => h("span", { class: "chat-binder-tier", title: `${count} ${TIER_INFO[t].name}` }, h("span", { class: `dot dot-${t}` }), `${t} ${count}`))]
        : h("span", { class: "badge badge-good" }, "Clean"))
      : h("span", { class: "muted small" }, "…")),
    h("span", { class: "chat-binder-option-cats muted small" }, categories.length ? categories.join(" · ") : (binder.activation ? `Planned activation ${binder.activation}` : ""))));
  }

  function draw() {
    const needle = query.value.trim().toLowerCase();
    const matches = binders.filter((binder) => {
      const info = details.get(binder.id);
      return `${chatBinderLabel(binder)} ${binder.activation} ${info?.title ?? ""} ${info ? binderCategories(info, 99).join(" ") : ""} ${info?.expected.map((f) => f.title).join(" ") ?? ""}`.toLowerCase().includes(needle);
    });
    list.replaceChildren(...matches.map(row));
    status.textContent = matches.length ? "" : "No binders match that search.";
    status.hidden = matches.length > 0;
  }

  query.addEventListener("input", draw);
  draw();
  query.focus();
  api.binders().then((rows) => {
    if (!dialog.isConnected) return;
    details = new Map(rows.map((summary) => [summary.id, summary]));
    draw();
  }, () => {});
}

function chatBinderEntries(folder, select) {
  return h("ul", { class: "chat-binder-entries" },
    folder.folders.map((child) => h("li", {}, h("details", {},
      h("summary", {}, h("span", { class: "file-icon file-icon-folder", "aria-hidden": "true" }), child.name),
      chatBinderEntries(child, select)))),
    folder.documents.map((path) => h("li", {}, h("button", {
      type: "button", class: "chat-binder-file", title: path, "aria-pressed": "false",
      onclick: (event) => select(path, event.currentTarget),
    }, h("span", { class: "file-icon file-icon-pdf", "aria-hidden": "true" }), h("span", {}, basename(path))))));
}

function chatAnswerKey(truth, openDocument) {
  const expected = truth.expected;
  return h("div", { class: "chat-binder-key" },
    h("div", { class: "chat-binder-key-head" },
      h("h3", {}, expected.length ? `${expected.length} expected ${expected.length === 1 ? "issue" : "issues"}` : "No expected issues"),
      h("span", { class: "badge badge-warn" }, "never shown to the auditor")),
    h("p", { class: "muted small" }, expected.length
      ? "A good audit of this binder reports these issues, most severe first. Use them to judge the chat's answer."
      : "A correct audit reports nothing. Any issue the chat reports is a false positive."),
    expected.length ? h("ol", { class: "chat-binder-key-list" }, expected.map((finding) => h("li", {},
      h("div", { class: "chat-binder-key-top" }, tierBadge(finding.tier), h("strong", {}, finding.title)),
      h("div", { class: "muted small" }, `${TIER_INFO[finding.tier].name} · ${finding.subject_label}`),
      finding.documents.length ? h("div", { class: "chat-binder-key-docs" }, finding.documents.map((path) => h("button", {
        type: "button", class: "doc-chip", title: path, onclick: () => openDocument(path),
      }, h("span", { class: "file-icon file-icon-pdf", "aria-hidden": "true" }), basename(path)))) : null))) : null,
    truth.traps.length ? h("p", { class: "muted small chat-binder-key-traps" },
      `${truth.traps.length} ${truth.traps.length === 1 ? "trap looks" : "traps look"} wrong but ${truth.traps.length === 1 ? "is" : "are"} fine: `,
      truth.traps.map((trap) => trap.label || humanize(trap.name)).join(", "), ".") : null);
}

function openChatBinderPreview({ binder, opener }) {
  const body = h("div", { class: "chat-binder-preview-body" });
  const dialog = chatBinderDialog({ opener, className: "chat-binder-preview", title: chatBinderLabel(binder), body });

  async function load() {
    body.replaceChildren(h("p", { class: "muted small", role: "status" }, "Loading binder documents…"));
    try {
      const [{ filed }, truth] = await Promise.all([api.binder(binder.id), api.truth(binder.id)]);
      if (!dialog.open || !dialog.isConnected) return;
      const viewer = h("section", { class: "chat-binder-viewer", "aria-label": "Binder preview" });
      const keyButton = h("button", {
        type: "button", class: "chat-binder-key-button", "aria-pressed": "true", onclick: () => select(keyButton),
      }, h("span", { class: "chat-binder-key-icon", "aria-hidden": "true" }, "✓"), h("span", {}, "Answer key"),
      h("span", { class: "count" }, truth.expected.length));
      let selected = keyButton;

      function select(button, path = null) {
        selected.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-pressed", "true");
        selected = button;
        if (!path) {
          viewer.replaceChildren(chatAnswerKey(truth, (doc) => {
            const file = [...entries.querySelectorAll(".chat-binder-file")].find((row) => row.title === doc);
            if (!file) return;
            for (let parent = file.parentElement; parent && parent !== entries; parent = parent.parentElement) {
              if (parent.matches("details")) parent.open = true;
            }
            select(file, doc);
            file.scrollIntoView({ block: "nearest" });
          }));
          return;
        }
        const url = api.fileUrl(binder.id, path);
        viewer.replaceChildren(
          h("div", { class: "chat-binder-document" }, h("strong", { title: path }, basename(path)),
            h("a", { href: url, target: "_blank", rel: "noopener" }, "Open PDF ↗")),
          h("iframe", { title: `Preview ${basename(path)}`, src: `${url}#navpanes=0&view=FitH` }));
      }

      const entries = chatBinderEntries(filed, (path, button) => {
        if (selected !== button) select(button, path);
      });
      body.replaceChildren(h("nav", { class: "chat-binder-folders", "aria-label": "Binder documents" }, keyButton, entries), viewer);
      select(keyButton);
    } catch {
      if (!dialog.open || !dialog.isConnected) return;
      body.replaceChildren(h("div", { class: "chat-binder-load-error" },
        h("p", { class: "notice notice-warn", role: "status" }, "The binder documents could not be loaded."),
        h("button", { type: "button", class: "btn", onclick: load }, "Try again")));
    }
  }

  load();
}

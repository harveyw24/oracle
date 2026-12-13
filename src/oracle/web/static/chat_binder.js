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

function openChatBinderPicker({ binders, selected, onSelect, opener }) {
  const query = h("input", { type: "search", placeholder: "Search binders", "aria-label": "Search binders" });
  const list = h("ul", { class: "chat-binder-options" });
  const status = h("p", { class: "chat-binder-picker-status muted small", role: "status", hidden: true });
  const dialog = chatBinderDialog({ opener, className: "chat-binder-picker", title: "Choose a binder",
    body: h("div", { class: "chat-binder-picker-body" }, query, list, status) });

  function draw() {
    const needle = query.value.trim().toLowerCase();
    const matches = binders.filter((binder) => `${chatBinderLabel(binder)} ${binder.activation}`.toLowerCase().includes(needle));
    list.replaceChildren(...matches.map((binder) => h("li", {}, h("button", {
      type: "button", class: "chat-binder-option", "data-binder": binder.id,
      "aria-current": binder.id === selected ? "true" : null,
      onclick: () => {
        onSelect(binder.id);
        dialog.close();
      },
    }, h("strong", {}, chatBinderLabel(binder)),
    h("span", { class: "muted small" }, binder.activation ? `Planned activation ${binder.activation}` : "")))));
    status.textContent = matches.length ? "" : "No binders match that search.";
    status.hidden = matches.length > 0;
  }

  query.addEventListener("input", draw);
  draw();
  query.focus();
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

function openChatBinderPreview({ binder, opener }) {
  const body = h("div", { class: "chat-binder-preview-body" });
  const dialog = chatBinderDialog({ opener, className: "chat-binder-preview", title: chatBinderLabel(binder), body });

  async function load() {
    body.replaceChildren(h("p", { class: "muted small", role: "status" }, "Loading binder documents…"));
    try {
      const { filed } = await api.binder(binder.id);
      if (!dialog.open || !dialog.isConnected) return;
      if (!filed.folders.length && !filed.documents.length) {
        body.replaceChildren(h("p", { class: "muted small" }, "This binder has no PDFs."));
        return;
      }
      const viewer = h("section", { class: "chat-binder-viewer", "aria-label": "Document preview" },
        h("p", { class: "muted small" }, "Choose a PDF to preview it here."));
      let selectedFile = null;
      const entries = chatBinderEntries(filed, (path, button) => {
        if (selectedFile === button) return;
        selectedFile?.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-pressed", "true");
        selectedFile = button;
        const url = api.fileUrl(binder.id, path);
        viewer.replaceChildren(
          h("div", { class: "chat-binder-document" }, h("strong", { title: path }, basename(path)),
            h("a", { href: url, target: "_blank", rel: "noopener" }, "Open PDF ↗")),
          h("iframe", { title: `Preview ${basename(path)}`, src: `${url}#navpanes=0&view=FitH` }));
      });
      body.replaceChildren(h("nav", { class: "chat-binder-folders", "aria-label": "Binder documents" }, entries), viewer);
    } catch {
      if (!dialog.open || !dialog.isConnected) return;
      body.replaceChildren(h("div", { class: "chat-binder-load-error" },
        h("p", { class: "notice notice-warn", role: "status" }, "The binder documents could not be loaded."),
        h("button", { type: "button", class: "btn", onclick: load }, "Try again")));
    }
  }

  load();
}

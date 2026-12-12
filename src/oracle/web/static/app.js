const TIERS = ["P0", "P1", "P2", "P3"];
const SPLITS = ["dev", "holdout"];
const ACRONYMS = { irb: "IRB", ind: "IND", pi: "PI", cv: "CV", gcp: "GCP", id: "ID", ib: "IB", fdf: "FDF", ecg: "ECG", bp: "BP" };
const LAYOUTS = { florence: "Numbered folders", nih: "NIH-style tabs", flat: "No folders" };
const VIEWS = { organized: "Organized", filed: "As filed" };
const SIGNATURES = { signed: "Signed", unsigned: "Unsigned", not_applicable: "n/a" };
const ENUM_VALUE = /^[a-z][a-z0-9]*(_[a-z0-9]+)*$/;

const state = {
  section: "binders",
  binderId: null,
  docPath: null,
  truth: localStorage.getItem("truth") === "on",
  view: localStorage.getItem("view") === "filed" ? "filed" : "organized",
  collapsed: new Set(),
};
const cache = new Map();

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

function fetchJson(url) {
  if (!cache.has(url)) {
    cache.set(url, fetch(url).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status} ${url}`)))));
  }
  return cache.get(url);
}

const api = {
  binders: () => fetchJson("/api/binders"),
  binder: (id) => fetchJson(`/api/binders/${id}`),
  truth: (id) => fetchJson(`/api/binders/${id}/truth`),
  fileUrl: (id, path) => `/api/binders/${id}/files/${path.split("/").map(encodeURIComponent).join("/")}`,
};

function humanize(key) {
  const words = key.split("_").map((w) => ACRONYMS[w] ?? w);
  const first = words[0];
  words[0] = first === first.toUpperCase() ? first : first[0].toUpperCase() + first.slice(1);
  return words.join(" ");
}

function basename(path) {
  return path.split("/").pop();
}

function findingCount(binder) {
  return TIERS.reduce((sum, tier) => sum + binder.findings_by_tier[tier], 0);
}

function worstTier(binder) {
  return TIERS.find((tier) => binder.findings_by_tier[tier] > 0) ?? null;
}

function tierBadge(tier, text = tier) {
  return h("span", { class: `tier tier-${tier ?? "none"}` }, text);
}

function binderHash(id, path = null) {
  return path ? `#/binders/${id}/doc/${encodeURIComponent(path)}` : `#/binders/${id}`;
}

function parseHash() {
  const [, section = "binders", id = null, kind, ...rest] = location.hash.split("/");
  state.section = section === "agent" ? "agent" : "binders";
  state.binderId = state.section === "binders" ? id : null;
  state.docPath = kind === "doc" ? decodeURIComponent(rest.join("/")) : null;
}

async function render() {
  if (!location.hash && localStorage.getItem("lastBinders")) {
    location.replace(localStorage.getItem("lastBinders"));
    return;
  }
  parseHash();
  if (state.section === "binders") localStorage.setItem("lastBinders", location.hash || "#/binders");
  document.body.dataset.section = state.section;
  document.body.classList.toggle("truth-on", state.truth);
  for (const link of document.querySelectorAll(".sections a")) {
    link.classList.toggle("active", link.dataset.section === state.section);
  }
  document.querySelector('.sections a[data-section="binders"]').href = localStorage.getItem("lastBinders") ?? "#/binders";
  const content = document.getElementById("content");
  try {
    if (state.section === "agent") {
      content.replaceChildren(agentPanel());
      return;
    }
    const binders = await api.binders();
    const sameBinder = content.dataset.binderId === String(state.binderId);
    const scrolled = [".browser", ".truth"].map((sel) => [sel, document.querySelector(sel)?.scrollTop ?? 0]);
    document.getElementById("sidebar").replaceChildren(sidebar(binders));
    content.replaceChildren(state.binderId ? await binderView(state.binderId) : overview(binders));
    content.dataset.binderId = state.binderId;
    for (const [sel, top] of sameBinder ? scrolled : []) {
      const el = document.querySelector(sel);
      if (el) el.scrollTop = top;
    }
    document.querySelector(".doc-row.active")?.scrollIntoView({ block: "nearest" });
  } catch (error) {
    content.replaceChildren(h("div", { class: "empty" }, `Could not load: ${error.message}`));
  }
}

function sidebar(binders) {
  return h(
    "nav",
    { class: "binder-list" },
    h("a", { href: "#/binders", class: `overview-link ${state.binderId ? "" : "active"}` }, "All binders"),
    SPLITS.map((split) => {
      const group = binders.filter((b) => b.split === split);
      return h(
        "section",
        {},
        h("h2", {}, split, h("span", { class: "count" }, group.length)),
        group.map((b) =>
          h(
            "a",
            { href: binderHash(b.id), class: `binder-item ${b.id === state.binderId ? "active" : ""}` },
            h("div", { class: "binder-item-head" }, h("span", { class: "mono" }, b.id), findingsBadge(b)),
            h("div", { class: "note" }, b.note),
          ),
        ),
      );
    }),
  );
}

function findingsBadge(binder) {
  const count = findingCount(binder);
  return h(
    "span",
    { class: `tier tier-${worstTier(binder) ?? "none"}`, title: `${count} expected finding${count === 1 ? "" : "s"}` },
    count === 0 ? "clean" : `${count} finding${count === 1 ? "" : "s"}`,
  );
}

function overview(binders) {
  const totals = Object.fromEntries(TIERS.map((t) => [t, binders.reduce((s, b) => s + b.findings_by_tier[t], 0)]));
  const countCell = (n, tier) => h("td", { class: `num ${n ? "" : "zero"}` }, n ? tierBadge(tier, n) : "0");
  return h(
    "div",
    { class: "page" },
    h("header", { class: "page-head" }, h("h1", {}, "Binder overview"), h("p", { class: "muted" }, `${binders.length} synthetic eBinders. Expected findings by tier and the defects injected into each.`)),
    h(
      "table",
      { class: "grid" },
      h("thead", {}, h("tr", {}, ["Split", "Binder", "Scenario", "Layout", "IND", ...TIERS, "Total", "Defects"].map((c) => h("th", {}, c)))),
      h(
        "tbody",
        {},
        binders.map((b) =>
          h(
            "tr",
            { class: "clickable", onclick: () => (location.hash = binderHash(b.id)) },
            h("td", {}, h("span", { class: `split split-${b.split}` }, b.split)),
            h("td", { class: "mono" }, b.id),
            h("td", {}, b.note),
            h("td", {}, LAYOUTS[b.layout] ?? b.layout),
            h("td", {}, b.under_ind ? "Yes" : "No"),
            TIERS.map((t) => countCell(b.findings_by_tier[t], t)),
            h("td", { class: "num" }, findingCount(b)),
            h("td", { class: "defects" }, b.defects.length ? b.defects.map((d) => h("code", {}, d)) : h("span", { class: "muted" }, "none")),
          ),
        ),
      ),
      h(
        "tfoot",
        {},
        h("tr", {}, h("td", { colspan: 5 }, "Total"), TIERS.map((t) => h("td", { class: "num" }, totals[t])), h("td", { class: "num" }, binders.reduce((s, b) => s + findingCount(b), 0)), h("td")),
      ),
    ),
  );
}

async function binderView(id) {
  const [detail, truth] = await Promise.all([api.binder(id), state.truth ? api.truth(id) : null]);
  const s = detail.summary;
  return h(
    "div",
    { class: `binder ${state.docPath ? "reading" : "browsing"}` },
    h(
      "header",
      { class: "binder-head" },
      h("div", {}, h("h1", { class: "mono" }, s.id), h("p", { class: "muted" }, s.note)),
      h(
        "dl",
        { class: "meta" },
        meta("Filed as", LAYOUTS[s.layout] ?? s.layout),
        meta("Regulation", s.under_ind ? "IND study" : "Non-IND study"),
        meta("Audit date", s.as_of),
        meta("Planned activation", s.activation_date),
        meta("Types and status from", h("span", { class: "source", title: "Document types, dates and status come from these facts" }, detail.facts_source)),
      ),
    ),
    h("div", { class: "binder-body" }, browser(detail, truth), state.docPath ? viewer(id) : null, truth ? truthPanel(id, truth) : null),
  );
}

function meta(label, value) {
  return h("div", {}, h("dt", {}, label), h("dd", {}, value));
}

async function switchView(view) {
  state.view = view;
  localStorage.setItem("view", view);
  const [detail, truth] = await Promise.all([api.binder(state.binderId), state.truth ? api.truth(state.binderId) : null]);
  document.querySelector(".browser").replaceWith(browser(detail, truth));
  document.querySelector(".doc-row.active")?.scrollIntoView({ block: "nearest" });
}

function browser(detail, truth) {
  const tiersByDoc = new Map();
  for (const finding of truth?.expected ?? []) {
    for (const path of finding.documents) {
      if (!tiersByDoc.has(path) || finding.tier < tiersByDoc.get(path)) tiersByDoc.set(path, finding.tier);
    }
  }
  const root = detail[state.view];
  const ctx = { detail, tiersByDoc, prefix: `${detail.summary.id}:${state.view}` };
  const flat = state.view === "filed" && !root.folders.length;
  return h(
    "section",
    { class: "browser" },
    h(
      "div",
      { class: "browser-bar" },
      h(
        "div",
        { class: "segmented", role: "tablist" },
        Object.entries(VIEWS).map(([view, label]) =>
          h("button", { type: "button", role: "tab", "aria-selected": String(view === state.view), class: view === state.view ? "active" : null, onclick: () => switchView(view) }, label),
        ),
      ),
      h("span", { class: "muted small" }, `${Object.keys(detail.documents).length} documents`),
    ),
    flat ? h("div", { class: "notice" }, "Filed with no folders. Every document sits at the top level of the binder. Switch to Organized to see them by section.") : null,
    h(
      "div",
      { class: "doc-grid" },
      h("div", { class: "row grid-head" }, ["Name", "Type", "Version", "Signature", "Effective", "Expires / due", "Status"].map((c, i) => h("span", { class: `c${i}` }, c))),
      root.documents.map((path) => docRow(ctx, path, 0)),
      root.folders.map((folder) => folderNode(ctx, folder, folder.name, 0)),
    ),
  );
}

function folderDocs(folder) {
  return [...folder.documents, ...folder.folders.flatMap(folderDocs)];
}

function folderNode(ctx, folder, key, depth) {
  const docs = folderDocs(folder);
  const head = [
    h("span", { class: "c0 folder-name" }, h("span", { class: "chevron" }), h("span", { class: "folder-icon" }), folder.name, h("span", { class: "folder-count" }, docs.length)),
    h("span", { class: "c6" }, attention(docs.map((p) => ctx.detail.documents[p].status))),
  ];
  if (!docs.length) return h("div", { class: "row folder-row empty-folder", style: `--depth:${depth}`, title: "Nothing filed in this section" }, head);
  const id = `${ctx.prefix}:${key}`;
  return h(
    "details",
    {
      class: "folder",
      open: !state.collapsed.has(id),
      ontoggle: (e) => (e.currentTarget.open ? state.collapsed.delete(id) : state.collapsed.add(id)),
    },
    h("summary", { class: "row folder-row", style: `--depth:${depth}` }, head),
    folder.documents.map((path) => docRow(ctx, path, depth + 1)),
    folder.folders.map((sub) => folderNode(ctx, sub, `${key}/${sub.name}`, depth + 1)),
  );
}

function attention(statuses) {
  const counts = ["expired", "expiring"].map((s) => [s, statuses.filter((x) => x === s).length]).filter(([, n]) => n);
  return counts.map(([s, n]) => h("span", { class: `chip chip-${s}` }, `${n} ${s}`));
}

function docRow(ctx, path, depth) {
  const row = ctx.detail.documents[path];
  const tier = ctx.tiersByDoc.get(path);
  return h(
    "a",
    { href: binderHash(ctx.detail.summary.id, path), class: `row doc-row ${path === state.docPath ? "active" : ""}`, style: `--depth:${depth}`, title: path },
    h("span", { class: "c0 doc-name" }, h("span", { class: "file-icon" }), h("span", { class: "doc-label" }, basename(path).replace(/\.pdf$/i, "")), tier ? tierBadge(tier) : null),
    h("span", { class: "c1" }, row.doc_type ? humanize(row.doc_type) : h("span", { class: "muted" }, "Unknown")),
    h("span", { class: "c2" }, row.version ?? ""),
    h("span", { class: `c3 sig sig-${row.signature}` }, row.signature ? SIGNATURES[row.signature] : ""),
    h("span", { class: "c4 date" }, row.effective ?? ""),
    h("span", { class: "c5 date" }, row.expires ?? ""),
    h("span", { class: "c6" }, row.status ? statusChip(row, ctx.detail.summary) : null),
  );
}

function statusChip(row, summary) {
  const why = {
    expired: row.expires < summary.as_of ? `Expired ${row.expires}` : `Lapses ${row.expires}, before planned activation on ${summary.activation_date}`,
    expiring: `Expires ${row.expires}, within 90 days of planned activation on ${summary.activation_date}`,
    superseded: "A later version, or a more recent document of the same kind for the same subject, is in the binder",
    current: row.expires ? `Valid through ${row.expires}` : "No expiry",
  }[row.status];
  return h("span", { class: `chip chip-${row.status}`, title: why }, humanize(row.status));
}

function viewer(id) {
  if (!state.docPath) return h("section", { class: "viewer" }, h("div", { class: "empty" }, "Select a document to view it."));
  const url = api.fileUrl(id, state.docPath);
  return h(
    "section",
    { class: "viewer" },
    h(
      "div",
      { class: "viewer-bar" },
      h("span", { class: "mono" }, state.docPath),
      h("span", { class: "viewer-actions" }, h("a", { href: url, target: "_blank" }, "Open in new tab"), h("a", { href: binderHash(id), title: "Close the document and show the full table" }, "Close")),
    ),
    h("iframe", { src: `${url}#navpanes=0&view=FitH`, title: state.docPath }),
  );
}

function truthPanel(id, truth) {
  const injection = (i) => h("li", {}, h("code", {}, i.name), i.target ? h("span", { class: "muted" }, ` on ${i.target}`) : null);
  return h(
    "aside",
    { class: "truth" },
    h("h2", {}, "Expected findings", h("span", { class: "count" }, truth.expected.length)),
    truth.expected.length
      ? h("ol", { class: "findings" }, truth.expected.map((f) => finding(id, f)))
      : h("p", { class: "muted" }, "None. This binder should audit clean."),
    h("h2", {}, "Injected defects"),
    truth.defects.length ? h("ul", { class: "injections" }, truth.defects.map(injection)) : h("p", { class: "muted" }, "None"),
    h("h2", {}, "Traps"),
    truth.traps.length ? h("ul", { class: "injections" }, truth.traps.map(injection)) : h("p", { class: "muted" }, "None"),
    h("h2", {}, "Document facts"),
    state.docPath ? facts(truth.facts[state.docPath]) : h("p", { class: "muted" }, "Select a document to see its true facts."),
  );
}

function finding(id, f) {
  return h(
    "li",
    {},
    h("div", { class: "finding-head" }, tierBadge(f.tier), h("span", { class: "finding-title" }, f.title)),
    h("div", { class: "finding-meta mono" }, f.check, " · ", f.subject),
    f.documents.length
      ? h("ul", { class: "evidence" }, f.documents.map((path) => h("li", {}, h("a", { href: binderHash(id, path), class: path === state.docPath ? "active" : "" }, basename(path)))))
      : h("div", { class: "muted small" }, "No document in the binder; the finding is an absence."),
  );
}

function facts(record) {
  if (!record) return h("p", { class: "muted" }, "No ground truth recorded for this file.");
  const { doc_type, ...fields } = record;
  return h("div", { class: "facts" }, h("div", { class: "doc-type-label" }, humanize(doc_type)), factList(fields));
}

function factList(obj) {
  return h(
    "dl",
    { class: "kv" },
    Object.entries(obj).map(([key, value]) => [h("dt", {}, humanize(key)), h("dd", { class: isNested(value) ? "nested" : null }, factValue(value))]),
  );
}

function isNested(value) {
  return Array.isArray(value) ? value.length > 0 && value.every(isRecord) : isRecord(value) && !isAddress(value);
}

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function isAddress(value) {
  return Object.keys(value).every((k) => ["line", "city", "state", "zip"].includes(k));
}

function factValue(value) {
  if (value === null || value === "") return h("span", { class: "muted" }, "none");
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "string" && ENUM_VALUE.test(value)) return humanize(value);
  if (Array.isArray(value)) {
    if (!value.length) return h("span", { class: "muted" }, "none");
    return value.every(isRecord) ? recordList(value) : value.map((v) => (typeof v === "string" && ENUM_VALUE.test(v) ? humanize(v) : String(v))).join(", ");
  }
  if (isRecord(value)) {
    return isAddress(value) ? Object.values(value).filter(Boolean).join(", ") : factList(value);
  }
  return String(value);
}

function recordList(records) {
  return h(
    "ol",
    { class: "records" },
    records.map((record, i) => {
      const [[firstKey, first], ...rest] = Object.entries(record);
      const titled = typeof first === "string" && first;
      return h("li", {}, h("div", { class: "record-title" }, titled ? first : `${i + 1}`), factList(Object.fromEntries(titled ? rest : [[firstKey, first], ...rest])));
    }),
  );
}

function agentPanel() {
  return h(
    "div",
    { class: "page agent" },
    h("h1", {}, "Agent"),
    h("p", {}, "The chat and audit agent will live here. It will read a binder, explain its findings, and answer questions about the documents."),
    h("p", { class: "muted" }, "Not built yet."),
  );
}

const toggle = document.getElementById("truth-toggle");
toggle.checked = state.truth;
toggle.addEventListener("change", () => {
  state.truth = toggle.checked;
  localStorage.setItem("truth", state.truth ? "on" : "off");
  render();
});
window.addEventListener("hashchange", render);
render();

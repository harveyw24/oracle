const TIERS = ["P0", "P1", "P2", "P3"];
const SPLITS = ["dev", "holdout"];
const ACRONYMS = { irb: "IRB", ind: "IND", pi: "PI", cv: "CV", gcp: "GCP", id: "ID", ib: "IB", fdf: "FDF" };

const state = { section: "binders", binderId: null, docPath: null, truth: localStorage.getItem("truth") === "on" };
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
  parseHash();
  document.body.dataset.section = state.section;
  document.body.classList.toggle("truth-on", state.truth);
  for (const link of document.querySelectorAll(".sections a")) {
    link.classList.toggle("active", link.dataset.section === state.section);
  }
  const content = document.getElementById("content");
  try {
    if (state.section === "agent") {
      content.replaceChildren(agentPanel());
      return;
    }
    const binders = await api.binders();
    const sameBinder = content.dataset.binderId === String(state.binderId);
    const scrolled = [".tree", ".truth"].map((sel) => [sel, document.querySelector(sel)?.scrollTop ?? 0]);
    document.getElementById("sidebar").replaceChildren(sidebar(binders));
    content.replaceChildren(state.binderId ? await binderView(state.binderId) : overview(binders));
    content.dataset.binderId = state.binderId;
    for (const [sel, top] of sameBinder ? scrolled : []) {
      const el = document.querySelector(sel);
      if (el) el.scrollTop = top;
    }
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
            h("td", {}, b.layout),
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
    { class: "binder" },
    h(
      "header",
      { class: "binder-head" },
      h("div", {}, h("h1", { class: "mono" }, s.id), h("p", { class: "muted" }, s.note)),
      h(
        "dl",
        { class: "meta" },
        meta("Layout", s.layout),
        meta("Regulation", s.under_ind ? "IND study" : "Non-IND study"),
        meta("Audit date", s.as_of),
        meta("Planned activation", s.activation_date),
      ),
    ),
    h("div", { class: "binder-body" }, folderTree(detail, truth), viewer(id), truth ? truthPanel(id, truth) : null),
  );
}

function meta(label, value) {
  return h("div", {}, h("dt", {}, label), h("dd", {}, value));
}

function folderTree(detail, truth) {
  const tiersByDoc = new Map();
  for (const finding of truth?.expected ?? []) {
    for (const path of finding.documents) {
      if (!tiersByDoc.has(path) || finding.tier < tiersByDoc.get(path)) tiersByDoc.set(path, finding.tier);
    }
  }
  const shown = new Set();
  const rows = [];
  for (const folder of detail.folders) {
    const parts = folder.path === "." ? [] : folder.path.split("/");
    parts.forEach((name, depth) => {
      const prefix = parts.slice(0, depth + 1).join("/");
      if (shown.has(prefix)) return;
      shown.add(prefix);
      rows.push(h("div", { class: "folder", style: `--depth:${depth}` }, name));
    });
    for (const path of folder.documents) {
      const tier = tiersByDoc.get(path);
      const docType = truth?.facts[path]?.doc_type;
      rows.push(
        h(
          "a",
          {
            href: binderHash(detail.summary.id, path),
            class: `doc ${path === state.docPath ? "active" : ""}`,
            style: `--depth:${parts.length}`,
            title: path,
          },
          h("span", { class: "doc-name" }, basename(path)),
          docType ? h("span", { class: "doc-tags" }, h("span", { class: "doc-type" }, humanize(docType)), tier ? tierBadge(tier) : null) : null,
        ),
      );
    }
  }
  return h("nav", { class: "tree" }, rows);
}

function viewer(id) {
  if (!state.docPath) return h("section", { class: "viewer" }, h("div", { class: "empty" }, "Select a document to view it."));
  const url = api.fileUrl(id, state.docPath);
  return h(
    "section",
    { class: "viewer" },
    h("div", { class: "viewer-bar" }, h("span", { class: "mono" }, state.docPath), h("a", { href: url, target: "_blank" }, "Open in new tab")),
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
  if (value === null || value === "") return h("span", { class: "muted" }, "—");
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) {
    if (!value.length) return h("span", { class: "muted" }, "none");
    return value.every(isRecord) ? factTable(value) : value.map(String).join(", ");
  }
  if (isRecord(value)) {
    return isAddress(value) ? Object.values(value).filter(Boolean).join(", ") : factList(value);
  }
  return String(value);
}

function factTable(rows) {
  const keys = [...new Set(rows.flatMap(Object.keys))];
  return h(
    "div",
    { class: "fact-table-wrap" },
    h(
      "table",
      { class: "fact-table" },
      h("thead", {}, h("tr", {}, keys.map((k) => h("th", {}, humanize(k))))),
      h("tbody", {}, rows.map((row) => h("tr", {}, keys.map((k) => h("td", {}, factValue(row[k] ?? null)))))),
    ),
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

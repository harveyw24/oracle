const TIERS = ["P0", "P1", "P2", "P3"];
const SPLITS = ["dev", "holdout"];
const ACRONYMS = { irb: "IRB", ind: "IND", pi: "PI", cv: "CV", gcp: "GCP", id: "ID", ib: "IB", fdf: "FDF", ecg: "ECG", bp: "BP" };
const LAYOUTS = { florence: "Numbered folders", nih: "NIH-style tabs", tmf: "TMF zones", flat: "No folders" };
const VIEWS = { organized: "Organized", filed: "As filed" };
const VIEW_NOTES = {
  organized: "Grouped into standard binder sections by document type.",
  filed: "The folders exactly as the site filed them. This is what the auditor sees.",
};
const SIGNATURES = { signed: "Signed", unsigned: "Unsigned", not_applicable: "n/a" };
const ENUM_VALUE = /^[a-z][a-z0-9]*(_[a-z0-9]+)*$/;

const state = {
  section: "binders",
  binderId: null,
  docPath: null,
  runId: null,
  runModel: null,
  runBinder: null,
  ontologyProfile: null,
  ontologyRoute: null,
  keyOpen: localStorage.getItem("keyPane") !== "closed",
  view: localStorage.getItem("view") === "filed" ? "filed" : "organized",
  folders: new Map(),
};
const cache = new Map();
let renderVersion = 0;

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

function fetchJson(url, fresh = false) {
  if (fresh) cache.delete(url);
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
  ontology: () => fetchJson("/api/ontology"),
  runs: () => fetchJson("/api/runs", true),
  runCase: (run, model, binder) => fetchJson(
    `/api/runs/${encodeURIComponent(run)}/models/${encodeURIComponent(model)}/binders/${encodeURIComponent(binder)}`, true,
  ),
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
  if (section === "agent") {
    location.replace("#/chat");
    return;
  }
  state.section = ["runs", "ontology", "chat", "trace"].includes(section) ? section : "binders";
  const binderTab = state.section === "ontology" && id === "binder";
  state.ontologyProfile = state.section === "ontology" && id && !binderTab ? decodeURIComponent(id) : null;
  state.ontologyRoute = binderTab
    ? { binder: kind ? decodeURIComponent(kind) : null, source: rest[0] ? decodeURIComponent(rest[0]) : "truth", focus: rest[1] ? decodeURIComponent(rest[1]) : null }
    : null;
  state.binderId = state.section === "binders" ? id : null;
  state.docPath = state.section === "binders" && kind === "doc" ? decodeURIComponent(rest.join("/")) : null;
  state.runId = state.section === "runs" && id ? decodeURIComponent(id) : null;
  state.runModel = state.section === "runs" && kind ? decodeURIComponent(kind) : null;
  state.runBinder = state.section === "runs" && rest[0] ? decodeURIComponent(rest[0]) : null;
}

async function render() {
  const version = ++renderVersion;
  if (!location.hash && localStorage.getItem("lastBinders")) {
    location.replace(localStorage.getItem("lastBinders"));
    return;
  }
  parseHash();
  if (state.section === "binders") localStorage.setItem("lastBinders", location.hash || "#/binders");
  document.body.dataset.section = state.section;
  document.body.classList.toggle("key-closed", !state.keyOpen);
  for (const link of document.querySelectorAll(".sections a")) {
    const active = link.dataset.section === state.section;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  document.querySelector('.sections a[data-section="binders"]').href = localStorage.getItem("lastBinders") ?? "#/binders";
  const content = document.getElementById("content");
  const side = document.getElementById("sidebar");
  try {
    if (state.section === "chat" || state.section === "trace") {
      const page = state.section === "chat" ? await chatPage() : await tracePage();
      if (version !== renderVersion) return;
      side.replaceChildren();
      content.replaceChildren(page);
      delete content.dataset.binderId;
      return;
    }
    if (state.section === "ontology") {
      const ontology = await api.ontology();
      const [binders, runs] = state.ontologyRoute ? await Promise.all([api.binders(), api.runs()]) : [[], []];
      if (version !== renderVersion) return;
      side.replaceChildren();
      content.replaceChildren(ontologyView(ontology, state.ontologyProfile, state.ontologyRoute, binders, runs));
      delete content.dataset.binderId;
      return;
    }
    if (state.section === "runs") {
      const runs = await api.runs();
      if (version !== renderVersion) return;
      const run = runs.find((row) => row.id === state.runId);
      const model = run?.models.find((row) => row.name === state.runModel) ?? run?.models[0];
      const result = run && model && state.runBinder ? await api.runCase(run.id, model.name, state.runBinder) : null;
      const page = run ? runPage(runs, run, model, result) : h("div", { class: "page" }, await evalsIndex(runs));
      if (version !== renderVersion) return;
      side.replaceChildren();
      content.replaceChildren(page);
      delete content.dataset.binderId;
      return;
    }
    const binders = await api.binders();
    state.binderIds = binders.map((b) => b.id);
    if (version !== renderVersion) return;
    const sameBinder = content.dataset.binderId === String(state.binderId);
    const scrolled = [".explorer-scroll", ".truth"].map((sel) => [sel, document.querySelector(sel)?.scrollTop ?? 0]);
    const body = state.binderId ? await binderView(state.binderId) : overview(binders);
    if (version !== renderVersion) return;
    side.replaceChildren(sidebar(binders));
    content.replaceChildren(body);
    content.dataset.binderId = state.binderId;
    for (const [sel, top] of sameBinder ? scrolled : []) {
      const el = document.querySelector(sel);
      if (el) el.scrollTop = top;
    }
    document.querySelector(".file-row.active")?.scrollIntoView({ block: "nearest" });
  } catch (error) {
    if (version === renderVersion) content.replaceChildren(h("div", { class: "empty" }, `Could not load: ${error.message}`));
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
    { class: `tier tier-${worstTier(binder) ?? "none"}`, title: count ? `${count} expected issue${count === 1 ? "" : "s"}` : "Clean: nothing to report" },
    count === 0 ? "clean" : count,
  );
}

const TIER_INFO = {
  P0: { name: "Regulatory blocker", note: "A federal rule is not met. The site cannot lawfully start the study." },
  P1: { name: "Activation blocker", note: "The sponsor or IRB will not activate the site until it is fixed." },
  P2: { name: "Enrollment blocker", note: "The site can be activated, but this must be fixed before the first participant enrolls." },
  P3: { name: "Follow-up", note: "Does not block activation or enrollment: something expiring soon, or paperwork to tidy." },
};

function splitNote(note) {
  const colon = note.indexOf(":");
  return colon > 0 && colon < 70 ? [note.slice(0, colon), note.slice(colon + 1).trim()] : [null, note];
}

function overview(binders) {
  const filter = state.binderFilter ?? "all";
  const shown = binders.filter((b) => filter === "all" || b.split === filter);
  const totals = Object.fromEntries(TIERS.map((t) => [t, binders.reduce((s, b) => s + b.findings_by_tier[t], 0)]));
  const allFindings = binders.reduce((s, b) => s + findingCount(b), 0);
  const setFilter = (value) => { state.binderFilter = value; render(); };
  const stat = (label, value, note) => h("div", { class: "card card-pad stat" }, h("span", { class: "stat-label" }, label), h("span", { class: "stat-value" }, value), note ? h("span", { class: "stat-note" }, note) : null);
  return h("div", { class: "page" }, h("div", { class: "page-inner" },
    h("header", { class: "page-head" }, h("h1", {}, "Binders"),
      h("p", { class: "muted" }, "Synthetic site binders and what a correct audit should report for each.")),
    h("div", { class: "stat-row" },
      stat("Binders", binders.length, SPLITS.map((sp) => `${binders.filter((b) => b.split === sp).length} ${sp}`).join(" · ")),
      stat("Expected issues", allFindings, `${binders.filter((b) => !findingCount(b)).length} binders should audit clean`),
      h("div", { class: "card card-pad stat stat-wide" }, h("span", { class: "stat-label" }, "Issues by tier"),
        h("div", { class: "tier-counts" }, TIERS.map((t) => h("div", { class: "tier-count", title: TIER_INFO[t].note }, h("span", { class: "tier-count-value" }, totals[t]), h("span", { class: "tier-count-name" }, tierBadge(t), TIER_INFO[t].name)))))),
    h("div", { class: "toolbar" },
      h("div", { class: "segmented", role: "group", "aria-label": "Split" },
        [["all", "All"], ["dev", "Dev"], ["holdout", "Holdout"]].map(([value, label]) => h("button", { type: "button", class: filter === value ? "active" : null, onclick: () => setFilter(value) }, label))),
      h("span", { class: "muted small" }, `${shown.length} binders`)),
    h("div", { class: "card table-card" }, h("table", { class: "table binder-table" },
      h("thead", {}, h("tr", {}, h("th", {}, "Binder"), h("th", {}, "Scenario"), h("th", {}, "Should report"))),
      h("tbody", {}, shown.map((b) => {
        const [headline] = splitNote(b.note);
        const count = findingCount(b);
        return h("tr", { class: "clickable", onclick: () => (location.hash = binderHash(b.id)) },
          h("td", { class: "binder-cell" },
            h("div", { class: "binder-id" }, h("span", { class: "mono" }, b.id), b.split === "holdout" ? h("span", { class: "badge badge-accent" }, "holdout") : null),
            h("div", { class: "binder-tags" }, h("span", { class: `badge ${b.difficulty === "hard" ? "badge-warn" : ""}` }, b.difficulty),
              h("span", { class: "badge badge-outline" }, b.under_ind ? "IND" : "Non-IND")),
            h("div", { class: "muted small" }, LAYOUTS[b.layout] ?? b.layout)),
          h("td", { class: "scenario-cell" }, h("div", { class: "scenario-head" }, b.title || headline || b.note),
            b.blurb ? h("p", { class: "scenario-blurb" }, b.blurb) : null),
          h("td", { class: "expect-cell" },
            h("div", { class: "expect-top" }, count ? h("strong", {}, `${count} issue${count === 1 ? "" : "s"}`) : h("span", { class: "badge badge-good" }, "✓ Clean")),
            count ? h("ul", { class: "expect-list" }, b.expected.map((e) => h("li", {}, h("span", { class: `dot dot-${e.tier}`, title: `${e.tier} ${TIER_INFO[e.tier].name}` }),
              h("span", { class: "expect-title" }, e.title), h("span", { class: "expect-subject", title: e.subject }, e.subject))))
              : h("p", { class: "muted small" }, "A correct audit reports no issues.")));
      })),
    )),
  ));
}

async function binderView(id) {
  const [detail, truth] = await Promise.all([api.binder(id), api.truth(id)]);
  const s = detail.summary;
  const [, body] = splitNote(s.note);
  return h(
    "div",
    { class: `binder ${state.docPath ? "reading" : "browsing"}` },
    h(
      "header",
      { class: "binder-head" },
      h("div", { class: "binder-title" },
        h("a", { href: "#/binders", class: "eyebrow" }, "← All binders"),
        h("div", { class: "binder-title-row" }, h("h1", {}, h("span", { class: "mono" }, s.id), s.title ? h("span", { class: "binder-name" }, s.title) : null),
          h("span", { class: `badge ${s.difficulty === "hard" ? "badge-warn" : ""}` }, s.difficulty),
          h("span", { class: "badge badge-outline" }, s.under_ind ? "IND study" : "Non-IND study"),
          s.split === "holdout" ? h("span", { class: "badge badge-accent" }, "holdout") : null),
        h("p", { class: "binder-note" }, body.replace(/^./, (c) => c.toUpperCase())),
        s.split === "dev" ? h("a", { href: `#/ontology/binder/${encodeURIComponent(s.id)}`, class: "binder-graph-link small" }, "See this binder on the ontology graph →") : null),
      h("div", { class: "binder-side" },
        neighbours(id),
        h("dl", { class: "meta" },
          meta("Audit date", s.as_of),
          meta("Planned activation", s.activation_date),
          meta("Filed as", LAYOUTS[s.layout] ?? s.layout))),
    ),
    h("div", { class: "binder-body" }, browser(detail, truth), viewer(detail), truthPanel(id, truth)),
  );
}

function neighbours(id) {
  const ids = (state.binderIds ?? []);
  const at = ids.indexOf(id);
  const link = (offset, label) => ids[at + offset] ? h("a", { href: binderHash(ids[at + offset]), class: "btn btn-sm btn-ghost", title: ids[at + offset] }, label) : null;
  return at < 0 ? null : h("span", { class: "binder-steps" }, link(-1, "‹ Prev"), link(1, "Next ›"));
}

function meta(label, value) {
  return h("div", {}, h("dt", {}, label), h("dd", {}, value));
}

async function switchView(view) {
  if (state.view === view) return;
  state.view = view;
  localStorage.setItem("view", view);
  await render();
  document.querySelector(".segmented button.active")?.focus({ preventScroll: true });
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
  const firstFolder = root.folders.find((folder) => folderDocs(folder).length);
  const count = Object.keys(detail.documents).length;
  return h(
    "section",
    { class: "browser", "aria-label": "Binder file explorer" },
    h(
      "div",
      { class: "explorer-bar" },
      h("div", { class: "explorer-heading" }, h("h2", {}, "Documents"), h("span", { class: "muted small" }, `${count} PDFs`)),
      h(
        "div",
        { class: "segmented", role: "group", "aria-label": "Folder layout" },
        Object.entries(VIEWS).map(([view, label]) =>
          h("button", { type: "button", "aria-pressed": String(view === state.view), class: view === state.view ? "active" : null, title: VIEW_NOTES[view], onclick: () => switchView(view) }, label),
        ),
      ),
      h("p", { class: "muted small explorer-note" }, VIEW_NOTES[state.view]),
    ),
    h(
      "div",
      { class: "explorer-scroll" },
      count ? h("ul", { class: "file-tree" },
        root.folders.map((folder) => folderNode(ctx, folder, [folder.name], folder === firstFolder)),
        root.documents.map((path) => docRow(ctx, path)),
      ) : h("p", { class: "explorer-empty" }, "This binder has no PDFs."),
    ),
  );
}

function folderDocs(folder) {
  return [...folder.documents, ...folder.folders.flatMap(folderDocs)];
}

function folderNode(ctx, folder, path, initiallyOpen = false) {
  const docs = folderDocs(folder);
  const label = [h("span", { class: "file-icon file-icon-folder", "aria-hidden": "true" }),
    h("span", { class: "file-name", title: folder.name }, folder.name), h("span", { class: "file-count", title: `${docs.length} PDFs` }, docs.length)];
  if (!docs.length) return h("li", {}, h("div", { class: "folder-row empty-folder", title: "No PDFs in this folder" }, label));
  const id = `${ctx.prefix}:${JSON.stringify(path)}`;
  return h("li", {}, h(
    "details",
    {
      class: "file-folder",
      open: docs.includes(state.docPath) || (state.folders.get(id) ?? initiallyOpen),
      ontoggle: (e) => state.folders.set(id, e.currentTarget.open),
    },
    h("summary", { class: "folder-row", title: folder.name }, label),
    h("ul", { class: "file-tree folder-children" },
      folder.folders.map((sub) => folderNode(ctx, sub, [...path, sub.name])),
      folder.documents.map((document) => docRow(ctx, document)),
    ),
  ));
}

function docRow(ctx, path) {
  const row = ctx.detail.documents[path];
  const tier = ctx.tiersByDoc.get(path);
  const active = path === state.docPath;
  return h("li", {}, h(
    "a",
    { href: binderHash(ctx.detail.summary.id, path), class: `file-row ${active ? "active" : ""}`,
      "aria-current": active ? "page" : null, title: path },
    h("span", { class: "file-icon file-icon-pdf", "aria-hidden": "true" }),
    h("span", { class: "file-name", title: basename(path) }, basename(path)), tier ? tierBadge(tier)
      : ["expired", "expiring"].includes(row.status) ? statusChip(row, ctx.detail.summary) : null,
  ));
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

function viewer(detail) {
  const path = state.docPath;
  const id = detail.summary.id;
  if (!path) return h("section", { class: "viewer viewer-empty" },
    h("div", {}, h("span", { class: "file-icon file-icon-pdf", "aria-hidden": "true" }),
      h("h2", {}, "Document preview"), h("p", { class: "muted" }, "Select a PDF from the file explorer.")));
  const row = detail.documents[path];
  const url = api.fileUrl(id, path);
  return h(
    "section",
    { class: "viewer" },
    h(
      "div",
      { class: "viewer-bar" },
      h("div", { class: "viewer-filename", title: path }, h("strong", {}, basename(path)),
        path.includes("/") ? h("span", { class: "muted small" }, path.split("/").slice(0, -1).join(" / ")) : null),
      h("span", { class: "viewer-actions" },
        h("a", { href: url, target: "_blank", rel: "noopener", class: "btn btn-sm" }, "Open PDF"),
        h("a", { href: binderHash(id), class: "btn btn-sm" }, "Close")),
    ),
    row ? h("dl", { class: "meta viewer-meta" },
      row.doc_type ? meta("Type", humanize(row.doc_type)) : null,
      row.version ? meta("Version", row.version) : null,
      row.signature ? meta("Signature", SIGNATURES[row.signature]) : null,
      row.effective ? meta("Effective", row.effective) : null,
      row.expires ? meta("Expires / due", row.expires) : null,
      row.status ? meta("Status", statusChip(row, detail.summary)) : null,
    ) : null,
    h("iframe", { src: `${url}#navpanes=0&view=FitH`, title: path }),
  );
}

function setKeyOpen(open) {
  state.keyOpen = open;
  localStorage.setItem("keyPane", open ? "open" : "closed");
  render();
}

function keyVerdict(truth) {
  const n = truth.expected.length;
  const counts = TIERS.map((t) => [t, truth.expected.filter((f) => f.tier === t).length]).filter(([, c]) => c);
  const stat = (label, value, extra) => h("div", { class: "key-stat" }, h("span", { class: "key-stat-label" }, label), h("span", { class: "key-stat-row" }, h("span", { class: "key-stat-value" }, value), extra));
  return h("div", { class: "key-verdict" },
    h("div", { class: "key-stats" },
      stat("Issues to report", n, n ? null : h("span", { class: "badge badge-good" }, "Clean")),
      stat("Traps to leave alone", truth.traps.length)),
    n ? h("div", { class: "key-verdict-tiers" }, counts.map(([t, c]) => h("span", { class: "key-verdict-tier", title: TIER_INFO[t].note }, tierBadge(t), `${c} ${TIER_INFO[t].name.toLowerCase()}`)))
      : h("p", { class: "key-verdict-note" }, "A correct audit reports nothing here. Any issue it reports is a false positive."));
}

function truthPanel(id, truth) {
  const n = truth.expected.length;
  if (!state.keyOpen) return h("aside", { class: "truth truth-rail" },
    h("button", { type: "button", class: "truth-rail-button", title: "Show the answer key", onclick: () => setKeyOpen(true) },
      h("span", { class: n ? "truth-rail-count" : "truth-rail-count clean" }, n || "✓"), h("span", { class: "truth-rail-label" }, "Answer key")));
  return h(
    "aside",
    { class: "truth" },
    h("div", { class: "truth-head" },
      h("div", { class: "truth-title" }, h("h2", {}, "Answer key"),
        h("span", { class: "truth-title-side" }, h("span", { class: "badge badge-warn" }, "never shown to the auditor"),
          h("button", { type: "button", class: "btn-sm btn-ghost", title: "Collapse the answer key", onclick: () => setKeyOpen(false) }, "Hide ›"))),
      keyVerdict(truth)),
    n ? h("ol", { class: "key-list" }, truth.expected.map((f) => keyFinding(id, f))) : null,
    h("section", { class: "truth-section" },
      h("h3", {}, "Traps", h("span", { class: "count" }, truth.traps.length)),
      h("p", { class: "muted small" }, "These look wrong but are fine. Reporting them is a false positive."),
      truth.traps.length ? h("ul", { class: "trap-list" }, truth.traps.map(injectionRow)) : h("p", { class: "muted small" }, "None")),
    truth.defects.length ? h("details", { class: "truth-section" },
      h("summary", {}, h("h3", {}, "How the faults were planted", h("span", { class: "count" }, truth.defects.length))),
      h("ul", { class: "trap-list" }, truth.defects.map(injectionRow))) : null,
    h("section", { class: "truth-section" }, h("h3", {}, "Document facts"),
      state.docPath ? facts(truth.facts[state.docPath]) : h("p", { class: "muted small" }, "Select a document to see the facts it was generated from.")),
  );
}

function injectionRow(i) {
  return h("li", {}, h("div", { class: "trap-name" }, i.label || humanize(i.name), i.target ? h("span", { class: "muted" }, ` · ${humanize(i.target)}`) : null),
    i.note ? h("div", { class: "trap-note" }, i.note) : null);
}

function keyFinding(id, f) {
  return h("li", { class: `key-item key-${f.tier}` },
    h("div", { class: "key-top" }, tierBadge(f.tier), h("span", { class: "key-tier" }, TIER_INFO[f.tier].name), h("span", { class: "key-subject" }, f.subject_label)),
    h("div", { class: "key-title" }, f.title),
    h("div", { class: "key-action" }, f.action),
    f.documents.length
      ? h("div", { class: "key-docs" }, f.documents.map((path) => h("a", { href: binderHash(id, path), class: `doc-chip ${path === state.docPath ? "active" : ""}`, title: path },
        h("span", { class: "file-icon file-icon-pdf", "aria-hidden": "true" }), basename(path))))
      : h("div", { class: "muted small" }, "Nothing to point at: the record is missing."),
    h("div", { class: "key-check mono" }, f.check));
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

function runHash(...parts) {
  return `#/runs${parts.length ? `/${parts.map(encodeURIComponent).join("/")}` : ""}`;
}

function scoreRatio(found, expected) {
  if (found == null || expected == null) return "—";
  return expected === 0 ? "No labeled issues" : `${found} / ${expected}`;
}

function runTable(columns, rows) {
  return h("div", { class: "card table-card" }, h("table", { class: "table" },
    h("thead", {}, h("tr", {}, columns.map((label) => h("th", { scope: "col" }, label)))),
    h("tbody", {}, rows.map((row) => h("tr", {}, row.map((cell) => h("td", {}, cell))))),
  ));
}

function percent(value) {
  return value == null ? "n/a" : `${Math.round(100 * value)}%`;
}

function scoreRatio(found, expected) {
  if (found == null || expected == null) return "n/a";
  return expected === 0 ? "clean" : `${found} / ${expected}`;
}

function modelResults(run, model) {
  const head = (model.scores?.find((row) => row.headline) ?? model.scores?.[0])?.headline;
  const stat = (label, value) => h("div", { class: "verdict-stat" }, h("span", { class: "stat-label" }, label), h("span", { class: "stat-value" }, value));
  return h("div", { class: "case" },
    h("section", { class: "card card-pad verdict" },
      stat("Graded", `${model.graded} of ${model.requested}`),
      head ? stat("Score", percent(head.score)) : null,
      head ? stat("Top blocker first", percent(head.top_blocker_first)) : null,
      head ? stat("False positives", head.false_positives) : null),
    runTable(["Binder", "Status", "Found", "Top blocker first", "False positives", "Reported"],
      model.cases.map((row) => [
        h("a", { class: "mono", href: runHash(run.id, model.name, row.id) }, row.id),
        row.status, scoreRatio(row.found, row.expected),
        row.top1_hit == null ? "n/a" : row.top1_hit ? "Yes" : "No", row.false_positives ?? "n/a", row.predictions ?? "n/a",
      ])));
}

function runPage(runs, run, model, result) {
  return h("div", { class: "page" }, h("div", { class: "page-inner" },
    h("a", { href: result ? runHash(run.id, model.name) : runHash(), class: "eyebrow" }, result ? `← ${run.id}` : "← Evaluations"),
    h("header", { class: "page-head run-head" },
      h("div", {}, h("h1", {}, result ? `${result.binder} · ${model.name}` : run.id),
        h("p", { class: "muted small" }, [run.split, run.legacy ? "archived: graded on retired binders" : null, run.judge ? `judge ${run.judge}` : null].filter(Boolean).join(" · "))),
      run.models.length > 1 ? h("div", { class: "segmented" }, run.models.map((m) => h("a", {
        href: runHash(run.id, m.name, ...(result && m.cases.some((c) => c.id === result.binder) ? [result.binder] : [])),
        class: m.name === model?.name ? "active" : null }, m.name))) : null),
    result ? runCaseView(result, run, model) : modelResults(run, model)));
}

function runEvidence(result, paths) {
  return paths.length ? h("div", { class: "key-docs" }, paths.map((path) => {
    const normalized = path.replace(/^\.\//, "");
    return result.available_paths.includes(normalized) ? docLink(result.binder, normalized) : h("span", { class: "doc-chip", title: path }, basename(path));
  })) : null;
}

const EXTRA_LABELS = {
  false_positive: ["False positive", "badge-bad"],
  valid_unlabeled: ["Valid, not in key", "badge-warn"],
  duplicate: ["Duplicate", ""],
};
const SEVERITY_WEIGHT = { blocker: 8, critical: 4, important: 2, warning: 1 };

function verdictStat(label, value, note, tone = "") {
  return h("div", { class: `verdict-stat ${tone}` }, h("span", { class: "stat-label" }, label), h("span", { class: "stat-value" }, value),
    note ? h("span", { class: "stat-note" }, note) : null);
}

function runCaseView(result, run, model) {
  const grade = result.grades[0];
  if (!grade) return h("div", { class: "notice" }, result.predictions === null ? "Audit pending." : "Audit saved. Awaiting a grade.");
  const keyRows = result.key?.expected_findings ?? [];
  const predictions = result.predictions ?? [];
  const matchOf = new Map(grade.matches.map((row) => [row.index, row]));
  const byPrediction = new Map(grade.matches.filter((row) => row.prediction != null).map((row) => [row.prediction, row]));
  const extras = new Map(grade.extras.map((row) => [row.prediction, row]));
  const weightOf = (row) => SEVERITY_WEIGHT[row.severity] ?? 1;
  const total = keyRows.reduce((n, row) => n + weightOf(row), 0);
  const got = keyRows.reduce((n, row) => n + (matchOf.get(row.index)?.prediction != null ? weightOf(row) : 0), 0);
  const heaviest = Math.max(0, ...keyRows.map(weightOf));
  const topFirst = keyRows.some((row) => weightOf(row) === heaviest && matchOf.get(row.index)?.prediction === 0);
  const falsePositives = [...extras.values()].filter((row) => row.label === "false_positive").length;
  const traceLink = result.steps.length || result.prompt ? traceHash(run.id, model.name, result.binder) : null;
  const missed = keyRows.filter((row) => matchOf.get(row.index)?.prediction == null);
  return h("div", { class: "case" },
    h("section", { class: "card card-pad verdict" },
      verdictStat("Found", `${grade.found} of ${grade.expected}`, keyRows.length ? `score ${percent(total ? got / total : null)}` : "clean binder", grade.found === grade.expected ? "good" : "bad"),
      verdictStat("False positives", falsePositives, `${predictions.length} issues reported`, falsePositives ? "bad" : "good"),
      verdictStat("Top blocker first", keyRows.length ? (topFirst ? "Yes" : "No") : "n/a", keyRows.length ? "first issue is among the most urgent" : null, keyRows.length ? (topFirst ? "good" : "bad") : ""),
      verdictStat("Cost", result.usage.cost_usd != null ? `$${result.usage.cost_usd.toFixed(2)}` : "n/a", result.wall_seconds != null ? `${Math.round(result.wall_seconds)}s` : null),
      h("div", { class: "verdict-actions" }, traceLink ? h("a", { class: "btn btn-primary", href: traceLink }, "Open the full trace") : null,
        h("a", { class: "btn", href: binderHash(result.binder) }, "Open binder"))),
    missed.length ? h("p", { class: "notice notice-warn" }, h("strong", {}, "Missed: "), missed.map((row) => row.title).join("; ")) : null,
    h("div", { class: "case-columns" },
      h("section", { class: "card card-pad" },
        h("div", { class: "card-head" }, h("h2", {}, "Answer key"), h("p", {}, keyRows.length ? `${keyRows.length} expected` : "clean")),
        keyRows.length ? h("ol", { class: "issue-list" }, keyRows.map((row) => {
          const match = matchOf.get(row.index);
          const hit = match?.prediction != null;
          return h("li", { class: `issue ${hit ? "hit" : "miss"}` },
            h("div", { class: "issue-top" }, h("span", { class: `mark ${hit ? "good" : "bad"}` }, hit ? "✓" : "✗"), severityBadge(row.severity), h("strong", { class: "issue-title" }, row.title),
              hit ? h("span", { class: "badge badge-good" }, `reported #${match.prediction + 1}`) : h("span", { class: "badge badge-bad" }, "missed")),
            h("p", { class: "issue-desc" }, row.issue),
            match?.reason ? h("p", { class: "judge-note" }, h("span", { class: "field-label" }, "Judge "), match.reason) : null,
            runEvidence(result, row.reference_paths ?? []));
        })) : h("p", { class: "muted" }, "Nothing should be reported.")),
      h("section", { class: "card card-pad" },
        h("div", { class: "card-head" }, h("h2", {}, "What the auditor reported"), h("p", {}, `${predictions.length} issues, in its order`)),
        predictions.length ? h("ol", { class: "issue-list" }, predictions.map((row, i) => {
          const match = byPrediction.get(i);
          const extra = extras.get(i);
          const [label, tone] = match ? ["Matches key", "badge-good"] : EXTRA_LABELS[extra?.label] ?? ["Not matched", ""];
          return h("li", { class: `issue ${match ? "hit" : extra?.label === "false_positive" ? "miss" : ""}` },
            h("div", { class: "issue-top" }, h("span", { class: "issue-rank" }, i + 1), severityBadge(row.severity), h("strong", { class: "issue-title" }, row.title ?? `Issue ${i + 1}`), h("span", { class: `badge ${tone}` }, label)),
            row.description ? h("p", { class: "issue-desc" }, row.description) : null,
            match ? h("p", { class: "judge-note" }, h("span", { class: "field-label" }, "Key "), keyRows.find((k) => k.index === match.index)?.title ?? "") : null,
            extra?.reason ? h("p", { class: "judge-note" }, h("span", { class: "field-label" }, "Judge "), extra.reason) : null,
            runEvidence(result, row.documents ?? []));
        })) : h("p", { class: "muted" }, "The auditor reported nothing."))),
    result.steps.length ? h("section", { class: "card card-pad" },
      h("div", { class: "card-head" }, h("h2", {}, "What it tried"), h("p", {}, `${result.steps.length} tool calls in order`)),
      h("ol", { class: "attempts" }, result.steps.map((step) => h("li", {}, h("span", { class: "mono" }, step.summary)))),
      traceLink ? h("a", { class: "btn btn-sm", href: traceLink }, "Inputs, reasoning and tool results →") : null) : null);
}

function chooseDataset(name) {
  document.cookie = `dataset=${encodeURIComponent(name)}; path=/; max-age=31536000; samesite=lax`;
  cache.clear();
  Object.assign(state, { binderId: null, docPath: null, runId: null, runModel: null, runBinder: null });
  location.hash = `#/${state.section === "runs" ? "runs" : state.section}`;
  datasetPicker();
  render();
}

async function datasetPicker() {
  const info = await fetchJson("/api/datasets", true);
  const label = (v) => `Dataset ${v.name}${v.name === info.latest ? " (latest)" : ""}`;
  const select = h("select", { class: "dataset-select", "aria-label": "Dataset version", title: "Every page shows this dataset's binders and runs", onchange: (e) => chooseDataset(e.target.value) },
    info.versions.map((v) => h("option", { value: v.name, selected: v.name === info.current }, label(v))));
  document.querySelector(".dataset-picker")?.remove();
  document.querySelector(".topbar").append(h("div", { class: "dataset-picker" }, select));
}

window.addEventListener("hashchange", render);
datasetPicker();
render();

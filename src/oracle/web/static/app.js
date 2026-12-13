const TIERS = ["P0", "P1", "P2", "P3"];
const SPLITS = ["dev", "holdout"];
const ACRONYMS = { irb: "IRB", ind: "IND", pi: "PI", cv: "CV", gcp: "GCP", id: "ID", ib: "IB", fdf: "FDF", ecg: "ECG", bp: "BP" };
const LAYOUTS = { florence: "Numbered folders", nih: "NIH-style tabs", flat: "No folders" };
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
  truth: localStorage.getItem("truth") === "on",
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
  trends: () => fetchJson("/api/trends", true),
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
  document.body.classList.toggle("truth-on", state.truth);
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
    { class: `tier tier-${worstTier(binder) ?? "none"}`, title: `${count} expected finding${count === 1 ? "" : "s"}` },
    count === 0 ? "clean" : count,
  );
}

const TIER_INFO = {
  P0: { name: "Regulatory gate", note: "A federal rule is not met. The site cannot lawfully start." },
  P1: { name: "Activation gate", note: "The sponsor or IRB will not activate the site until it is fixed." },
  P2: { name: "Before first participant", note: "Fix before enrolling anyone." },
  P3: { name: "Hygiene", note: "Track and tidy. Does not block activation." },
};

function splitNote(note) {
  const colon = note.indexOf(":");
  return colon > 0 && colon < 70 ? [note.slice(0, colon), note.slice(colon + 1).trim()] : [null, note];
}

function tierBar(counts, total = null) {
  const sum = TIERS.reduce((n, t) => n + counts[t], 0);
  const width = total ?? sum;
  return h("div", { class: "tier-bar", title: TIERS.map((t) => `${t} ${counts[t]}`).join(" · ") },
    sum ? TIERS.filter((t) => counts[t]).map((t) => h("span", { class: `seg seg-${t}`, style: `flex-grow:${counts[t]}` })) : h("span", { class: "seg seg-clean" }),
    width > sum ? h("span", { class: "seg seg-empty", style: `flex-grow:${width - sum}` }) : null);
}

function tierLegend() {
  return h("div", { class: "tier-legend" }, TIERS.map((t) => h("span", { title: TIER_INFO[t].note }, h("span", { class: `dot dot-${t}` }), `${t} ${TIER_INFO[t].name}`)));
}

function overview(binders) {
  const filter = state.binderFilter ?? "all";
  const shown = binders.filter((b) => filter === "all" || b.split === filter);
  const totals = Object.fromEntries(TIERS.map((t) => [t, binders.reduce((s, b) => s + b.findings_by_tier[t], 0)]));
  const allFindings = binders.reduce((s, b) => s + findingCount(b), 0);
  const most = Math.max(...binders.map(findingCount), 1);
  const setFilter = (value) => { state.binderFilter = value; render(); };
  const stat = (label, value, note) => h("div", { class: "card card-pad stat" }, h("span", { class: "stat-label" }, label), h("span", { class: "stat-value" }, value), note ? h("span", { class: "stat-note" }, note) : null);
  return h("div", { class: "page" }, h("div", { class: "page-inner" },
    h("header", { class: "page-head" }, h("h1", {}, "Binders"),
      h("p", { class: "muted" }, "Synthetic site binders and what a correct audit should report for each.")),
    h("div", { class: "stat-row" },
      stat("Binders", binders.length, SPLITS.map((sp) => `${binders.filter((b) => b.split === sp).length} ${sp}`).join(" · ")),
      stat("Expected findings", allFindings, `${binders.filter((b) => !findingCount(b)).length} binders should audit clean`),
      h("div", { class: "card card-pad stat stat-wide" }, h("span", { class: "stat-label" }, "Findings by tier"), tierBar(totals),
        h("div", { class: "tier-legend" }, TIERS.map((t) => h("span", { title: TIER_INFO[t].note }, h("span", { class: `dot dot-${t}` }), h("strong", {}, totals[t]), ` ${TIER_INFO[t].name}`))))),
    h("div", { class: "toolbar" },
      h("div", { class: "segmented", role: "group", "aria-label": "Split" },
        [["all", "All"], ["dev", "Dev"], ["holdout", "Holdout"]].map(([value, label]) => h("button", { type: "button", class: filter === value ? "active" : null, onclick: () => setFilter(value) }, label))),
      h("span", { class: "muted small" }, `${shown.length} binders`)),
    h("div", { class: "card table-card" }, h("table", { class: "table binder-table" },
      h("thead", {}, h("tr", {}, h("th", {}, "Binder"), h("th", {}, "Scenario"), h("th", {}, "Should report"), h("th", { class: "right" }, "Traps"))),
      h("tbody", {}, shown.map((b) => {
        const [headline, body] = splitNote(b.note);
        const count = findingCount(b);
        return h("tr", { class: "clickable", onclick: () => (location.hash = binderHash(b.id)) },
          h("td", { class: "binder-cell" },
            h("div", { class: "binder-id" }, h("span", { class: "mono" }, b.id), b.split === "holdout" ? h("span", { class: "badge badge-accent" }, "holdout") : null),
            h("div", { class: "binder-tags" }, h("span", { class: `badge ${b.difficulty === "hard" ? "badge-warn" : ""}` }, b.difficulty),
              h("span", { class: "badge badge-outline" }, b.under_ind ? "IND" : "Non-IND")),
            h("div", { class: "muted small" }, LAYOUTS[b.layout] ?? b.layout)),
          h("td", { class: "scenario-cell" }, headline ? h("div", { class: "scenario-head" }, headline) : null, h("div", { class: "scenario-body" }, body)),
          h("td", { class: "expect-cell" },
            h("div", { class: "expect-top" }, h("strong", {}, count ? `${count} finding${count === 1 ? "" : "s"}` : "Clean"), tierBar(b.findings_by_tier, most)),
            count ? h("ul", { class: "expect-list" }, b.expected.map((e) => h("li", {}, h("span", { class: `dot dot-${e.tier}`, title: `${e.tier} ${TIER_INFO[e.tier].name}` }),
              h("span", { class: "expect-title" }, e.title), h("span", { class: "expect-subject" }, e.subject))))
              : h("p", { class: "muted small" }, "Nothing should be reported.")),
          h("td", { class: "right traps-cell" }, b.traps.length ? h("span", { class: "badge", title: b.traps.map(humanize).join(", ") }, b.traps.length) : h("span", { class: "muted" }, "0")));
      })),
    )),
  ));
}

async function binderView(id) {
  const [detail, truth] = await Promise.all([api.binder(id), state.truth ? api.truth(id) : null]);
  const s = detail.summary;
  const [headline, body] = splitNote(s.note);
  return h(
    "div",
    { class: `binder ${state.docPath ? "reading" : "browsing"}` },
    h(
      "header",
      { class: "binder-head" },
      h("div", { class: "binder-title" },
        h("div", { class: "binder-nav" }, h("a", { href: "#/binders", class: "eyebrow" }, "← All binders"), neighbours(id)),
        h("div", { class: "binder-title-row" }, h("h1", { class: "mono" }, s.id),
          h("span", { class: `badge ${s.difficulty === "hard" ? "badge-warn" : ""}` }, s.difficulty),
          h("span", { class: "badge badge-outline" }, s.under_ind ? "IND study" : "Non-IND study"),
          s.split === "holdout" ? h("span", { class: "badge badge-accent" }, "holdout") : null),
        h("p", { class: "binder-note" }, headline ? h("strong", {}, `${headline}. `) : null, body)),
      h(
        "dl",
        { class: "meta" },
        meta("Audit date", s.as_of),
        meta("Planned activation", s.activation_date),
        meta("Filed as", LAYOUTS[s.layout] ?? s.layout),
      ),
    ),
    h("div", { class: "binder-body" }, browser(detail, truth), viewer(detail), truth ? truthPanel(id, truth) : null),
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
    h("span", { class: "file-name" }, folder.name), h("span", { class: "file-count", title: `${docs.length} PDFs` }, docs.length)];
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
    h("span", { class: "file-name" }, basename(path)), tier ? tierBadge(tier)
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

function truthPanel(id, truth) {
  const counts = Object.fromEntries(TIERS.map((t) => [t, truth.expected.filter((f) => f.tier === t).length]));
  const n = truth.expected.length;
  return h(
    "aside",
    { class: "truth" },
    h("div", { class: "truth-head" },
      h("div", { class: "truth-title" }, h("h2", {}, "Answer key"), h("span", { class: "badge badge-warn" }, "never shown to the auditor")),
      h("p", {}, n ? `A correct audit reports these ${n} finding${n === 1 ? "" : "s"}, most urgent first.` : "A correct audit reports nothing. This binder is clean."),
      n ? tierBar(counts) : null),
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
  return h("li", {}, h("div", { class: "trap-name" }, humanize(i.name), i.target ? h("span", { class: "muted" }, ` · ${humanize(i.target)}`) : null),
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

function runSidebar(runs) {
  return h("nav", { class: "binder-list", "aria-label": "Evaluation runs" },
    h("a", { href: runHash(), class: `overview-link ${state.runId ? "" : "active"}` }, "All evaluation runs"),
    runs.map((run) => h("a", { href: runHash(run.id), class: `binder-item ${run.id === state.runId ? "active" : ""}` },
      h("span", { class: "mono run-id" }, run.id, run.legacy ? h("span", { class: "split split-legacy" }, " legacy") : null),
      h("div", { class: "note" }, run.models.map((model) => model.name).join(" · ")),
    )),
  );
}

function runTable(columns, rows) {
  return h("div", { class: "run-table" }, h("table", { class: "grid" },
    h("thead", {}, h("tr", {}, columns.map((label) => h("th", { scope: "col" }, label)))),
    h("tbody", {}, rows.map((row) => h("tr", {}, row.map((cell) => h("td", {}, cell))))),
  ));
}

function ratioPercent(found, expected) {
  return found == null || !expected ? "—" : `${Math.round(100 * found / expected)}%`;
}

function percent(value) {
  return value == null ? "—" : `${Math.round(100 * value)}%`;
}

function usd(value) {
  return value == null ? "—" : "$" + value;
}

function headlineKpis(head) {
  return h("dl", { class: "run-kpis meta" },
    meta("Score", h("strong", {}, percent(head.score))),
    meta("Top blocker first", percent(head.top_blocker_first)),
    meta("F1", head.f1 ?? "—"),
    meta("Issues found", scoreRatio(head.found, head.expected)),
    meta("False positives", head.false_positives),
    head.auditor_usd === undefined ? null : meta("Auditor cost", usd(head.auditor_usd)),
    head.judge_usd === undefined ? null : meta("Grading cost", usd(head.judge_usd)),
    head.seconds_per_binder === undefined ? null : meta("Seconds per binder", head.seconds_per_binder ?? "—"),
  );
}

function scoreSource(source) {
  return source === "review in originating assistant session" ? "Assistant review" : source;
}

function runStatus(run) {
  if (run.models.every((model) => model.requested > 0 && model.graded === model.requested)) return "Complete";
  if (run.models.every((model) => model.audited === model.requested)) return "Awaiting grades";
  return "Partial run";
}

function runIndex(runs, trends) {
  if (!runs.length) return h("p", { class: "muted" }, "No saved evaluations. Run a calibration to see its cases here.");
  return h("div", { class: "run-index" }, agentTrends(trends, state.trendCohort, (key) => {
    state.trendCohort = key;
    render();
  }), runs.map((run) => {
    const status = runStatus(run);
    return h("section", { class: "run-card run-index-card" },
      h("div", { class: "run-index-heading" },
        h("h2", {}, h("a", { href: runHash(run.id) }, run.id), run.legacy ? h("span", { class: "split split-legacy", title: "Graded on binders the benchmark no longer holds" }, " legacy") : null),
        h("span", { class: `run-status ${status === "Complete" ? "complete" : ""}` }, status),
      ),
      run.models.map((model) => {
        const score = model.scores?.find((row) => row.headline) ?? model.scores?.[0];
        const head = score?.headline;
        return h("div", { class: "run-model-row" },
          h("div", {}, h("strong", {}, model.name),
            h("div", { class: "small muted" }, `${model.graded} of ${model.requested} binders graded`)),
          h("div", { class: "run-index-score", title: head ? "Score" : "Issue recall" },
            h("strong", {}, head ? percent(head.score) : score ? ratioPercent(score.found, score.expected) : "—"),
            h("span", { class: "small muted" }, head
              ? `top blocker first ${percent(head.top_blocker_first)} · F1 ${head.f1} · ${head.found} of ${head.expected} issues · ${head.false_positives} false positives`
              : score ? `${score.found} of ${score.expected} issues · ${scoreSource(score.source)}`
              : "No score yet")),
          h("a", { href: runHash(run.id, model.name), class: "run-button" }, "View results"),
        );
      }),
    );
  }));
}

function modelScorecard(score) {
  if (score.headline) return h("section", { class: "run-card model-scorecard" },
    h("h2", {}, scoreSource(score.source)), headlineKpis(score.headline));
  const { by_class: tiers, evidence_and_ranking: evidence, extra_findings: extras } = score;
  const metrics = [];
  if (evidence.matches_with_reference_paths) metrics.push(meta("Reference files cited",
    scoreRatio(evidence.matches_citing_reference_path, evidence.matches_with_reference_paths)));
  if (evidence.binders_with_labeled_blockers) metrics.push(meta("Binders with blockers ranked first",
    scoreRatio(evidence.binders_ranking_all_labeled_blockers_first, evidence.binders_with_labeled_blockers)));
  for (const [label, count] of Object.entries(extras ?? {})) metrics.push(meta(label, count));
  const tierRows = Object.entries(tiers).filter(([, row]) => row.expected > 0);
  return h("section", { class: "run-card model-scorecard" },
    h("h2", {}, scoreSource(score.source)),
    h("dl", { class: "run-kpis meta" },
      meta("Issue recall", h("strong", {}, ratioPercent(score.found, score.expected))),
      meta("Issues found", scoreRatio(score.found, score.expected)),
      meta("Correct severity", scoreRatio(score.severity_correct, score.expected)),
    ),
    tierRows.length ? runTable(["Expected tier", "Issues found", "Correct severity"],
      tierRows.map(([tier, row]) => [tierBadge(TIERS[Number(tier) - 1]), scoreRatio(row.found, row.expected),
        scoreRatio(row.severity_correct, row.expected)])) : null,
    metrics.length ? h("dl", { class: "meta run-score-meta" }, metrics) : null,
  );
}

function modelResults(run, model) {
  const showReview = model.reviewed_found != null;
  return h("div", { class: "model-results" },
    h("div", { class: "run-controls model-progress" },
      h("span", { class: "run-status" }, `${model.audited} of ${model.requested} audited`),
      h("span", { class: "run-status" }, `${model.graded} of ${model.requested} graded`),
      model.audit_seconds == null ? null : h("span", { class: "small muted" }, `${model.audit_seconds} s total audit time`),
    ),
    model.scores?.length ? h("div", { class: "run-score-grid" }, model.scores.map(modelScorecard))
      : h("p", { class: "notice run-card" }, "No graded score yet. Open an audited binder to see the saved findings."),
    h("h2", { class: "run-section-title" }, "Binder results"),
    runTable(["Binder", "Status", "Saved matches", ...(showReview ? ["Reviewed matches"] : []), "Top-1", "False positives", "Predictions"],
      model.cases.map((row) => [
        h("a", { class: "mono", href: runHash(run.id, model.name, row.id) }, row.id),
        row.status, scoreRatio(row.found, row.expected),
        ...(showReview ? [scoreRatio(row.reviewed_found, row.expected)] : []),
        row.top1_hit == null ? "—" : row.top1_hit ? "Hit" : "Miss", row.false_positives ?? "—", row.predictions ?? "—",
      ])),
  );
}

function runPage(runs, run, model, result, trends) {
  const modelLink = run && model ? runHash(run.id, model.name) : null;
  return h("div", { class: "page run-page" },
    h("header", { class: "page-head run-head" },
      h("div", {},
        result ? h("a", { href: modelLink, class: "eyebrow" }, "← Run results")
          : run ? h("a", { href: runHash(), class: "eyebrow" }, "← All evaluation runs") : null,
        h("h1", {}, result ? `Evaluation · ${result.binder}` : run?.id ?? "Evaluation Runs"),
        run ? h("p", { class: "muted run-id" }, [result ? run.id : run.split, run.legacy ? "legacy binders" : null, run.protocol].filter(Boolean).join(" · ")) : null,
      ),
      h("button", { type: "button", class: "run-button", onclick: render }, "Refresh"),
    ),
    run ? h("nav", { class: "run-controls", "aria-label": "Auditor model" },
      run.models.map((m) => h("a", {
        href: runHash(run.id, m.name, ...(result && m.cases.some((c) => c.id === result.binder) ? [result.binder] : [])),
        class: `run-button ${m.name === model?.name ? "selected" : ""}`,
        "aria-current": m.name === model?.name ? "page" : null,
      }, m.name)),
    ) : null,
    result ? runCaseView(result, run, model) : model ? modelResults(run, model) : runIndex(runs, trends),
  );
}

function runEvidence(result, paths) {
  return paths.length ? h("ul", { class: "run-evidence" }, paths.map((path) => {
    const normalized = path.replace(/^\.\//, "");
    return h("li", {}, result.available_paths.includes(normalized)
      ? h("a", { href: binderHash(result.binder, normalized), title: path }, basename(path))
      : h("span", { class: "muted", title: path }, path));
  })) : null;
}

function severityBadge(severity) {
  return tierBadge({ blocker: "P0", critical: "P1", important: "P2", warning: "P3" }[severity], humanize(severity ?? "unknown"));
}

function runCaseView(result, run, model) {
  const primary = result.grades[0];
  const labels = new Map(result.key?.expected_findings.map((row) => [row.index, row]) ?? []);
  const accepted = new Map(primary?.matches.map((row) => [row.index, row.prediction]) ?? []);
  const keyRows = result.key?.expected_findings;
  return h("div", { class: "run-detail" },
    h("div", { class: "run-controls" },
      h("a", { href: binderHash(result.binder), class: "run-button" }, "Open binder"),
      result.input_mode ? h("span", { class: "muted small" }, `Input ${humanize(result.input_mode)}`) : null,
      result.wall_seconds == null ? null : h("span", { class: "muted small" }, `${result.wall_seconds} s audit`),
      result.extraction_model ? h("span", { class: "muted small" }, `Tool extraction ${result.extraction_model} · ${usd(result.tool_cost_usd)}`) : null,
    ),
    modelTraceView(result),
    result.has_graph ? graphSection(run.id, model.name, result.binder) : null,
    result.grades.length ? h("div", { class: "run-score-grid" }, result.grades.map((grade) =>
      h("section", { class: "run-card" }, h("h2", {}, scoreSource(grade.source)),
        h("dl", { class: "meta" },
          meta("Issues found", scoreRatio(grade.found, grade.expected)),
          meta("Correct severity", scoreRatio(grade.severity_correct, grade.expected)),
        ),
      ))) : h("p", { class: "notice" }, result.predictions === null ? "Audit pending." : "Audit saved. Awaiting a grade."),
    h("div", { class: "run-columns" },
      h("section", { class: "run-card" },
        h("h2", {}, "Answer key"),
        result.key_source ? h("p", { class: "small muted" }, result.key_source) : null,
        keyRows?.length ? h("ol", { class: "run-findings" }, keyRows.map((row) => {
          const match = accepted.get(row.index);
          return h("li", {}, h("div", { class: "finding-head" }, severityBadge(row.severity), h("strong", {}, row.title)),
            h("p", { class: "small muted mono" }, `${row.check} · ${row.subject}`),
            h("p", {}, row.issue), runEvidence(result, row.reference_paths ?? []),
            primary ? match == null ? h("span", { class: "small muted" }, "Missed") : h("button", {
              type: "button", class: "run-button small", onclick: () => document.getElementById(`prediction-${match}`)?.scrollIntoView({ block: "center" }),
            }, `Prediction ${match + 1}`) : null,
          );
        })) : h("p", { class: "muted" }, keyRows ? "No labeled issues." : "Answer key unavailable for this run."),
      ),
    ),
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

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
  docPage: null,
  runId: null,
  runModel: null,
  runBinder: null,
  ontologyProfile: null,
  ontologyRoute: null,
  keyOpen: localStorage.getItem("keyPane") !== "closed",
  view: localStorage.getItem("view") === "filed" ? "filed" : "organized",
  folders: new Map(),
  documentSearchBinder: null,
  documentSearch: "",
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
    const request = fetch(url).then((response) => {
      if (!response.ok) throw new Error(`${response.status} ${url}`);
      return response.json();
    }).catch((error) => {
      if (cache.get(url) === request) cache.delete(url);
      throw error;
    });
    cache.set(url, request);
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

function decodeHashPart(value) {
  try { return decodeURIComponent(value); } catch { return value; }
}

function binderHash(id, path = null, page = null) {
  const binder = `#/binders/${encodeURIComponent(id)}`;
  const anchor = /^[1-9]\d*$/.test(String(page)) ? `?page=${page}` : "";
  return path ? `${binder}/doc/${encodeURIComponent(path)}${anchor}` : binder;
}

function parseHash() {
  const [, section = "runs", id = null, kind, ...rest] = location.hash.split("/");
  if (section === "agent") {
    location.replace("#/chat");
    return;
  }
  state.section = ["binders", "ontology", "chat", "trace"].includes(section) ? section : "runs";
  const binderTab = state.section === "ontology" && id === "binder";
  state.ontologyProfile = state.section === "ontology" && id && !binderTab ? decodeHashPart(id) : null;
  state.ontologyRoute = binderTab
    ? { binder: kind ? decodeHashPart(kind) : null, source: rest[0] ? decodeHashPart(rest[0]) : "truth", focus: rest[1] ? decodeHashPart(rest[1]) : null }
    : null;
  state.binderId = state.section === "binders" && id ? decodeHashPart(id) : null;
  if (state.binderId && state.binderId !== state.documentSearchBinder) {
    state.documentSearchBinder = state.binderId;
    state.documentSearch = "";
  }
  const doc = state.section === "binders" && kind === "doc" ? rest.join("/") : "";
  const page = /\?page=([1-9]\d*)$/.exec(doc);
  state.docPath = doc ? decodeHashPart(page ? doc.slice(0, page.index) : doc) : null;
  state.docPage = page?.[1] ?? null;
  state.runId = state.section === "runs" && id ? decodeHashPart(id) : null;
  state.runModel = state.section === "runs" && kind ? decodeHashPart(kind) : null;
  state.runBinder = state.section === "runs" && rest[0] ? decodeHashPart(rest[0]) : null;
}

async function render() {
  const version = ++renderVersion;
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
      const page = h("div", { class: "page" }, evalsIndex());
      if (version !== renderVersion) return;
      side.replaceChildren();
      content.replaceChildren(page);
      delete content.dataset.binderId;
      return;
    }
    const binderId = state.binderId;
    const binderPage = binderId ? Promise.all([api.binder(binderId), api.truth(binderId)]) : null;
    const [binders, detail, datasetInfo] = await Promise.all([api.binders(), binderPage, binderId ? null : fetchJson("/api/datasets?summary=false", true)]);
    if (version !== renderVersion) return;
    state.binderIds = binders.map((b) => b.id);
    const sameBinder = content.dataset.binderId === String(state.binderId);
    const scrolled = [".explorer-scroll", ".truth"].map((sel) => [sel, document.querySelector(sel)?.scrollTop ?? 0]);
    const body = detail ? binderView(...detail) : overview(binders, datasetInfo);
    side.replaceChildren(sidebar(binders));
    content.replaceChildren(body);
    content.dataset.binderId = state.binderId;
    for (const [sel, top] of sameBinder ? scrolled : []) {
      const el = document.querySelector(sel);
      if (el) el.scrollTop = top;
    }
    document.querySelector(".file-row.active")?.scrollIntoView({ block: "nearest" });
  } catch (error) {
    if (version === renderVersion) content.replaceChildren(h("div", { class: "empty" },
      h("p", {}, `Could not load: ${error.message}`), h("button", { type: "button", onclick: render }, "Try again")));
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

function datasetPicker(info) {
  if (!info || info.versions.length < 2) return null;
  const here = info.versions.find((v) => v.name === info.current);
  return h("div", { class: "card card-pad dataset-card" },
    h("div", { class: "dataset-card-head" },
      h("span", { class: "stat-label" }, "Dataset"),
      h("div", { class: "dataset-steps", role: "group", "aria-label": "Dataset versions" }, info.versions.map((v) => h("button", {
        type: "button", class: v.name === info.current ? "active" : null, "aria-pressed": String(v.name === info.current), onclick: () => chooseDataset(v.name), title: v.name === info.latest ? "Latest" : null }, v.name))),
      h("span", { class: "muted small" }, "Each version was built to be harder than the one before.")),
    here?.summary ? h("p", { class: "dataset-note" }, here.summary) : null);
}

function overview(binders, datasetInfo) {
  const filter = state.binderFilter ?? "all";
  const shown = binders.filter((b) => filter === "all" || b.split === filter);
  const totals = Object.fromEntries(TIERS.map((t) => [t, binders.reduce((s, b) => s + b.findings_by_tier[t], 0)]));
  const allFindings = binders.reduce((s, b) => s + findingCount(b), 0);
  const setFilter = (value) => { state.binderFilter = value; render(); };
  const stat = (label, value, note) => h("div", { class: "card card-pad stat" }, h("span", { class: "stat-label" }, label), h("span", { class: "stat-value" }, value), note ? h("span", { class: "stat-note" }, note) : null);
  return h("div", { class: "page" }, h("div", { class: "page-inner" },
    h("header", { class: "page-head" }, h("h1", {}, "Binders"),
      h("p", { class: "muted" }, "Synthetic site binders and what a correct audit should report for each.")),
    datasetPicker(datasetInfo),
    h("div", { class: "stat-row" },
      stat("Binders", binders.length, SPLITS.map((sp) => `${binders.filter((b) => b.split === sp).length} ${sp}`).join(" · ")),
      h("div", { class: "card card-pad stat stat-wide" }, h("span", { class: "stat-label" }, `Issues to report · ${allFindings}`),
        h("div", { class: "tier-counts" }, TIERS.map((t) => h("div", { class: "tier-count", title: TIER_INFO[t].note }, h("span", { class: "tier-count-value" }, totals[t]), h("span", { class: "tier-count-name" }, tierBadge(t), TIER_INFO[t].name)))))),
    h("div", { class: "toolbar" },
      h("div", { class: "segmented", role: "group", "aria-label": "Split" },
        [["all", "All"], ["dev", "Dev"], ["holdout", "Holdout"]].map(([value, label]) => h("button",
          { type: "button", "aria-pressed": String(filter === value), class: filter === value ? "active" : null, onclick: () => setFilter(value) }, label))),
      h("span", { class: "muted small" }, `${shown.length} binders`)),
    h("div", { class: "card table-card" }, h("table", { class: "table binder-table" },
      h("thead", {}, h("tr", {}, h("th", {}, "Binder"), h("th", {}, "Scenario"), h("th", {}, "Should report"))),
      h("tbody", {}, shown.map((b) => {
        const [headline] = splitNote(b.note);
        const count = findingCount(b);
        return h("tr", { class: "clickable", onclick: () => (location.hash = binderHash(b.id)) },
          h("td", { class: "binder-cell" },
            h("div", { class: "binder-id" }, h("a", { href: binderHash(b.id), class: "mono", "aria-label": `Open binder ${b.id}` }, b.id),
              b.split === "holdout" ? h("span", { class: "badge badge-accent" }, "holdout") : null),
            h("div", { class: "binder-tags" }, h("span", { class: "badge badge-outline" }, b.under_ind ? "IND" : "Non-IND")),
            h("div", { class: "muted small" }, LAYOUTS[b.layout] ?? b.layout)),
          h("td", { class: "scenario-cell" }, h("div", { class: "scenario-head" }, b.title || headline || b.note),
            b.blurb ? h("p", { class: "scenario-blurb" }, b.blurb) : null),
          h("td", { class: "expect-cell" },
            h("div", { class: "expect-top" }, count ? h("strong", {}, `${count} issue${count === 1 ? "" : "s"}`) : h("span", { class: "badge badge-good" }, "✓ Clean")),
            count ? keyGroups(b.expected, { tag: "ul", class: "expect-list" }, (e) => h("li", {}, h("span", { class: `dot dot-${e.tier}`, title: `${e.tier} ${TIER_INFO[e.tier].name}` }),
              h("span", { class: "expect-title" }, e.title), h("span", { class: "expect-subject", title: e.subject }, e.subject)))
              : h("p", { class: "muted small" }, "A correct audit reports no issues.")));
      })),
    )),
  ));
}

function binderView(detail, truth) {
  const id = detail.summary.id;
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
          h("span", { class: "badge badge-outline" }, s.under_ind ? "IND study" : "Non-IND study"),
          s.split === "holdout" ? h("span", { class: "badge badge-accent" }, "holdout") : null),
        h("p", { class: "binder-note" }, body.replace(/^./, (c) => c.toUpperCase())),
        h("div", { class: "binder-links" },
          s.split === "dev" ? h("a", { href: `#/chat/new/${encodeURIComponent(s.id)}`, class: "btn btn-primary btn-sm" }, "Audit this binder") : null,
          h("a", { href: `#/ontology/binder/${encodeURIComponent(s.id)}`, class: "btn btn-sm" }, "See it on the ontology graph →"))),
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
  const ctx = { detail, tiersByDoc, view: state.view, prefix: `${detail.summary.id}:${state.view}` };
  const count = Object.keys(detail.documents).length;
  const results = h("div", { class: "explorer-scroll" }, explorerContents(ctx));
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
      h("input", {
        class: "explorer-search",
        type: "search",
        placeholder: "Search documents",
        "aria-label": "Search by file name or document type",
        value: state.documentSearch,
        oninput: (event) => {
          state.documentSearch = event.currentTarget.value;
          results.replaceChildren(explorerContents(ctx));
          results.scrollTop = 0;
        },
      }),
    ),
    results,
  );
}

function explorerContents(ctx) {
  const { detail, view } = ctx;
  const documents = Object.entries(detail.documents);
  const query = state.documentSearch.trim().toLowerCase();
  if (!query) {
    const root = detail[view];
    const firstFolder = root.folders.find((folder) => folderDocs(folder).length);
    return documents.length ? h("ul", { class: "file-tree" },
      root.folders.map((folder) => folderNode(ctx, folder, [folder.name], folder === firstFolder)),
      root.documents.map((path) => docRow(ctx, path)),
    ) : h("p", { class: "explorer-empty" }, "This binder has no PDFs.");
  }

  const matches = documents.filter(([path, row]) =>
    `${path} ${row.doc_type ?? ""} ${row.doc_type ? humanize(row.doc_type) : ""}`.toLowerCase().includes(query));
  const resultCtx = { ...ctx, search: true };
  const summary = h("p", { class: "explorer-results muted small", role: "status" }, `${matches.length} matching PDF${matches.length === 1 ? "" : "s"}`);
  if (!matches.length) return h("div", {}, summary, h("p", { class: "explorer-empty" }, "No files or document types match that search."));
  return h("div", {}, summary, h("ul", { class: "file-tree search-results" }, matches.map(([path]) => docRow(resultCtx, path))));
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
    ctx.search ? h("span", { class: "file-label" },
      h("span", { class: "file-name", title: basename(path) }, basename(path)),
      h("span", { class: "file-meta", title: path }, [path.includes("/") ? path.split("/").slice(0, -1).join(" / ") : "Binder root", row.doc_type ? humanize(row.doc_type) : "Unknown type"].join(" · ")),
    ) : h("span", { class: "file-name", title: basename(path) }, basename(path)),
    tier ? tierBadge(tier)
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
  if (!row) return h("section", { class: "viewer viewer-empty" },
    h("div", {}, h("h2", {}, "Document unavailable"), h("p", { class: "muted" }, path),
      h("a", { href: binderHash(id), class: "btn" }, "Back to documents")));
  const url = api.fileUrl(id, path);
  const page = state.docPage ? `page=${state.docPage}&` : "";
  return h(
    "section",
    { class: "viewer" },
    h(
      "div",
      { class: "viewer-bar" },
      h("div", { class: "viewer-filename", title: path }, h("strong", {}, basename(path)),
        path.includes("/") ? h("span", { class: "muted small" }, path.split("/").slice(0, -1).join(" / ")) : null),
      h("span", { class: "viewer-actions" },
        h("a", { href: state.docPage ? `${url}#page=${state.docPage}` : url, target: "_blank", rel: "noopener", class: "btn btn-sm" }, "Open PDF"),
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
    h("iframe", { src: `${url}#${page}navpanes=0&view=FitH`, title: path }),
  );
}

function setKeyOpen(open) {
  state.keyOpen = open;
  localStorage.setItem("keyPane", open ? "open" : "closed");
  render();
}

const CATEGORIES = {
  cv: "CVs", delegation: "Delegation", deviation: "Deviations", document: "Documents", equipment: "Equipment", financial_disclosure: "Financial disclosure",
  form1572: "Form 1572", ib: "Investigator's brochure", identity: "Identity", ip: "Investigational product", ip_label: "IP label", irb: "IRB",
  lab: "Laboratories", license: "Licenses", pi: "Principal investigator", training: "Training", consent: "Consent", protocol: "Protocol",
};
const categoryOf = (finding) => finding.check.split(".")[0];
const categoryName = (key) => CATEGORIES[key] ?? humanize(key);

function keyGroups(findings, list, row) {
  const groups = new Map();
  for (const finding of findings) {
    const key = categoryOf(finding);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(finding);
  }
  const worst = (items) => Math.min(...items.map((f) => TIERS.indexOf(f.tier)));
  const ordered = [...groups].sort(([, a], [, b]) => worst(a) - worst(b) || b.length - a.length);
  const tiers = TIERS.map((t) => [t, findings.filter((f) => f.tier === t).length]).filter(([, c]) => c);
  return h("div", { class: "key-groups", onclick: (ev) => ev.stopPropagation() },
    h("div", { class: "key-tier-counts" }, tiers.map(([t, c]) => h("span", { class: "key-verdict-tier", title: TIER_INFO[t].note }, tierBadge(t), `${c} ${TIER_INFO[t].name.toLowerCase()}`)),
      h("span", { class: "muted small" }, `in ${ordered.length} ${ordered.length === 1 ? "category" : "categories"}`)),
    ordered.map(([key, items]) => h("details", { class: "key-group" },
      h("summary", {}, h("span", { class: "key-group-name" }, categoryName(key)), h("span", { class: "count" }, items.length),
        h("span", { class: "key-group-tiers" }, TIERS.filter((t) => items.some((f) => f.tier === t)).map((t) => h("span", { class: `dot dot-${t}`, title: `${items.filter((f) => f.tier === t).length} × ${t} ${TIER_INFO[t].name}` })))),
      h(list.tag, { class: list.class }, items.map(row)))));
}

function keyTraps(traps, name, note) {
  return h("details", { class: "key-group key-traps" },
    h("summary", {}, h("span", { class: "key-group-name" }, "Traps to leave alone"), h("span", { class: "count" }, traps.length)),
    note ? h("p", { class: "muted small" }, note) : null, h("ul", { class: "trap-list" }, traps.map(name)));
}

function keyVerdict(truth) {
  const n = truth.expected.length;
  const stat = (label, value, extra) => h("div", { class: "key-stat" }, h("span", { class: "key-stat-label" }, label), h("span", { class: "key-stat-row" }, h("span", { class: "key-stat-value" }, value), extra));
  return h("div", { class: "key-verdict" },
    h("div", { class: "key-stats" },
      stat("Issues to report", n, n ? null : h("span", { class: "badge badge-good" }, "Clean")),
      stat("Traps to leave alone", truth.traps.length)),
    n ? null : h("p", { class: "key-verdict-note" }, "A correct audit reports nothing here. Any issue it reports is a false positive."));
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
    n ? keyGroups(truth.expected, { tag: "ol", class: "key-list" }, (f) => keyFinding(id, f)) : null,
    h("section", { class: "truth-section" },
      truth.traps.length ? keyTraps(truth.traps, injectionRow, "These look wrong but are fine. Reporting them is a false positive.")
        : h("h3", {}, "Traps", h("span", { class: "count" }, 0))),
    h("section", { class: "truth-section" }, h("h3", {}, "Document facts"),
      state.docPath ? facts(truth.facts[state.docPath]) : h("p", { class: "muted small" }, "Select a document to see the facts it was generated from.")),
  );
}

function injectionRow(i) {
  return h("li", {}, h("div", { class: "trap-name" }, i.label || humanize(i.name), i.target ? h("span", { class: "muted" }, ` · ${i.target}`) : null),
    i.note ? h("div", { class: "trap-note" }, i.note) : null);
}

function keyFinding(id, f) {
  return h("li", { class: `key-item key-${f.tier}` },
    h("div", { class: "key-top" }, tierBadge(f.tier), h("span", { class: "key-tier" }, TIER_INFO[f.tier].name), h("span", { class: "key-subject", title: f.subject_label }, f.subject_label)),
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

function runTable(columns, rows) {
  return h("div", { class: "card table-card" }, h("table", { class: "table" },
    h("thead", {}, h("tr", {}, columns.map((label) => h("th", { scope: "col" }, label)))),
    h("tbody", {}, rows.map((row) => h("tr", {}, row.map((cell) => h("td", {}, cell))))),
  ));
}

function selectMenu({ label, options, value, onChange, className = "" }) {
  const menu = chatMenu({ label, name: label, placement: "below", onSelect: onChange,
    rows: options.map((o) => ({ id: o.value, name: o.label, short: o.short, detail: o.detail, badge: o.badge })) });
  menu.set(value, false);
  menu.root.classList.add("select-menu", ...className.split(" ").filter(Boolean));
  return menu.root;
}

function chooseDataset(name) {
  document.cookie = `dataset=${encodeURIComponent(name)}; path=/; max-age=31536000; samesite=lax`;
  cache.clear();
  state.documentSearchBinder = null;
  Object.assign(state, { binderId: null, docPath: null, runId: null, runModel: null, runBinder: null });
  location.hash = `#/${state.section === "runs" ? "runs" : state.section}`;
  render();
}

window.addEventListener("hashchange", render);
render();

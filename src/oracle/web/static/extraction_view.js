// Extraction: how faithfully the extraction model reads documents, from saved quality runs (not a benchmark).
// Routes: #/extraction[/<run label>]. Data: /api/extraction.

const xPct = (v) => (v == null ? "n/a" : `${(v * 100).toFixed(1)}%`);
const SPLIT_TAGS = { both: ["In dev and holdout", "badge-good"], "dev-only": ["Dev only", "badge-warn"], "holdout-only": ["Holdout only", "badge-warn"] };
const readable = (value) => (value == null ? "null" : typeof value === "string" ? value : JSON.stringify(value));
const typeName = (kind) => kind.replaceAll("_", " ");
const readBadge = (required) => (required ? h("span", { class: "badge badge-accent" }, "yes") : h("span", { class: "muted" }, "no"));
const headers = (names, rightFrom) => h("thead", {}, h("tr", {}, names.map((t, i) => h("th", { class: i >= rightFrom ? "right" : null }, t))));

function xStat(label, value, note) {
  return h("div", { class: "card card-pad stat" }, h("span", { class: "stat-label" }, label), h("span", { class: "stat-value" }, value), note ? h("span", { class: "stat-note" }, note) : null);
}

function exampleLinks(row) {
  const shown = [["wrong", "wrong"], ["missing", "missing"], ["spurious", "extra"]].flatMap(([kind, label]) => (row.examples[kind] ?? []).slice(0, 2).map((e) => [label, e]));
  return h("ul", { class: "xq-examples" }, shown.map(([label, e]) => h("li", {},
    h("span", { class: `badge ${label === "wrong" ? "badge-bad" : "badge-warn"}` }, label),
    h("a", { href: `#/binders/${e.binder}/doc/${encodeURIComponent(e.path)}`, title: e.path }, `${e.binder} ${e.path.split("/").pop()}`),
    h("span", { class: "muted small xq-values" }, `truth ${readable(e.truth)} → ${readable(e.extracted)}`))));
}

function fieldTable(fields) {
  const rows = Object.entries(fields).filter(([, r]) => r.truth_present || r.spurious).sort(([, a], [, b]) => (a.accuracy ?? 2) - (b.accuracy ?? 2));
  return h("table", { class: "table xq-fields" },
    headers(["Field", "Read by checks", "In truth", "Match", "Wrong", "Missing", "Extra"], 2),
    h("tbody", {}, rows.map(([path, r]) => h("tr", {},
      h("td", {}, h("span", { class: "mono" }, path), r.accuracy < 1 || r.spurious ? exampleLinks(r) : null),
      h("td", {}, readBadge(r.required)),
      h("td", { class: "right" }, r.truth_present), h("td", { class: "right" }, xPct(r.accuracy)),
      h("td", { class: "right" }, r.wrong), h("td", { class: "right" }, r.missing), h("td", { class: "right" }, r.spurious)))));
}

function typeTable(types) {
  const rows = Object.entries(types).sort(([, a], [, b]) => (a.field_accuracy ?? 2) - (b.field_accuracy ?? 2));
  return h("div", { class: "card table-card" }, h("table", { class: "table" },
    headers(["Document type", "Present in", "Docs", "Classification", "Field accuracy", "Null on required"], 2),
    h("tbody", {}, rows.map(([kind, t]) => {
      const detail = h("tr", { hidden: true }, h("td", { colspan: 6, class: "xq-detail" }, fieldTable(t.fields)));
      const row = h("tr", { class: "clickable", tabindex: 0, "aria-expanded": "false" },
        h("td", {}, h("strong", {}, typeName(kind))),
        h("td", {}, h("span", { class: `badge ${SPLIT_TAGS[t.split]?.[1] ?? ""}`, title: Object.entries(t.truth_docs).map(([s, n]) => `${s} ${n}`).join(", ") }, SPLIT_TAGS[t.split]?.[0] ?? t.split)),
        h("td", { class: "right" }, t.docs + (t.missed ? ` (+${t.missed} not cached)` : "")),
        h("td", { class: "right" }, xPct(t.classification_accuracy)), h("td", { class: "right" }, xPct(t.field_accuracy)),
        h("td", { class: "right" }, t.null_on_required ? h("span", { class: "badge badge-bad" }, t.null_on_required) : 0));
      const toggle = () => { detail.hidden = !detail.hidden; row.setAttribute("aria-expanded", String(!detail.hidden)); };
      row.addEventListener("click", toggle);
      row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
      return [row, detail];
    }))));
}

function worstFields(run) {
  return h("div", { class: "card table-card" }, h("table", { class: "table" },
    h("thead", {}, h("tr", {}, ["Type", "Field", "Read by checks", "Match", "In truth", "Examples"].map((t, i) => h("th", { class: i === 3 || i === 4 ? "right" : null }, t)))),
    h("tbody", {}, run.worst_fields.slice(0, 12).map((r) => h("tr", {},
      h("td", {}, typeName(r.type)), h("td", {}, h("span", { class: "mono" }, r.field)), h("td", {}, readBadge(r.required)),
      h("td", { class: "right" }, xPct(r.accuracy)), h("td", { class: "right" }, r.truth_present), h("td", {}, exampleLinks(r)))))));
}

function confusionTable(run) {
  const rows = run.classification.off_diagonal.slice(0, 10);
  if (!rows.length) return h("p", { class: "muted" }, "Every document was classified as its truth type.");
  return h("div", { class: "card table-card" }, h("table", { class: "table" },
    headers(["Truth type", "Extracted as", "Documents"], 2),
    h("tbody", {}, rows.map((r) => h("tr", {}, h("td", {}, typeName(r.truth)), h("td", {}, typeName(r.extracted)), h("td", { class: "right" }, r.count))))));
}

const findingLabel = ([check, subject]) => `${check} · ${subject.replace(/^[a-z]+:/, "")}`;

function impactTable(run) {
  const impact = run.findings_impact;
  if (!impact) return h("p", { class: "muted" }, "This run predates the findings measure. Rerun it to see which errors change findings.");
  const rows = Object.entries(impact.per_binder).flatMap(([binder, b]) => b.documents.map((r) => ({ binder, ...r })));
  if (!rows.length) return h("p", { class: "muted" }, "No extraction error changed a finding.");
  return h("div", { class: "card table-card" }, h("table", { class: "table" },
    headers(["Document", "Cause", "Truth → extracted", "Findings added", "Findings removed"], 5),
    h("tbody", {}, rows.map((r) => h("tr", {},
      h("td", {}, h("a", { href: `#/binders/${r.binder}/doc/${encodeURIComponent(r.path)}`, title: r.path }, `${r.binder} ${r.path.split("/").pop()}`)),
      h("td", {}, h("span", { class: `badge ${r.cause === "classification" ? "badge-warn" : "badge-bad"}` }, r.cause)),
      h("td", {}, `${typeName(r.truth_type)} → ${typeName(r.extracted_type)}`),
      h("td", {}, r.added.map((k) => h("div", { class: "mono small" }, findingLabel(k)))),
      h("td", {}, r.removed.map((k) => h("div", { class: "mono small" }, findingLabel(k)))))))));
}

function runSummary(run) {
  const misses = Object.values(run.cache_misses).reduce((n, paths) => n + paths.length, 0);
  const errors = Object.values(run.extraction_errors).reduce((n, paths) => n + Object.keys(paths).length, 0);
  return h("dl", { class: "meta" },
    meta("Dataset", run.data), meta("Split", run.split), meta("Variant", run.variant), meta("Extraction model", run.extraction_model),
    meta("Binders", run.binders.length), meta("Source", run.fresh ? "fresh extraction" : "cache"),
    misses ? meta("Cache misses", `${misses} documents`) : null, errors ? meta("Extraction errors", errors) : null,
    run.cost ? meta("Cost", `$${run.cost.usd.toFixed(2)} · ${run.cost.seconds}s · ${run.cost.calls} calls`) : null);
}

function runView(run) {
  const o = run.overall;
  return [
    h("div", { class: "xq-stats" },
      xStat("Documents compared", o.docs), xStat("Classification accuracy", xPct(o.classification_accuracy)),
      xStat("Field accuracy", xPct(o.field_accuracy), "of values present in truth"),
      xStat("Null on required", o.null_on_required, "values a check reads that came back empty"),
      run.findings_impact ? xStat("Findings changed", `+${run.findings_impact.binder_added} −${run.findings_impact.binder_removed}`, "check results that differ from truth documents") : null),
    h("div", { class: "card card-pad" }, runSummary(run)),
    h("h2", { class: "ev-section" }, "Errors that change findings"),
    h("p", { class: "muted small ev-section-note" }, "Each document read wrongly, swapped alone into the truth binder, with the check results it adds or removes."),
    impactTable(run),
    h("h2", { class: "ev-section" }, "Classification"),
    h("p", { class: "muted small ev-section-note" }, "Largest disagreements between the truth type and the type the model gave. Retyped documents are left out of the field tables."),
    confusionTable(run),
    h("h2", { class: "ev-section" }, "Worst fields"),
    h("p", { class: "muted small ev-section-note" }, "Lowest match rate first, among documents classified correctly. Examples open the document in Binders for the selected dataset."),
    worstFields(run),
    h("h2", { class: "ev-section" }, "By document type"),
    h("p", { class: "muted small ev-section-note" }, "Open a type for each of its fields. A type present in only one split is tuned from that split alone."),
    typeTable(run.types),
  ];
}

async function extractionIndex(label) {
  const runs = await fetchJson("/api/extraction", true);
  const run = runs.find((r) => r.label === label) ?? runs[0];
  const picker = runs.length > 1
    ? h("select", { class: "ev-dataset-select", "aria-label": "Quality run", onchange: (e) => { location.hash = `#/extraction/${encodeURIComponent(e.target.value)}`; } },
      runs.map((r) => h("option", { value: r.label, selected: r === run }, r.label)))
    : null;
  return h("div", { class: "page-inner ev-page" },
    h("header", { class: "page-head ev-head" },
      h("div", {}, h("h1", {}, "Extraction"),
        h("p", { class: "muted" }, "How faithfully the extraction model reads each document, compared with the truth documents. A monitor for gaps and tuning targets, not a benchmark.")),
      picker),
    run ? runView(run) : h("p", { class: "notice" }, "No quality runs yet. Run: uv run python -m oracle.diagnose quality --data data/v4 --split dev --variant v4 --extraction-model claude:claude-haiku-5-5"));
}

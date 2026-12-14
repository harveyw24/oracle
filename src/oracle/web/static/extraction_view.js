// Extraction: how it works, how it improved by version, and the errors of a saved quality run (not a benchmark).
// Routes: #/extraction[/<run label>]. Data: /api/extraction/story and /api/extraction.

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

const eName = (id) => `E${id.replace(/^v/, "")}`;
const eChip = (id) => h("span", { class: "ev-version-name mono", title: `Extraction ${id}` }, eName(id));
const points = (value) => `${(value * 100).toFixed(1)}%`;

function pointsDelta(diff, from) {
  if (diff == null) return null;
  const rounded = Math.round(diff * 1000) / 10;
  if (rounded === 0) return h("span", { class: "ev-delta", title: `Against ${eName(from)}` }, "±0");
  return h("span", { class: `ev-delta ${rounded > 0 ? "good" : "bad"}`, title: `Against ${eName(from)}` }, `${rounded > 0 ? "+" : "−"}${Math.abs(rounded).toFixed(1)} pts`);
}

function findingsValue(m, previous) {
  if (m.findings_added == null) return h("span", { class: "muted small ev-unrun" }, "Not measured");
  const total = m.findings_added + m.findings_removed;
  const before = previous?.findings_added == null ? null : previous.findings_added + previous.findings_removed;
  const diff = before == null || total === before ? null : total - before;
  return h("span", { class: "ev-version-value" }, `+${m.findings_added} −${m.findings_removed}`,
    diff == null ? null : h("span", { class: `ev-delta ${diff < 0 ? "good" : "bad"}` }, `${diff < 0 ? "−" : "+"}${Math.abs(diff)}`));
}

function versionMetrics(v, previous) {
  const m = v.measured;
  if (!m) return h("div", { class: "xq-unmeasured" }, h("span", { class: "badge badge-outline" }, "Not measured"), h("span", { class: "muted small" }, "No saved quality run for this version."));
  return [
    h("div", { class: "ev-node-metrics" },
      h("div", {}, h("span", { class: "stat-label" }, "Document type"), h("span", { class: "ev-version-value" }, points(m.classification_accuracy), pointsDelta(v.change?.classification_accuracy, v.change_from))),
      h("div", {}, h("span", { class: "stat-label" }, "Field accuracy"), h("span", { class: "ev-version-value" }, points(m.field_accuracy), pointsDelta(v.change?.field_accuracy, v.change_from))),
      h("div", {}, h("span", { class: "stat-label" }, "Findings changed"), findingsValue(m, v.change ? previous : null))),
    h("p", { class: "muted small xq-run" },
      `${m.binders.length} ${m.data} binders (${m.binders.length > 4 ? `${m.binders[0]}–${m.binders.at(-1)}` : m.binders.join(", ")}), ${m.docs} documents, ${m.fresh ? "fresh extraction" : "read from cache"}. `,
      v.change ? `Change against ${eName(v.change_from)} on the same binders. ` : "No earlier version was read on these binders, so no change is shown. ",
      h("a", { href: `#/extraction/${encodeURIComponent(m.run)}` }, "Open run")),
  ];
}

function versionCard(v, previous) {
  return h("article", { class: `card xq-version${v.measured ? "" : " unmeasured"}` },
    h("div", { class: "ev-node-top" }, eChip(v.id), v.production ? h("span", { class: "badge badge-good" }, "production") : null),
    h("div", { class: "ev-node-title xq-title" }, v.title),
    h("p", { class: "muted small xq-agents" }, v.agents.length ? `Read by agent ${v.agents.join(", ")}` : "Read by no agent version"),
    h("ul", { class: "xq-changes" }, v.changes.map((c) => h("li", {}, c))),
    v.evidence.length ? h("ul", { class: "xq-evidence small" }, v.evidence.map((c) => h("li", {}, c))) : null,
    h("div", { class: "xq-measure" }, versionMetrics(v, previous)));
}

function armsTable(arms) {
  const variants = { v4: "E4", v5: "E5", "v5-medium": "E5 at medium effort", "v5-batch": "E5 with batched classification", "v5-firstpage": "E5 classifying from the first page" };
  return h("div", { class: "card table-card" }, h("table", { class: "table" },
    headers(["Arm", "Model", "Document type", "Field accuracy", "Null on required", "Findings changed", "Calls", "Cost", "Seconds"], 2),
    h("tbody", {}, arms.map((a) => h("tr", {},
      h("td", {}, h("a", { href: `#/extraction/${encodeURIComponent(a.run)}`, title: a.run }, variants[a.variant] ?? a.variant)),
      h("td", {}, a.model.replace("claude:claude-", "").replace("-5-5", " 5.5")),
      h("td", { class: "right" }, points(a.classification_accuracy)), h("td", { class: "right" }, points(a.field_accuracy)),
      h("td", { class: "right" }, a.null_on_required),
      h("td", { class: "right" }, a.findings_added == null ? "n/a" : `+${a.findings_added} −${a.findings_removed}`),
      h("td", { class: "right" }, a.cost?.calls ?? "n/a"), h("td", { class: "right" }, a.usd == null ? "n/a" : `$${a.usd.toFixed(2)}`),
      h("td", { class: "right" }, a.cost?.seconds ?? "n/a"))))));
}

function walkStep(number, title, ...body) {
  return h("div", { class: "card card-pad xq-step" },
    h("div", { class: "xq-step-head" }, h("span", { class: "xq-step-number" }, number), h("strong", {}, title)), ...body);
}

function walkthrough(w) {
  const c = w.check;
  const file = w.path.split("/").pop();
  return [
    h("div", { class: "xq-walk" },
      walkStep(1, "Read the page", h("p", { class: "muted small" }, "Text comes straight from the PDF. A scan gets a hidden OCR layer first; a date wrapped across lines is rejoined."),
        h("pre", { class: "xq-page" }, w.page_text)),
      walkStep(2, "Name the document type", h("p", { class: "muted small" }, "One model call looks at the start of the text (40 documents per call in the current version) and picks one of 40 types."),
        h("div", { class: "xq-type" }, h("span", { class: "badge badge-accent" }, typeName(w.doc_type)),
          h("span", { class: "muted small" }, `from ${file}`))),
      walkStep(3, "Fill the type's fields", h("p", { class: "muted small" }, "A second call returns JSON in the shape of that type's fact model. Code then validates and normalizes it."),
        h("table", { class: "table xq-facts" }, headers(["Field", "Value", "Read by checks"], 2),
          h("tbody", {}, w.fields.map((f) => h("tr", {}, h("td", {}, h("span", { class: "mono" }, f.name)), h("td", {}, readable(f.value)), h("td", {}, readBadge(f.read_by_checks))))))),
      walkStep(4, "Check, in code", h("p", { class: "muted small" }, "No model decides here. A rule compares the field with the planned activation date."),
        h("div", { class: "xq-rule" },
          h("div", {}, h("span", { class: "mono" }, c.id), h("span", { class: "badge" }, c.tier)),
          h("div", { class: "small" }, c.title),
          h("dl", { class: "meta" }, meta(c.field, c.value), meta("Planned activation", c.activation_date),
            meta("Margin", `${c.days_after_activation} days after activation`), meta("Warning window", `${c.warning_days} days (${c.soon_id}, ${c.soon_tier})`)),
          h("p", { class: "small" }, c.finding ?? "No finding: the license outlasts the warning window. A misread year here would raise a false P1 or hide a real one.")))),
    h("p", { class: "muted small ev-section-note" }, `Example: dev binder ${w.binder} of ${w.dataset}, read by ${eName(w.variant)} from the saved extraction cache. Extraction versions are numbered apart from agent versions (v1 to v7); ${eName("v5.4")} is what agent v7 uses and works the same way, with batched classification and more document types.`),
  ];
}

function improvement(story) {
  const timeline = story.versions.map((v, i) => versionCard(v, story.versions.slice(0, i).reverse().find((p) => p.measured)?.measured));
  return [
    h("div", { class: "xq-timeline" }, timeline),
    h("h3", { class: "xq-subhead" }, "Arms read on the same three binders"),
    h("p", { class: "muted small ev-section-note" }, "Fresh extraction of p03, p05 and p14 (dataset v4, dev, 442 documents). E5 variants differ only in classification, effort or model. Cost and seconds are for the three binders."),
    armsTable(story.arms),
  ];
}

async function extractionIndex(label) {
  const [runs, story] = await Promise.all([fetchJson("/api/extraction", true), fetchJson("/api/extraction/story", true)]);
  const run = runs.find((r) => r.label === label) ?? runs[0];
  const picker = runs.length > 1
    ? selectMenu({ label: "Quality run", value: run.label, onChange: (value) => { location.hash = `#/extraction/${encodeURIComponent(value)}`; },
      options: runs.map((r) => ({ value: r.label, label: r.label })) })
    : null;
  return h("div", { class: "page-inner ev-page" },
    h("header", { class: "page-head ev-head" },
      h("div", {}, h("h1", {}, "Extraction"),
        h("p", { class: "muted" }, "How PDF pages become typed facts, how that step improved version by version, and where it still reads wrongly. Saved quality runs, not a benchmark."))),
    h("h2", { class: "ev-section" }, "How extraction works"),
    h("p", { class: "muted small ev-section-note" }, "One real document, from page to check. Everything after step 3 is deterministic."),
    walkthrough(story.walkthrough),
    h("h2", { class: "ev-section" }, "How extraction improved"),
    h("p", { class: "muted small ev-section-note" }, "Each card is one extraction version (E1 to E5.4), oldest first. Numbers come from saved quality runs against the truth documents; a version no run has read says so instead of showing a figure."),
    improvement(story),
    h("div", { class: "xq-drill-head" },
      h("div", {}, h("h2", { class: "ev-section" }, "Errors in a quality run"),
        h("p", { class: "muted small ev-section-note" }, "Every run's per-field and per-type errors, with links to the documents.")),
      picker),
    run ? runView(run) : h("p", { class: "notice" }, "No quality runs yet. Run: uv run python -m oracle.diagnose quality --data data/v4 --split dev --variant v4 --extraction-model claude:claude-haiku-5-5"));
}

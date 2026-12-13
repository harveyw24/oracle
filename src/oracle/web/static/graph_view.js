const CAUSES = {
  ok: ["Found", "good"],
  extraction: ["Extraction loss", "bad"],
  rule_gap: ["Rule gap", "warn"],
};

function show(value) {
  if (value === null || value === undefined) return "—";
  if (Array.isArray(value)) return value.length ? value.map(show).join(", ") : "[]";
  const text = typeof value === "object" ? JSON.stringify(value) : String(value);
  return text.length > 240 ? `${text.slice(0, 240)}…` : text;
}

function mark(on, label) {
  return h("span", { class: `graph-mark ${on ? "on" : "off"}`, title: label }, on ? "Yes" : "No");
}

function flag(text, kind = "") {
  return h("span", { class: `graph-flag ${kind}` }, text);
}

function clauseList(clauses) {
  return h("ul", { class: "clause-list" }, clauses.map((clause) => h("li", {},
    clause.type === "absent"
      ? [h("span", { class: "clause-not" }, "no record where"), clauseList(clause.clauses)]
      : h("code", {}, clause.text),
  )));
}

function sourceLink(source) {
  if (!source) return "—";
  return source.startsWith("http")
    ? h("a", { href: source, target: "_blank", rel: "noreferrer" }, "Source")
    : h("span", { class: "mono small", title: source }, source.split("#")[0].split("/").pop() + (source.includes("#") ? ` #${source.split("#")[1]}` : ""));
}

function tierMatrix(requirements) {
  const live = requirements.filter((r) => r.applicable);
  const groups = [...new Set(live.map((r) => r.group))];
  const most = Math.max(...groups.flatMap((g) => TIERS.map((t) => live.filter((r) => r.group === g && r.tier === t).length)), 1);
  const cell = (group, tier) => {
    const items = live.filter((r) => r.group === group && r.tier === tier);
    return h("td", { class: "tm-cell" }, items.length
      ? h("span", { class: `tm-fill tm-${tier}`, style: `--share:${0.25 + 0.75 * (items.length / most)}`, title: items.map((r) => r.statement).join("\n") }, items.length)
      : h("span", { class: "tm-zero" }, "·"));
  };
  return h("table", { class: "tm" },
    h("thead", {}, h("tr", {}, h("th", {}, ""), TIERS.map((t) => h("th", {}, tierBadge(t), h("div", { class: "tm-name" }, TIER_INFO[t].name))))),
    h("tbody", {}, groups.map((g) => h("tr", {}, h("th", { scope: "row" }, g), TIERS.map((t) => cell(g, t))))));
}

function ontologyView(ontology, profileId, route, binders, runs) {
  const profile = ontology.profiles.find((row) => row.id === profileId) ?? ontology.profiles[0];
  const binderTab = Boolean(route);
  const head = h("header", { class: "page-head" }, h("h1", {}, "Ontology"),
    h("p", { class: "muted" }, "What a US drug site must hold before activation: roles, documents, study entities and facilities, with each requirement placed on the thing it constrains."));
  const bar = h("div", { class: "onto-bar" },
    h("div", { class: "segmented" },
      h("a", { href: `#/ontology/${profile.id}`, class: binderTab ? "" : "active" }, "Schema"),
      h("a", { href: "#/ontology/binder/d01", class: binderTab ? "active" : "" }, "Binder")),
    h("span", { class: "small muted" }, binderTab
      ? "One binder drawn on the schema: its people, documents and facilities, with each requirement met or violated."
      : "The model every binder is checked against. No binder data here; chips show each requirement and its tier."),
    binderTab ? null : h("select", { class: "onto-profile", onchange: (ev) => { location.hash = `#/ontology/${ev.target.value}`; } },
      ontology.profiles.map((row) => h("option", { value: row.id, selected: row.id === profile.id }, `${row.under_ind ? "IND study" : "Non-IND study"} · ${row.id} v${row.version}`))));
  const page = (...children) => h("div", { class: "page ontology" }, h("div", { class: "page-inner" }, head, bar, ...children));
  if (binderTab) {
    const navigate = (next) => { location.hash = `#/ontology/binder/${encodeURIComponent(next.binder)}/${encodeURIComponent(next.source)}/${next.focus ? encodeURIComponent(next.focus) : ""}`; };
    return page(h("section", { class: "card card-pad" }, binderPage(binders, runs, route, navigate)));
  }
  const live = profile.catalog.requirements.filter((r) => r.applicable);
  const stat = (label, value) => h("div", { class: "stat" }, h("span", { class: "stat-label" }, label), h("span", { class: "stat-value" }, value));
  return page(
    h("div", { class: "onto-summary" },
      h("section", { class: "card card-pad onto-stats" },
        h("p", { class: "onto-desc" }, profile.description),
        h("div", { class: "onto-stat-grid" },
          stat("Requirements", live.length), stat("Checks", profile.catalog.counts.checks),
          stat("Classes", profile.schema.nodes.filter((n) => n.group !== "requirements").length),
          stat("Relations", profile.schema.relations.length), stat("Time constraints", profile.schema.temporal.length))),
      h("section", { class: "card card-pad" }, h("div", { class: "card-head" }, h("h2", {}, "Requirements by area and tier"), h("p", {}, "Hover a cell for its requirements.")), tierMatrix(profile.catalog.requirements))),
    h("h2", { class: "run-section-title" }, "Schema"),
    h("section", { class: "card card-pad" }, schemaView(profile)),
    referenceTables(profile, ontology),
  );
}

function recordText(record) {
  return Object.entries(record.fields).map(([key, value]) => `${key}=${show(value)}`).join(" · ");
}

function diffKindRows(records) {
  return Object.entries(records).map(([kind, row]) => ({ kind, ...row, wrong: row.changed.length }))
    .sort((a, b) => (b.missing.length + b.wrong + b.extra.length) - (a.missing.length + a.wrong + a.extra.length) || a.kind.localeCompare(b.kind));
}

function diffDetails(rows) {
  return rows.filter((row) => row.missing.length || row.wrong || row.extra.length).map((row) => h("details", { class: "graph-kind", open: row.missing.length + row.wrong + row.extra.length <= 6 },
    h("summary", {}, h("strong", { class: "mono" }, row.kind),
      h("span", { class: "small muted" }, ` ${row.missing.length} missing · ${row.wrong} wrong · ${row.extra.length} extra`)),
    h("ul", { class: "diff-list" },
      row.missing.map((record) => h("li", { class: "diff-missing" }, flag("Missing", "bad"), " ", h("span", { class: "mono small" }, recordText(record)))),
      row.changed.map((change) => h("li", { class: "diff-changed" }, flag("Wrong", "warn"), " ",
        h("span", { class: "mono small" }, change.truth.fields.path ?? change.truth.fields.subject ?? `${row.kind} #${change.truth.id}`),
        h("ul", {}, change.fields.map((field) => h("li", { class: "small" }, h("span", { class: "mono" }, field.field), ": truth ",
          h("span", { class: "mono" }, show(field.truth)), " → extracted ", h("span", { class: "mono" }, show(field.extracted))))))),
      row.extra.map((record) => h("li", { class: "diff-extra" }, flag("Extra", ""), " ", h("span", { class: "mono small" }, recordText(record)))),
    )));
}

function documentDiff(documents) {
  const count = documents.missing.length + documents.extra.length + documents.retyped.length + documents.changed.length;
  if (!count) return h("p", { class: "small muted" }, "Every document was extracted with the truth type and facts.");
  return h("details", { class: "graph-kind", open: count <= 8 },
    h("summary", {}, h("strong", {}, "Document extraction"),
      h("span", { class: "small muted" }, ` ${documents.missing.length} missing · ${documents.retyped.length} mistyped · ${documents.changed.length} with different facts · ${documents.extra.length} extra`)),
    h("ul", { class: "diff-list" },
      documents.missing.map((path) => h("li", {}, flag("Not extracted", "bad"), " ", h("span", { class: "mono small" }, path))),
      documents.retyped.map((row) => h("li", {}, flag("Mistyped", "warn"), " ", h("span", { class: "mono small" }, `${row.path}: ${row.truth} → ${row.extracted}`))),
      documents.extra.map((path) => h("li", {}, flag("Extra", ""), " ", h("span", { class: "mono small" }, path))),
      documents.changed.map((row) => h("li", {}, flag("Facts differ", "warn"), " ", h("span", { class: "mono small" }, `${row.path} (${row.doc_type})`),
        h("ul", {}, row.fields.map((field) => h("li", { class: "small" }, h("span", { class: "mono" }, field.field), ": truth ",
          h("span", { class: "mono" }, show(field.truth)), " → extracted ", h("span", { class: "mono" }, show(field.extracted)))))))),
  );
}

function recordsByKind(trace) {
  const groups = new Map();
  for (const record of trace.records) groups.set(record.kind, [...(groups.get(record.kind) ?? []), record]);
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([kind, records]) => {
    const columns = [...new Set(records.flatMap((record) => Object.keys(record.fields)))];
    return h("details", { class: "graph-kind" },
      h("summary", {}, h("strong", { class: "mono" }, kind), h("span", { class: "small muted" }, ` ${records.length} record${records.length === 1 ? "" : "s"}`)),
      runTable(["#", ...columns], records.map((record) => [h("span", { class: "mono small" }, record.id),
        ...columns.map((column) => h("span", { class: "mono small" }, show(record.fields[column])))])));
  });
}

function linkList(trace, links) {
  const kinds = new Map(trace.records.map((record) => [record.id, record.kind]));
  const rows = Object.entries(links);
  if (!rows.length) return h("p", { class: "small muted" }, "No subject is shared by more than one record.");
  return runTable(["Shared subject", "Linked records"], rows.map(([subject, ids]) => [
    h("span", { class: "mono" }, subject),
    ids.map((id) => h("span", { class: "chip" }, `${kinds.get(id)} #${id}`)),
  ]));
}

function ruleComparison(extracted, truth, diff) {
  const rows = diff.rules.map((row) => [h("span", { class: "mono" }, row.check), tierBadge(row.tier),
    h("span", { class: "mono small" }, row.subject), mark(row.on_truth, "Fires on truth documents"),
    mark(row.on_extracted, "Fires on extracted documents"),
    row.on_truth && !row.on_extracted ? flag("Lost in extraction", "bad") : !row.on_truth && row.on_extracted ? flag("Spurious", "warn") : flag("Agree", "good")]);
  return rows.length ? runTable(["Check", "Tier", "Subject", "Fires on truth", "Fires on extracted", "Result"], rows)
    : h("p", { class: "muted" }, "No rule fired on either graph.");
}

function graphPanel(data) {
  const { extracted, truth, diff, links } = data;
  const totals = diff ? Object.values(diff.records).reduce((sum, row) => ({
    truth: sum.truth + row.truth, missing: sum.missing + row.missing.length, wrong: sum.wrong + row.changed.length, extra: sum.extra + row.extra.length,
  }), { truth: 0, missing: 0, wrong: 0, extra: 0 }) : null;
  const firedCount = extracted.rules.filter((rule) => rule.fired).length;
  return h("div", { class: "graph-panel" },
    h("dl", { class: "meta graph-meta" },
      meta("Extraction model", h("span", { class: "mono" }, extracted.extraction_model)),
      meta("Extraction cost", usd(extracted.extraction_cost_usd)),
      meta("Model calls", extracted.extraction_calls),
      meta("Profile", extracted.selection.profile ? `${extracted.selection.profile} v${extracted.selection.version}` : "Not selected"),
      meta("Documents", extracted.documents.length),
      meta("Records", extracted.records.length + (truth ? ` (truth ${truth.records.length})` : "")),
      meta("Rules fired", `${firedCount} of ${extracted.rules.length}`),
      meta("Findings", extracted.findings.length)),
    extracted.selection.issue ? h("p", { class: "notice" }, extracted.selection.issue) : null,
    extracted.coverage.issue ? h("p", { class: "notice" }, extracted.coverage.issue) : null,
    Object.keys(extracted.extraction_errors ?? {}).length ? h("p", { class: "notice" }, `Extraction errors: ${Object.entries(extracted.extraction_errors).map(([path, error]) => `${path} (${error})`).join("; ")}`) : null,
    diff ? [
      h("h3", {}, "Expected findings: extraction loss or rule gap"),
      h("p", { class: "small muted" }, "An expected finding is a rule gap when the rules do not produce it even from the truth documents. It is an extraction loss when they do, but not from what the tool extracted."),
      diff.expected.length ? runTable(["Expected check", "Subject", "Fires on truth", "Fires on extracted", "Cause"], diff.expected.map((row) => {
        const [label, kind] = CAUSES[row.cause];
        return [h("span", { class: "mono" }, row.check), h("span", { class: "mono small" }, row.subject), mark(row.on_truth, "Fires on truth documents"),
          mark(row.on_extracted, "Fires on extracted documents"), [flag(label, kind), row.cause === "extraction" && row.extracted_subjects.length
            ? h("div", { class: "small muted" }, `Fired for ${row.extracted_subjects.join(", ")} instead`) : null]];
      })) : h("p", { class: "muted" }, "This binder has no expected findings."),
      h("h3", {}, "Rules: extracted graph versus truth"),
      ruleComparison(extracted, truth, diff),
      h("h3", {}, "Truth versus extracted records"),
      h("p", { class: "small muted" }, totals.missing + totals.wrong + totals.extra
        ? `${totals.missing} of ${totals.truth} truth records missing, ${totals.wrong} wrong, ${totals.extra} extra.`
        : "The extracted graph matches the truth graph."),
      runTable(["Kind", "Truth", "Extracted", "Match", "Missing", "Wrong", "Extra"], diffKindRows(diff.records)
        .filter((row) => row.missing.length || row.wrong || row.extra.length || row.truth)
        .map((row) => [h("span", { class: "mono" }, row.kind), row.truth, row.extracted, row.matched,
          row.missing.length || "·", row.wrong || "·", row.extra.length || "·"])),
      diffDetails(diffKindRows(diff.records)),
      documentDiff(diff.documents),
    ] : h("p", { class: "notice" }, "No truth documents were found for this binder, so no comparison is shown."),
    h("h3", {}, "Records the tool built"),
    recordsByKind(extracted),
    h("h3", {}, "How records link through shared subjects"),
    linkList(extracted, links),
    h("h3", {}, "Rules on the extracted graph"),
    runTable(["Check", "Tier", "Fired", "Subjects and evidence"], extracted.rules.map((rule) => [
      h("span", { class: "mono" }, rule.check), tierBadge(rule.tier), rule.evaluated ? mark(rule.fired, "Fired") : flag("Deferred", "warn"),
      rule.firings.map((firing) => h("div", { class: "small" }, h("span", { class: "mono" }, firing.subject), ` · ${firing.message}`,
        firing.evidence.length ? h("div", { class: "muted mono" }, firing.evidence.join(", ")) : null)),
    ])),
  );
}

function graphSection(run, model, binder) {
  const body = h("div", {}, h("p", { class: "muted" }, "Loading graph…"));
  fetchJson(`/api/runs/${encodeURIComponent(run)}/models/${encodeURIComponent(model)}/binders/${encodeURIComponent(binder)}/graph`, true)
    .then((data) => body.replaceChildren(graphPanel(data)))
    .catch((error) => body.replaceChildren(h("p", { class: "notice" }, `Could not load the graph: ${error.message}`)));
  return h("section", { class: "run-card graph-section" }, h("h2", {}, "Graph"),
    h("p", { class: "small muted" }, "The records the audit tool built from its extraction, compared with the same projection of the truth documents."), body);
}


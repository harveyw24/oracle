const DOC_GROUPS = [
  ["Staff records", "Held for each investigator or staff member.", ["cv", "medical_license", "gcp_certificate", "financial_disclosure", "training_log", "delegation_log"]],
  ["Study documents", "Held once for the study.", ["protocol", "protocol_signature_page", "investigator_brochure", "irb_letter", "consent_form", "form_1572"]],
  ["Facility documents", "Held for the laboratory and the site's equipment.", ["lab_certificate", "lab_normal_ranges", "equipment_inventory", "equipment_calibration"]],
];
const ENTITY_GROUPS = [
  ["People", (id) => id === "entity:pi" || id === "entity:subi" || id.startsWith("entity:staff:")],
  ["Study and facilities", (id) => ["entity:study", "entity:irb", "entity:lab", "entity:equipment"].includes(id)],
  ["Dates", (id) => id === "entity:dates"],
];

function referenceTables(profile, ontology) {
  const nodes = profile.graph.nodes;
  const statement = new Map(profile.catalog.requirements.flatMap((r) => r.checks.map((check) => [check, r])));
  const edgesTo = (id, kind) => profile.graph.edges.filter((e) => e.target === id && e.kind === kind);
  const requirementsOf = (edges) => [...new Map(edges.map((e) => statement.get(e.source.replace(/^rule:/, ""))).filter(Boolean).map((r) => [r.id, r])).values()];
  const requirementList = (reqs) => h("ul", { class: "ref-reqs" }, reqs.map((r) => h("li", {}, tierBadge(r.tier), h("span", {}, r.statement))));
  const groupHead = (title, note) => h("div", { class: "ref-group-head" }, h("h3", {}, title), note ? h("span", { class: "muted small" }, note) : null);

  const block = (title, body) => h("div", { class: "ref-block" }, h("h4", {}, title), body);
  const typeRow = (name, badge, description, counts, blocks) => h("details", { class: "ref-row" },
    h("summary", {}, h("strong", { class: "ref-name" }, name), badge, h("span", { class: "ref-desc" }, description ?? ""), h("span", { class: "ref-count" }, counts.join(" · "))),
    h("div", { class: "ref-body" }, blocks.filter(Boolean)));
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const kindTags = (kinds) => h("div", { class: "ref-tags" }, kinds.map((k) => h("span", { class: "ref-tag mono" }, k)));
  const docCard = (doc) => {
    const edges = edgesTo(doc.id, "checks");
    const read = new Set(edges.flatMap((e) => e.fields ?? []));
    const reqs = requirementsOf(edges);
    return typeRow(doc.label, doc.ind_only ? h("span", { class: "badge badge-accent" }, "IND only") : null, doc.description,
      [plural(reqs.length, "requirement"), plural(doc.kinds.length, "record kind"), plural(doc.fields.length, "field")], [
        reqs.length ? block("Requirements that read it", requirementList(reqs)) : null,
        block("Record kinds the rules read", kindTags(doc.kinds)),
        block("Extracted fields", h("div", { class: "ref-tags" }, doc.fields.map((f) => h("span", { class: `ref-tag mono${read.has(f.name) ? " read" : ""}`, title: [f.type, f.description, read.has(f.name) ? "Read by a check" : null].filter(Boolean).join("\n") }, f.name)))),
      ]);
  };
  const entityCard = (entity) => {
    const reqs = requirementsOf(edgesTo(entity.id, "about"));
    return typeRow(entity.label, null, entity.description, [plural(reqs.length, "requirement"), plural(entity.kinds.length, "record kind")], [
      reqs.length ? block("Requirements about it", requirementList(reqs)) : null,
      block("Record kinds the rules read", kindTags(entity.kinds)),
    ]);
  };
  const docs = new Map(nodes.filter((n) => n.type === "doc").map((n) => [n.doc_type, n]));
  const placed = new Set(DOC_GROUPS.flatMap(([, , types]) => types));
  const docGroups = [...DOC_GROUPS, ["Other documents", null, [...docs.keys()].filter((t) => !placed.has(t))]];
  const entities = nodes.filter((n) => n.type === "entity");
  return [
    h("div", { class: "card-head ref-head" }, h("h2", { class: "run-section-title" }, "Document types"),
      h("p", {}, `${docs.size} types · highlighted fields are read by a check`)),
    docGroups.filter(([, , types]) => types.some((t) => docs.has(t))).map(([title, note, types]) => h("section", { class: "ref-group" },
      groupHead(title, note), h("div", { class: "card ref-list" }, types.filter((t) => docs.has(t)).map((t) => docCard(docs.get(t)))))),
    h("div", { class: "card-head ref-head" }, h("h2", { class: "run-section-title" }, "Entity types"), h("p", {}, "The people and things the rules reason about.")),
    ENTITY_GROUPS.map(([title, test]) => entities.filter((e) => test(e.id))).map((members, i) => members.length ? h("section", { class: "ref-group" },
      groupHead(ENTITY_GROUPS[i][0]), h("div", { class: "card ref-list" }, members.map(entityCard))) : null),
  ];
}

window.referenceTables = referenceTables;

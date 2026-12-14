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

  const docCard = (doc) => {
    const edges = edgesTo(doc.id, "checks");
    const read = new Set(edges.flatMap((e) => e.fields ?? []));
    const reqs = requirementsOf(edges);
    return h("article", { class: "card ref-card" },
      h("div", { class: "ref-title" }, h("strong", {}, doc.label), doc.ind_only ? h("span", { class: "badge badge-accent" }, "IND only") : null,
        h("span", { class: "ref-count" }, `${reqs.length} requirement${reqs.length === 1 ? "" : "s"}`)),
      doc.description ? h("p", { class: "ref-desc" }, doc.description) : null,
      reqs.length ? h("details", { class: "ref-more" }, h("summary", {}, "Requirements that read it"), requirementList(reqs)) : null,
      h("details", { class: "ref-more" }, h("summary", {}, `${doc.kinds.length} record kinds the rules read`), h("div", { class: "ref-tags" }, doc.kinds.map((k) => h("span", { class: "ref-tag mono" }, k)))),
      h("details", { class: "ref-more" }, h("summary", {}, `${doc.fields.length} extracted fields`),
        h("div", { class: "ref-tags" }, doc.fields.map((f) => h("span", { class: `ref-tag mono${read.has(f.name) ? " read" : ""}`, title: [f.type, f.description, read.has(f.name) ? "Read by a check" : null].filter(Boolean).join("\n") }, f.name)))));
  };
  const entityCard = (entity) => {
    const reqs = requirementsOf(edgesTo(entity.id, "about"));
    return h("article", { class: "card ref-card" },
      h("div", { class: "ref-title" }, h("strong", {}, entity.label), h("span", { class: "ref-count" }, `${reqs.length} requirement${reqs.length === 1 ? "" : "s"}`)),
      h("p", { class: "ref-desc" }, entity.description),
      reqs.length ? h("details", { class: "ref-more" }, h("summary", {}, "Requirements about it"), requirementList(reqs)) : null,
      h("details", { class: "ref-more" }, h("summary", {}, `${entity.kinds.length} record kinds the rules read`), h("div", { class: "ref-tags" }, entity.kinds.map((k) => h("span", { class: "ref-tag mono" }, k)))));
  };
  const docs = new Map(nodes.filter((n) => n.type === "doc").map((n) => [n.doc_type, n]));
  const placed = new Set(DOC_GROUPS.flatMap(([, , types]) => types));
  const docGroups = [...DOC_GROUPS, ["Other documents", null, [...docs.keys()].filter((t) => !placed.has(t))]];
  const entities = nodes.filter((n) => n.type === "entity");
  return [
    h("div", { class: "card-head ref-head" }, h("h2", { class: "run-section-title" }, "Document types"),
      h("p", {}, `${docs.size} types · highlighted fields are read by a check`)),
    docGroups.filter(([, , types]) => types.some((t) => docs.has(t))).map(([title, note, types]) => h("section", { class: "ref-group" },
      groupHead(title, note), h("div", { class: "ref-grid" }, types.filter((t) => docs.has(t)).map((t) => docCard(docs.get(t)))))),
    h("div", { class: "card-head ref-head" }, h("h2", { class: "run-section-title" }, "Entity types"), h("p", {}, "The people and things the rules reason about.")),
    ENTITY_GROUPS.map(([title, test]) => entities.filter((e) => test(e.id))).map((members, i) => members.length ? h("section", { class: "ref-group" },
      groupHead(ENTITY_GROUPS[i][0]), h("div", { class: "ref-grid" }, members.map(entityCard))) : null),
  ];
}

window.referenceTables = referenceTables;

function referenceTables(profile, ontology) {
  const docs = profile.graph.nodes.filter((n) => n.type === "doc");
  const entities = profile.graph.nodes.filter((n) => n.type === "entity");
  const recordFields = new Map(profile.records.map((r) => [r.kind, r.fields.map((f) => f.name)]));
  return [
    h("h2", { class: "run-section-title" }, "Document types"),
    h("section", { class: "run-card" },
      h("p", { class: "small muted" }, `Taxonomy ${ontology.taxonomy.version} · `, h("a", { href: ontology.taxonomy.source, target: "_blank", rel: "noreferrer" }, "CDISC TMF terminology")),
      runTable(["Document type", "TMF terms", "Extracted fields"], docs.map((doc) => [
        h("span", {}, h("strong", {}, doc.label), doc.ind_only ? [" ", flag("IND only", "ind")] : null, h("div", { class: "mono small muted" }, doc.doc_type)),
        doc.tmf_terms.length ? doc.tmf_terms.map((code) => h("span", { class: "chip" }, code)) : h("span", { class: "muted" }, "None mapped"),
        h("span", { class: "mono small" }, doc.fields.map((f) => f.name).join(", ")),
      ]))),
    h("h2", { class: "run-section-title" }, "Entity types"),
    h("section", { class: "run-card" },
      runTable(["Entity", "Role in the audit", "Record fields the rules read"], entities.map((entity) => [
        h("strong", {}, entity.label), h("span", { class: "small" }, entity.description),
        h("div", { class: "small" }, entity.kinds.map((kind) => h("div", {}, h("span", { class: "mono" }, kind), h("span", { class: "muted" }, ` ${(recordFields.get(kind) ?? []).join(", ")}`)))),
      ]))),
  ];
}

window.referenceTables = referenceTables;

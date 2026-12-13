function referenceTables(profile, ontology) {
  const docs = profile.graph.nodes.filter((n) => n.type === "doc");
  const entities = profile.graph.nodes.filter((n) => n.type === "entity");
  const tags = (items, cls = "") => h("div", { class: "ref-tags" }, items.map((text) => h("span", { class: `ref-tag ${cls}` }, text)));
  return [
    h("div", { class: "card-head ref-head" }, h("h2", { class: "run-section-title" }, "Document types"),
      h("p", {}, `${docs.length} types · taxonomy ${ontology.taxonomy.version} · `, h("a", { href: ontology.taxonomy.source, target: "_blank", rel: "noreferrer" }, "CDISC TMF terms"))),
    h("div", { class: "ref-grid" }, docs.map((doc) => h("article", { class: "card ref-card" },
      h("div", { class: "ref-title" }, h("strong", {}, doc.label), doc.ind_only ? h("span", { class: "badge badge-accent" }, "IND only") : null),
      h("div", { class: "ref-sub mono" }, [doc.doc_type, ...doc.tmf_terms].join(" · ")),
      h("details", { class: "ref-more" }, h("summary", {}, `${doc.fields.length} extracted fields`), tags(doc.fields.map((f) => f.name), "mono"))))),
    h("div", { class: "card-head ref-head" }, h("h2", { class: "run-section-title" }, "Entity types"), h("p", {}, "The people and things the rules reason about.")),
    h("div", { class: "ref-grid" }, entities.map((entity) => h("article", { class: "card ref-card" },
      h("div", { class: "ref-title" }, h("strong", {}, entity.label)),
      h("p", { class: "ref-desc" }, entity.description),
      h("details", { class: "ref-more" }, h("summary", {}, `${entity.kinds.length} record kinds the rules read`), tags(entity.kinds, "mono"))))),
  ];
}

window.referenceTables = referenceTables;

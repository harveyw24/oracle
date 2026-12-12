const SVG_NS = "http://www.w3.org/2000/svg";
const NODE_TYPES = {
  entity: { label: "People, sites and things", color: "#2f6f9f" },
  doc: { label: "Document types", color: "#2f7d5b" },
  rule: { label: "Rules", color: "#7a5a99" },
};
const TIER_COLORS = { P0: "#b3261e", P1: "#d9730d", P2: "#b8941f", P3: "#6b7a8c" };
const COLUMNS = { entity: { x: 0, w: 170 }, doc: { x: 300, w: 190 }, rule: { x: 620, w: 260 } };
const ROW = 30;

function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value);
  }
  el.append(...children.flat().filter((c) => c !== null && c !== undefined));
  return el;
}

function layout(nodes, edges) {
  const columns = { entity: [], doc: [], rule: [] };
  for (const node of nodes) columns[node.type].push(node);
  const place = (list, key) => list.sort((a, b) => key(a) - key(b));
  const index = new Map(columns.entity.map((node, i) => [node.id, i]));
  const mean = (id, other, positions) => {
    const hits = edges.filter((e) => (e.source === id ? other(e.target) : e.target === id && other(e.source)));
    const values = hits.map((e) => positions.get(e.source === id ? e.target : e.source)).filter((v) => v !== undefined);
    return values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0;
  };
  const isEntity = (id) => id.startsWith("entity:");
  place(columns.doc, (node) => mean(node.id, isEntity, index));
  const docIndex = new Map(columns.doc.map((node, i) => [node.id, i]));
  place(columns.rule, (node) => mean(node.id, (id) => id.startsWith("doc:"), docIndex));
  const height = Math.max(...Object.values(columns).map((list) => list.length), 1) * ROW;
  const positions = new Map();
  for (const [type, list] of Object.entries(columns)) {
    const pitch = list.length > 1 ? Math.min(ROW * 3, (height - ROW) / (list.length - 1)) : 0;
    const top = (height - ROW - pitch * Math.max(list.length - 1, 0)) / 2;
    list.forEach((node, i) => positions.set(node.id, { x: COLUMNS[type].x, y: top + pitch * i, w: COLUMNS[type].w }));
  }
  return { positions, height: height + ROW };
}

function edgePath(a, b) {
  const forward = a.x < b.x;
  const x1 = forward ? a.x + a.w : a.x;
  const x2 = forward ? b.x : b.x + b.w;
  const mid = (x1 + x2) / 2;
  return `M${x1},${a.y + 11} C${mid},${a.y + 11} ${mid},${b.y + 11} ${x2},${b.y + 11}`;
}

function neighbourSet(id, edges) {
  const near = new Set([id]);
  for (const edge of edges) {
    if (edge.source === id) near.add(edge.target);
    if (edge.target === id) near.add(edge.source);
  }
  return near;
}

function nodeTitle(node) {
  return node.type === "rule" ? `${node.label}: ${node.title}` : node.label;
}

function fieldRows(fields) {
  return fields.length ? runTable(["Field", "Type", "Notes"], fields.map((field) => [
    h("span", { class: "mono" }, field.name), h("span", { class: "mono small" }, field.type), h("span", { class: "small muted" }, field.description ?? ""),
  ])) : h("p", { class: "small muted" }, "No fields.");
}

function nodeChips(ids, nodes, select) {
  return ids.map((id) => h("button", { type: "button", class: "chip chip-button", onclick: () => select(id) }, nodeTitle(nodes.get(id))));
}

function detailPanel(node, graph, records, select) {
  const nodes = new Map(graph.nodes.map((n) => [n.id, n]));
  const links = graph.edges.filter((e) => e.source === node.id || e.target === node.id);
  const other = (e) => (e.source === node.id ? e.target : e.source);
  const of = (type) => [...new Set(links.map(other))].filter((id) => nodes.get(id).type === type);
  const section = (title, body) => h("section", {}, h("h4", {}, title), body);
  if (node.type === "rule") {
    const using = links.filter((e) => e.kind === "checks");
    return [
      h("div", { class: "og-title" }, tierBadge(node.tier), h("strong", {}, node.title)),
      h("p", { class: "mono small" }, node.label, node.requires_ind ? [" ", flag("IND only", "ind")] : null),
      node.message ? section("Message", h("p", {}, node.message)) : null,
      section("Documents it checks", h("ul", { class: "og-list" }, using.map((e) => h("li", {},
        h("button", { type: "button", class: "chip chip-button", onclick: () => select(e.target) }, nodeTitle(nodes.get(e.target))),
        h("span", { class: "small muted" }, ` ${{ absent: "must exist", compares: "compares", reads: "reads" }[e.how]}${e.how === "absent" || !e.fields.length ? "" : `: ${e.fields.join(", ")}`}`))))),
      section("About", h("div", {}, nodeChips(of("entity"), nodes, select))),
      node.compares.length ? section("Compares", h("ul", { class: "og-list" }, node.compares.map((text) => h("li", {}, h("code", {}, text))))) : null,
      section("Pattern", clauseList(node.clauses)),
      node.evidence.length ? section("Evidence returned", h("code", { class: "small" }, node.evidence.join(", "))) : null,
      section("Source", sourceLink(node.source)),
    ];
  }
  if (node.type === "doc") {
    return [
      h("div", { class: "og-title" }, h("strong", {}, node.label), node.ind_only ? flag("IND only", "ind") : null),
      h("p", { class: "mono small" }, node.doc_type, node.tmf_terms.length ? ` · TMF ${node.tmf_terms.join(", ")}` : ""),
      section("Related to", h("ul", { class: "og-list" }, links.filter((e) => e.kind === "relates").map((e) =>
        h("li", {}, h("button", { type: "button", class: "chip chip-button", onclick: () => select(e.source) }, nodeTitle(nodes.get(e.source))), h("span", { class: "small muted" }, ` ${e.verb} this`))))),
      section("Fields extracted", fieldRows(node.fields)),
      section(`Checked by ${of("rule").length} rules`, h("div", {}, nodeChips(of("rule"), nodes, select))),
    ];
  }
  const kinds = records.filter((record) => node.kinds.includes(record.kind));
  return [
    h("div", { class: "og-title" }, h("strong", {}, node.label)),
    h("p", { class: "small muted" }, node.description),
    section("Documents", h("ul", { class: "og-list" }, links.filter((e) => e.kind === "relates").map((e) =>
      h("li", {}, h("span", { class: "small muted" }, `${e.verb} `), h("button", { type: "button", class: "chip chip-button", onclick: () => select(e.target) }, nodeTitle(nodes.get(e.target))))))),
    section(`Checks that apply (${of("rule").length})`, h("div", {}, nodeChips(of("rule"), nodes, select))),
    kinds.length ? section("Record fields the rules read", h("ul", { class: "og-list" }, kinds.map((record) =>
      h("li", {}, h("span", { class: "mono small" }, record.kind), h("span", { class: "small muted" }, `: ${record.fields.map((f) => f.name).join(", ")}`))))) : null,
  ];
}

function ontologyGraph(profile) {
  const graph = profile.graph;
  const filters = { entity: true, doc: true, rule: true, P0: true, P1: true, P2: true, P3: true };
  const state = { selected: null };
  const host = h("div", { class: "og" });
  const panel = h("aside", { class: "og-panel" });
  const canvas = h("div", { class: "og-canvas" });

  function visible() {
    const nodes = graph.nodes.filter((n) => filters[n.type] && (n.type !== "rule" || filters[n.tier]));
    const ids = new Set(nodes.map((n) => n.id));
    return { nodes, edges: graph.edges.filter((e) => ids.has(e.source) && ids.has(e.target)) };
  }

  function select(id) {
    state.selected = state.selected === id ? null : id;
    draw();
  }

  function draw() {
    const { nodes, edges } = visible();
    if (state.selected && !nodes.some((n) => n.id === state.selected)) state.selected = null;
    const { positions, height } = layout(nodes, edges);
    const near = state.selected ? neighbourSet(state.selected, edges) : null;
    const lit = (id) => !near || near.has(id);
    const edgeLit = (e) => !state.selected || e.source === state.selected || e.target === state.selected;
    const nodeById = new Map(nodes.map((n) => [n.id, n]));
    const drawn = edges.filter((e) => e.kind !== "about" || edgeLit(e) && state.selected);
    const root = svg("svg", { viewBox: `-10 -24 900 ${height + 30}`, width: "100%", role: "img" },
      ...Object.entries(COLUMNS).map(([type, col]) => svg("text", { x: col.x, y: -8, class: "og-head" }, NODE_TYPES[type].label)),
      drawn.map((e) => svg("path", {
        d: edgePath(positions.get(e.source), positions.get(e.target)),
        class: `og-edge og-${e.kind}${edgeLit(e) ? "" : " dim"}${state.selected && edgeLit(e) ? " on" : ""}`,
        stroke: e.kind === "checks" ? TIER_COLORS[nodeById.get(e.source).tier] : null,
        "stroke-dasharray": e.how === "reads" ? "4 3" : null,
      })),
      nodes.map((node) => {
        const pos = positions.get(node.id);
        const color = node.type === "rule" ? TIER_COLORS[node.tier] : NODE_TYPES[node.type].color;
        const dashed = node.requires_ind || node.ind_only;
        return svg("g", {
          class: `og-node og-${node.type}${lit(node.id) ? "" : " dim"}${state.selected === node.id ? " selected" : ""}`,
          transform: `translate(${pos.x},${pos.y})`, tabindex: 0, role: "button", "aria-label": nodeTitle(node),
          onclick: () => select(node.id),
        },
          svg("title", {}, nodeTitle(node)),
          svg("rect", { width: pos.w, height: 22, rx: 5, fill: node.type === "rule" ? "#fff" : color, stroke: color, "stroke-dasharray": dashed ? "3 2" : null }),
          node.type === "rule" ? svg("rect", { width: 5, height: 22, rx: 2, fill: color }) : null,
          svg("text", { x: node.type === "rule" ? 12 : 8, y: 15, class: node.type === "rule" ? "og-rule-text" : "og-node-text" }, node.label),
        );
      }),
    );
    for (const el of root.querySelectorAll("g.og-node")) el.addEventListener("keydown", (ev) => ev.key === "Enter" && el.dispatchEvent(new Event("click")));
    root.addEventListener("click", (ev) => { if (ev.target === root) select(state.selected); });
    canvas.replaceChildren(root);
    const chosen = state.selected ? graph.nodes.find((n) => n.id === state.selected) : null;
    panel.replaceChildren(...(chosen ? detailPanel(chosen, graph, profile.records, select).filter(Boolean)
      : [h("p", { class: "muted" }, "Select a node to highlight what it connects to and see its details. Rule edges to people and things appear when a rule or entity is selected.")]));
  }

  const toggle = (key, label, color) => h("label", { class: "og-toggle" },
    h("input", { type: "checkbox", checked: true, onchange: (ev) => { filters[key] = ev.target.checked; draw(); } }),
    h("span", { class: "og-swatch", style: `background:${color}` }), label);
  host.append(
    h("div", { class: "og-controls" },
      ...Object.entries(NODE_TYPES).map(([key, type]) => toggle(key, type.label, type.color)),
      h("span", { class: "og-sep" }),
      ...Object.entries(TIER_COLORS).map(([tier, color]) => toggle(tier, `${tier} rules`, color)),
      h("span", { class: "og-note small muted" }, "Dashed outline: IND only. Dashed edge: reads a field; solid: compares it or requires the document."),
    ),
    h("div", { class: "og-body" }, canvas, panel),
  );
  draw();
  return host;
}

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

window.ontologyGraph = ontologyGraph;
window.referenceTables = referenceTables;

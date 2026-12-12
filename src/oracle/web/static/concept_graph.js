const REQ_COLORS = { violated: "#b3261e", satisfied: "#2e7d4f", not_evaluated: "#8795a8" };
const FLAG_COLORS = { bad: "#b3261e", warn: "#c98a00" };
const TEMPORAL_COLOR = "#7a5a99";
const GROUP_ANCHORS = {
  study: [0.42, 0.3], people: [0.1, 0.55], facilities: [0.82, 0.22], documents: [0.45, 0.85], requirements: [0.9, 0.68],
};
const LANES = [["IRB", "#2f6f9f"], ["Credentials", "#2f7d5b"], ["Delegation", "#c2591b"], ["Equipment", "#6b7a8c"]];
const PREFER = { cv_current: "doc:cv", credential_valid: "doc:medical_license", credential_not_soon: "doc:medical_license", approval_valid: "ProtocolVersion", approval_not_soon: "ProtocolVersion" };
const SCHEMA_POSITIONS = {
  Person: [330, 420], Task: [330, 230], "doc:cv": [90, 310], "doc:medical_license": [90, 400], "doc:gcp_certificate": [90, 490],
  "doc:financial_disclosure": [90, 580], "doc:delegation_log": [250, 600], "doc:training_log": [420, 600],
  "doc:protocol_signature_page": [520, 290], "doc:form_1572": [520, 470], ProtocolVersion: [740, 420], "doc:protocol": [740, 580],
  Study: [960, 420], ConsentVersion: [740, 190], "doc:consent_form": [560, 110], IrbAction: [880, 270], "doc:irb_letter": [1060, 190],
  Irb: [1060, 330], IbEdition: [1060, 500], "doc:investigator_brochure": [1230, 500], Site: [1180, 420], Lab: [1060, 650],
  "doc:lab_certificate": [1240, 720], "doc:lab_normal_ranges": [1240, 590], Asset: [900, 700], "doc:equipment_calibration": [900, 830],
  "doc:equipment_inventory": [720, 780], Activation: [560, 700],
};
const SVG = "http://www.w3.org/2000/svg";
const layouts = new Map();

function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value);
  }
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

function seeded(seed) {
  return () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
}

function sizeOf(node) {
  return { w: Math.max(56, Math.max(node.label.length * 6.3, (node.sub ?? "").length * 5.4) + 18), h: node.sub ? 34 : 24 };
}

function forceLayout(nodes, edges, pinned = {}) {
  const n = nodes.length;
  const W = 600 + n * 14, H = 420 + n * 10;
  const rand = seeded(11);
  const pos = new Map();
  for (const node of nodes) {
    const [ax, ay] = GROUP_ANCHORS[node.group] ?? [0.5, 0.5];
    pos.set(node.id, pinned[node.id] ? { ...pinned[node.id], vx: 0, vy: 0 } : { x: ax * W + (rand() - 0.5) * 220, y: ay * H + (rand() - 0.5) * 220, vx: 0, vy: 0 });
  }
  const k = Math.sqrt((W * H) / Math.max(n, 1)) * 0.7;
  const linked = edges.filter((e) => pos.has(e.source) && pos.has(e.target) && e.source !== e.target);
  for (let step = 0; step < 320; step++) {
    const t = 60 * (1 - step / 320) + 2;
    for (const a of pos.values()) { a.dx = 0; a.dy = 0; }
    const list = [...pos.entries()];
    for (let i = 0; i < list.length; i++) {
      for (let j = i + 1; j < list.length; j++) {
        const a = list[i][1], b = list[j][1];
        let dx = a.x - b.x, dy = a.y - b.y;
        const d = Math.max(Math.hypot(dx, dy), 1);
        if (d > 2.5 * k) continue;
        const f = (k * k) / d / d;
        dx *= f; dy *= f;
        a.dx += dx; a.dy += dy; b.dx -= dx; b.dy -= dy;
      }
    }
    for (const e of linked) {
      const a = pos.get(e.source), b = pos.get(e.target);
      const dx = a.x - b.x, dy = a.y - b.y, d = Math.max(Math.hypot(dx, dy), 1);
      const f = (d / k) * (e.weight ?? 1) * 0.9;
      a.dx -= dx * f; a.dy -= dy * f; b.dx += dx * f; b.dy += dy * f;
    }
    for (const node of nodes) {
      const p = pos.get(node.id), [ax, ay] = GROUP_ANCHORS[node.group] ?? [0.5, 0.5];
      p.dx += (ax * W - p.x) * 0.12; p.dy += (ay * H - p.y) * 0.12;
      if (pinned[node.id]) continue;
      const d = Math.max(Math.hypot(p.dx, p.dy), 1);
      p.x += (p.dx / d) * Math.min(d, t); p.y += (p.dy / d) * Math.min(d, t);
    }
  }
  const sizes = new Map(nodes.map((node) => [node.id, sizeOf(node)]));
  for (let pass = 0; pass < 120; pass++) {
    let moved = false;
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = pos.get(nodes[i].id), b = pos.get(nodes[j].id), sa = sizes.get(nodes[i].id), sb = sizes.get(nodes[j].id);
        const ox = (sa.w + sb.w) / 2 + 14 - Math.abs(a.x - b.x), oy = (sa.h + sb.h) / 2 + 10 - Math.abs(a.y - b.y);
        if (ox <= 0 || oy <= 0) continue;
        moved = true;
        const fixedA = pinned[nodes[i].id], fixedB = pinned[nodes[j].id];
        const share = fixedA || fixedB ? 1 : 0.5;
        if (oy < ox) {
          const s = (a.y <= b.y ? 1 : -1) * oy * share;
          if (!fixedA) a.y -= s; if (!fixedB) b.y += s;
        } else {
          const s = (a.x <= b.x ? 1 : -1) * ox * share;
          if (!fixedA) a.x -= s; if (!fixedB) b.x += s;
        }
      }
    }
    if (!moved) break;
  }
  return new Map([...pos].map(([id, p]) => [id, { x: p.x, y: p.y, ...sizes.get(id) }]));
}

const COLUMNS = { Person: 1, IrbAction: 2, Task: 2, ProtocolVersion: 3, ConsentVersion: 3, IbEdition: 3, Study: 4, Site: 4, Irb: 4, Lab: 5, Asset: 5 };

function layeredLayout(nodes, edges) {
  const cols = new Map();
  for (const node of nodes) {
    const col = node.column ?? COLUMNS[node.cls] ?? 4;
    if (!cols.has(col)) cols.set(col, []);
    cols.get(col).push(node);
  }
  const order = [...cols.keys()].sort((a, b) => a - b);
  const y = new Map(nodes.map((n) => [n.id, 0]));
  const pitch = (col) => Math.max(...cols.get(col).map((n) => sizeOf(n).h)) + 16;
  const place = (col) => { const list = cols.get(col), step = pitch(col); list.forEach((n, i) => y.set(n.id, i * step - ((list.length - 1) * step) / 2)); };
  order.forEach(place);
  const near = (id) => edges.flatMap((e) => (e.source === id ? [e.target] : e.target === id ? [e.source] : [])).filter((o) => y.has(o));
  for (let pass = 0; pass < 8; pass++) {
    for (const c of pass % 2 ? [...order].reverse() : order) {
      const list = cols.get(c);
      const key = new Map(list.map((n, i) => { const o = near(n.id); return [n.id, o.length ? o.reduce((a, b) => a + y.get(b), 0) / o.length : y.get(n.id) + i * 1e-3]; }));
      list.sort((a, b) => key.get(a.id) - key.get(b.id));
      place(c);
    }
  }
  const x = new Map();
  let at = 0;
  for (const c of order) {
    const width = Math.max(...cols.get(c).map((n) => sizeOf(n).w));
    x.set(c, at + width / 2);
    at += width + 70;
  }
  return new Map(nodes.map((n) => [n.id, { x: x.get(n.column ?? COLUMNS[n.cls] ?? 4), y: y.get(n.id), ...sizeOf(n) }]));
}

function egoLayout(nodes, center) {
  const put = (list, at) => list.map((n, i) => [n.id, at(i, list.length)]);
  const others = nodes.filter((n) => n.id !== center);
  const tasks = others.filter((n) => n.cls === "Task"), docs = others.filter((n) => n.group === "documents");
  const reqs = others.filter((n) => n.cls === "Requirement").sort((a, b) => (b.status === "violated") - (a.status === "violated"));
  const rest = others.filter((n) => !tasks.includes(n) && !docs.includes(n) && !reqs.includes(n));
  const half = Math.max(tasks.length, rest.length, 1) * 22 + 30, cols = 4;
  const spots = [
    [center, [0, 0]],
    ...put(tasks, (i, n) => [-400, (i - (n - 1) / 2) * 44]),
    ...put(rest, (i, n) => [400, (i - (n - 1) / 2) * 44]),
    ...put(docs, (i, n) => [(i - (n - 1) / 2) * 215, half + 80]),
    ...put(reqs, (i) => [((i % cols) - (cols - 1) / 2) * 250, -half - 70 - Math.floor(i / cols) * 50]),
  ];
  const byId = new Map(nodes.map((n) => [n.id, n]));
  return new Map(spots.map(([id, [x, y]]) => [id, { x, y, ...sizeOf(byId.get(id)) }]));
}

function placed(key, nodes, edges, pinned, mode = "force") {
  if (!layouts.has(key)) layouts.set(key, mode === "layered" ? layeredLayout(nodes, edges) : mode === "ego" ? egoLayout(nodes, Object.keys(pinned)[0]) : forceLayout(nodes, edges, pinned));
  return layouts.get(key);
}

function clip(box, toward) {
  const dx = toward.x - box.x, dy = toward.y - box.y;
  if (!dx && !dy) return { x: box.x, y: box.y };
  const scale = Math.min(box.w / 2 / Math.abs(dx || 1e-9), box.h / 2 / Math.abs(dy || 1e-9));
  return { x: box.x + dx * scale, y: box.y + dy * scale };
}

function geometry(edges, positions) {
  const groups = new Map();
  for (const e of edges) {
    const key = [e.source, e.target].sort().join("|");
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(e);
  }
  const out = new Map();
  for (const list of groups.values()) {
    list.forEach((e, i) => {
      const a = positions.get(e.source), b = positions.get(e.target);
      if (!a || !b || e.source === e.target) return;
      const [lo, hi] = e.source < e.target ? [a, b] : [b, a];
      const len = Math.hypot(hi.x - lo.x, hi.y - lo.y) || 1;
      const offset = (i - (list.length - 1) / 2) * 34;
      const ctrl = { x: (a.x + b.x) / 2 + (-(hi.y - lo.y) / len) * offset, y: (a.y + b.y) / 2 + ((hi.x - lo.x) / len) * offset };
      const p1 = clip(a, ctrl), p2 = clip(b, ctrl);
      out.set(e.id, { p1, p2, ctrl, mid: { x: 0.25 * p1.x + 0.5 * ctrl.x + 0.25 * p2.x, y: 0.25 * p1.y + 0.5 * ctrl.y + 0.25 * p2.y } });
    });
  }
  return out;
}

function renderGraph({ positions, nodes, edges, links = [], selected, near, onSelect, onDouble, onEdge, view }) {
  const geo = geometry(edges, positions);
  const lit = (id) => !near || near.has(id);
  const defs = svg("defs", {}, ...[["gray", "#7d8794"], ["red", FLAG_COLORS.bad], ["amber", FLAG_COLORS.warn], ["purple", TEMPORAL_COLOR]].map(([name, color]) =>
    svg("marker", { id: `arrow-${name}`, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" }, svg("path", { d: "M0,0 L10,5 L0,10 z", fill: color }))));
  const edgeLayer = edges.filter((e) => geo.has(e.id)).map((e) => {
    const g = geo.get(e.id);
    const color = e.color ?? (e.flag ? FLAG_COLORS[e.flag] : "#7d8794");
    const arrow = e.color === TEMPORAL_COLOR ? "purple" : e.flag === "bad" || e.color === FLAG_COLORS.bad ? "red" : e.flag === "warn" ? "amber" : "gray";
    const dim = near && !(near.has(e.source) && near.has(e.target));
    return svg("g", { class: `cg-edge${dim ? " dim" : ""}`, onclick: onEdge ? () => onEdge(e) : null },
      svg("title", {}, e.title ?? e.label),
      svg("path", { d: `M${g.p1.x},${g.p1.y} Q${g.ctrl.x},${g.ctrl.y} ${g.p2.x},${g.p2.y}`, stroke: color, "stroke-width": e.width ?? (e.flag ? 2.4 : 1.2), "stroke-dasharray": e.dash ? "5 4" : null, fill: "none", "marker-end": e.noArrow ? null : `url(#arrow-${arrow})` }),
      e.label ? svg("text", { x: g.mid.x, y: g.mid.y - 3, class: "cg-edge-label", fill: e.flag ? color : "#4a5565" }, e.label) : null);
  });
  const linkLayer = links.map((link) => {
    const a = geo.get(link.a)?.mid;
    const targetNode = positions.get(link.b);
    const b = geo.get(link.b)?.mid ?? (targetNode && link.a !== link.b ? clip(targetNode, a ?? targetNode) : null);
    if (!a || (!b && link.a !== link.b)) return null;
    const dim = link.dim ? " dim" : "";
    if (link.a === link.b) {
      return svg("g", { class: `cg-link${dim}` }, svg("title", {}, link.title),
        svg("path", { d: `M${a.x},${a.y} C${a.x - 46},${a.y + 62} ${a.x + 46},${a.y + 62} ${a.x},${a.y}`, stroke: TEMPORAL_COLOR, "stroke-dasharray": "5 4", fill: "none", "stroke-width": 1.6, "marker-end": "url(#arrow-purple)" }),
        svg("text", { x: a.x, y: a.y + 64, class: "cg-link-label" }, link.label));
    }
    const mx = (a.x + b.x) / 2 + (a.y - b.y) * 0.18, my = (a.y + b.y) / 2 + (b.x - a.x) * 0.18;
    return svg("g", { class: `cg-link${dim}` }, svg("title", {}, link.title),
      svg("path", { d: `M${a.x},${a.y} Q${mx},${my} ${b.x},${b.y}`, stroke: TEMPORAL_COLOR, "stroke-dasharray": "5 4", fill: "none", "stroke-width": 1.6, "marker-end": "url(#arrow-purple)" }),
      svg("text", { x: 0.25 * a.x + 0.5 * mx + 0.25 * b.x, y: 0.25 * a.y + 0.5 * my + 0.25 * b.y - 3, class: "cg-link-label" }, link.label));
  });
  const nodeLayer = nodes.map((node) => {
    const p = positions.get(node.id);
    const sel = selected === node.id ? " selected" : "";
    return svg("g", { class: `cg-node${lit(node.id) ? "" : " dim"}${sel}`, transform: `translate(${p.x - p.w / 2},${p.y - p.h / 2})`, tabindex: 0, role: "button", "aria-label": node.label,
      onclick: (ev) => { ev.stopPropagation(); onSelect(node.id); }, ondblclick: onDouble ? () => onDouble(node.id) : null },
      svg("title", {}, node.title ?? node.label),
      svg("rect", { width: p.w, height: p.h, rx: 6, fill: node.fill, stroke: node.stroke ?? node.fill, "stroke-dasharray": node.dash ? "4 3" : null }),
      svg("text", { x: p.w / 2, y: node.sub ? 14 : 16, class: "cg-node-text", fill: node.text ?? "#fff", "font-family": node.mono ? "ui-monospace, monospace" : null }, node.label),
      node.sub ? svg("text", { x: p.w / 2, y: 27, class: "cg-node-sub", fill: node.text ?? "#fff" }, node.sub) : null,
      node.badge ? svg("g", { transform: `translate(${p.w - 4},-2)` }, svg("rect", { x: -12, y: -6, width: 24, height: 13, rx: 6, fill: "#1c2430" }), svg("text", { x: 0, y: 4, class: "cg-badge" }, node.badge)) : null);
  });
  const xs = [...positions.values()];
  const box = view.box ?? (() => {
    const minX = Math.min(...xs.map((p) => p.x - p.w / 2)) - 40, maxX = Math.max(...xs.map((p) => p.x + p.w / 2)) + 40;
    const minY = Math.min(...xs.map((p) => p.y - p.h / 2)) - 40, maxY = Math.max(...xs.map((p) => p.y + p.h / 2)) + 60;
    return { x: minX, y: minY, w: maxX - minX, h: maxY - minY };
  })();
  view.box = box;
  const root = svg("svg", { viewBox: `${box.x} ${box.y} ${box.w} ${box.h}`, class: "cg-svg", role: "img", preserveAspectRatio: "xMidYMid meet" }, defs, linkLayer, edgeLayer, nodeLayer);
  root.addEventListener("click", () => onSelect(null));
  root.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    const rect = root.getBoundingClientRect(), scale = ev.deltaY > 0 ? 1.12 : 1 / 1.12;
    const fx = (ev.clientX - rect.left) / rect.width, fy = (ev.clientY - rect.top) / rect.height;
    const b = view.box;
    view.box = { x: b.x + b.w * fx * (1 - scale), y: b.y + b.h * fy * (1 - scale), w: b.w * scale, h: b.h * scale };
    root.setAttribute("viewBox", `${view.box.x} ${view.box.y} ${view.box.w} ${view.box.h}`);
  }, { passive: false });
  let drag = null;
  root.addEventListener("pointerdown", (ev) => { if (ev.target === root) drag = { x: ev.clientX, y: ev.clientY, box: { ...view.box } }; });
  root.addEventListener("pointermove", (ev) => {
    if (!drag) return;
    const rect = root.getBoundingClientRect();
    view.box = { ...drag.box, x: drag.box.x - ((ev.clientX - drag.x) / rect.width) * drag.box.w, y: drag.box.y - ((ev.clientY - drag.y) / rect.height) * drag.box.h };
    root.setAttribute("viewBox", `${view.box.x} ${view.box.y} ${view.box.w} ${view.box.h}`);
  });
  root.addEventListener("pointerup", () => { drag = null; });
  for (const el of root.querySelectorAll("g.cg-node")) el.addEventListener("keydown", (ev) => ev.key === "Enter" && el.dispatchEvent(new Event("click")));
  return root;
}

function chipToggle(label, color, on, change) {
  return h("label", { class: "og-toggle" }, h("input", { type: "checkbox", checked: on, onchange: (ev) => change(ev.target.checked) }), h("span", { class: "og-swatch", style: `background:${color}` }), label);
}

function chipList(items, select) {
  return items.map(([id, label]) => h("button", { type: "button", class: "chip chip-button", onclick: () => select(id) }, label));
}

function section(title, body) {
  return h("section", {}, h("h4", {}, title), body);
}

function attrRows(attrs) {
  const rows = Object.entries(attrs).filter(([, v]) => v !== null && v !== "" && !(Array.isArray(v) && !v.length));
  return rows.length ? h("dl", { class: "cg-attrs" }, rows.map(([k, v]) => [h("dt", {}, k), h("dd", { class: "mono small" }, Array.isArray(v) ? v.join(", ") : typeof v === "object" ? JSON.stringify(v) : String(v))])) : h("p", { class: "small muted" }, "No attributes.");
}

/* ---------------- Schema ---------------- */

function schemaView(profile) {
  const model = profile.schema;
  const groups = new Map(model.groups.map((g) => [g.id, g]));
  const nodeById = new Map(model.nodes.map((n) => [n.id, n]));
  const temporal = new Map(model.temporal.map((t) => [t.id, t]));
  const state = { groups: new Set(groups.keys()), relations: new Set(model.relations.map((r) => r.id)), temporal: true, selected: null };
  const view = {};
  const relationEdges = model.relations.flatMap((rel) => rel.pairs.map(([s, t]) => ({ id: `${rel.id}|${s}|${t}`, rel: rel.id, source: s, target: t, label: rel.id, title: `${rel.id}: ${rel.description}` })));
  const reqEdges = model.nodes.filter((n) => n.group === "requirements").flatMap((req) => {
    const classes = new Set(req.constrains.flatMap((id) => nodeById.has(id) ? [id] : model.relations.find((r) => r.id === id)?.pairs.flat() ?? []));
    return [...classes].map((cls) => ({ id: `constrains|${req.id}|${cls}`, rel: "constrains", source: req.id, target: cls, weight: 0.35 }));
  });
  const anchorEdge = (relId, hint) => {
    const rel = model.relations.find((r) => r.id === relId);
    const pair = rel.pairs.find(([, t]) => t === hint) ?? rel.pairs[0];
    return `${relId}|${pair[0]}|${pair[1]}`;
  };
  const links = model.temporal.map((t) => {
    const [lr, la] = t.left.split("."), [rr, ra] = t.right.split(".");
    const right = ra ? anchorEdge(rr, PREFER[t.id]) : "Activation";
    return { id: t.id, a: anchorEdge(lr, PREFER[t.id]), b: right, label: ra ? `${la} ${t.op} ${ra}` : t.label, title: `${t.left} ${t.op} ${t.right}\nChecks: ${t.checks.join(", ")}${t.note ? `\n${t.note}` : ""}` };
  });
  const host = h("div", { class: "og" });
  const canvas = h("div", { class: "og-canvas" });
  const panel = h("aside", { class: "og-panel" });
  const select = (id) => { state.selected = id === state.selected ? null : id; draw(); };

  function schemaLayout() {
    const classes = model.nodes.filter((n) => n.group !== "requirements").map((n) => ({ id: n.id, group: n.group, label: n.label }));
    const key = `schema:${model.profile}`;
    if (!layouts.has(key)) {
      const base = new Map(classes.map((c) => [c.id, { x: SCHEMA_POSITIONS[c.id][0], y: SCHEMA_POSITIONS[c.id][1], ...sizeOf(c) }]));
      const all = [...base.values()];
      const left = Math.min(...all.map((p) => p.x - p.w / 2)), right = Math.max(...all.map((p) => p.x + p.w / 2)), bottom = Math.max(...all.map((p) => p.y + p.h / 2));
      const reqs = model.nodes.filter((n) => n.group === "requirements").sort((a, b) => a.constrains[0].localeCompare(b.constrains[0]) || a.label.localeCompare(b.label));
      const columns = 5, pitch = 252;
      reqs.forEach((r, i) => base.set(r.id, { x: (left + right) / 2 + pitch * ((i % columns) - (columns - 1) / 2), y: bottom + 90 + Math.floor(i / columns) * 46, ...sizeOf({ label: r.label, sub: "x" }) }));
      layouts.set(key, base);
    }
    return layouts.get(key);
  }

  function neighbours(id, edges) {
    const near = new Set([id]);
    for (const e of edges) { if (e.source === id) near.add(e.target); if (e.target === id) near.add(e.source); }
    return near;
  }

  function draw() {
    const nodes = model.nodes.filter((n) => state.groups.has(n.group)).map((n) => {
      const color = groups.get(n.group).color;
      const req = n.group === "requirements";
      return { id: n.id, group: n.group, label: n.label, mono: req, fill: req ? "#fff" : color, stroke: req ? color : color, text: req ? "#1c2430" : "#fff", sub: req ? `${n.tier} · ${n.gate}` : null, dash: n.requires_ind, title: n.description };
    });
    const visible = new Set(nodes.map((n) => n.id));
    const layout = schemaLayout();
    const selectedReq = nodeById.get(state.selected)?.group === "requirements" ? nodeById.get(state.selected) : null;
    const relEdges = relationEdges.filter((e) => state.relations.has(e.rel) && visible.has(e.source) && visible.has(e.target));
    const shownReq = reqEdges.filter((e) => visible.has(e.source) && visible.has(e.target) && state.selected && (e.source === state.selected || e.target === state.selected));
    const highlighted = new Set(selectedReq ? selectedReq.constrains : []);
    const drawn = [...relEdges.map((e) => ({ ...e, color: highlighted.has(e.rel) ? TEMPORAL_COLOR : null, width: highlighted.has(e.rel) ? 3 : null })),
      ...shownReq.map((e) => ({ ...e, label: null, color: TEMPORAL_COLOR, noArrow: true, width: 1, dash: true }))];
    const activeLinks = state.temporal ? links.filter((l) => visible.has(l.b) || relEdges.some((e) => e.id === l.b)).filter((l) => relEdges.some((e) => e.id === l.a)) : [];
    const near = state.selected ? neighbours(state.selected, drawn) : null;
    const root = renderGraph({
      positions: layout, nodes, edges: drawn,
      links: activeLinks.map((l) => ({ ...l, dim: selectedReq ? !temporal.has(l.id) || !selectedReq.temporal.includes(l.id) : false })),
      selected: state.selected, near, onSelect: (id) => (id ? select(id) : (state.selected = null, draw())), view,
      onEdge: (e) => { state.selected = `rel:${e.rel}`; draw(); },
    });
    canvas.replaceChildren(root);
    panel.replaceChildren(...detail());
  }

  function relationRows(id) {
    return model.relations.filter((r) => r.pairs.some(([s, t]) => s === id || t === id)).map((r) => [r, r.pairs.filter(([s, t]) => s === id || t === id)]);
  }

  function temporalText(t) {
    return h("li", {}, h("code", {}, `${t.left} ${t.op} ${t.right}`), h("span", { class: "small muted" }, ` enforced by ${t.checks.join(", ")}.${t.note ? ` ${t.note}.` : ""}`));
  }

  function detail() {
    const id = state.selected;
    if (!id) return [h("p", { class: "muted" }, "Click a class to see its attributes, its relations and the requirements that constrain it. Click a relation label for its attributes. Dashed purple lines are temporal constraints between relation attributes.")];
    if (id.startsWith("rel:")) {
      const rel = model.relations.find((r) => `rel:${r.id}` === id);
      return [h("div", { class: "og-title" }, h("strong", {}, rel.id)), h("p", { class: "small muted" }, rel.description),
        section("Connects", h("ul", { class: "og-list" }, rel.pairs.map(([s, t]) => h("li", {}, h("span", { class: "mono small" }, `${nodeById.get(s).label} → ${nodeById.get(t).label}`))))),
        section("Attributes", rel.attrs.length ? attrRows(Object.fromEntries(rel.attrs.map((a) => [a, "date or value"]))) : h("p", { class: "small muted" }, "None.")),
        section("Temporal constraints", h("ul", { class: "og-list" }, model.temporal.filter((t) => t.left.startsWith(`${rel.id}.`) || t.right.startsWith(`${rel.id}.`)).map(temporalText))),
        section("Requirements constraining it", h("div", {}, chipList(model.nodes.filter((n) => n.constrains?.includes(rel.id)).map((n) => [n.id, n.label]), select)))];
    }
    const node = nodeById.get(id);
    if (node.group === "requirements") {
      return [h("div", { class: "og-title" }, tierBadge(node.tier), h("strong", {}, node.description)), h("p", { class: "mono small" }, node.label, node.requires_ind ? [" ", flag("IND only", "ind")] : null),
        section("Gate", h("p", { class: "small" }, node.gate === "monitor" ? "monitor: a dated warning, reported apart from activation blockers" : "activation: must hold by the planned activation date")),
        section("Constrains", h("div", {}, chipList(node.constrains.map((c) => [nodeById.has(c) ? c : `rel:${c}`, c]), select))),
        node.temporal.length ? section("Temporal constraint", h("ul", { class: "og-list" }, node.temporal.map((tid) => temporalText(temporal.get(tid))))) : null,
        section("Source", sourceLink(node.source))];
    }
    const relations = relationRows(id);
    return [h("div", { class: "og-title" }, h("strong", {}, node.label), h("span", { class: "chip" }, groups.get(node.group).label)), h("p", { class: "small muted" }, node.description),
      section("Attributes", node.attrs.length ? h("p", { class: "mono small" }, node.attrs.join(", ")) : h("p", { class: "small muted" }, "None.")),
      node.values ? section("Values", h("p", { class: "mono small" }, Object.entries(node.values).map(([k, v]) => `${k}: ${v.join(", ")}`).join("; "))) : null,
      section("Relations", h("ul", { class: "og-list" }, relations.map(([rel, pairs]) => h("li", {}, h("button", { type: "button", class: "chip chip-button", onclick: () => select(`rel:${rel.id}`) }, rel.id),
        h("span", { class: "small muted" }, ` ${pairs.map(([s, t]) => (s === id ? `→ ${nodeById.get(t).label}` : `← ${nodeById.get(s).label}`)).join(", ")}`),
        rel.attrs.length ? h("div", { class: "mono small muted" }, `{${rel.attrs.join(", ")}}`) : null)))),
      section("Requirements", h("div", {}, chipList(model.nodes.filter((n) => n.constrains?.some((c) => c === id || relations.some(([r]) => r.id === c))).map((n) => [n.id, n.label]), select)))];
  }

  host.append(
    h("div", { class: "og-controls" },
      ...model.groups.map((g) => chipToggle(g.label, g.color, true, (on) => { on ? state.groups.add(g.id) : state.groups.delete(g.id); draw(); })),
      h("span", { class: "og-sep" }), chipToggle("Temporal constraints", TEMPORAL_COLOR, true, (on) => { state.temporal = on; draw(); })),
    h("details", { class: "og-controls" }, h("summary", { class: "small" }, "Relation types"),
      h("div", { class: "og-controls" }, ...model.relations.map((r) => chipToggle(r.id, "#7d8794", true, (on) => { on ? state.relations.add(r.id) : state.relations.delete(r.id); draw(); })))),
    h("p", { class: "small muted" }, "Boxes are classes, arrows are typed relations, dashed purple arrows are temporal constraints between relation attributes, and purple-outlined boxes are requirements (dashed outline: IND only). Scroll to zoom, drag to pan."),
    h("div", { class: "og-body" }, canvas, panel));
  draw();
  return host;
}

/* ---------------- Binder ---------------- */

function timelineStrip(graph, focus, pick) {
  const dayOf = (iso) => Date.parse(iso);
  const day0 = Date.parse(graph.context.activation);
  const events = graph.events.filter((e) => Math.abs(Date.parse(e.date) - day0) < (Date.parse(e.date) < day0 ? 700 : 420) * 864e5);
  const lo = Math.min(...events.map((e) => dayOf(e.date))) - 12 * 864e5, hi = Math.max(...events.map((e) => dayOf(e.date))) + 12 * 864e5;
  const W = 1100, left = 84, right = 14, laneH = 22, top = 16;
  const x = (iso) => left + ((dayOf(iso) - lo) / (hi - lo)) * (W - left - right);
  const height = top + LANES.length * laneH + 40;
  const ctx = graph.context;
  const ticks = [];
  for (let d = new Date(lo); d.getTime() < hi; d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 3, 1))) ticks.push(d.toISOString().slice(0, 10));
  const labelled = new Map(LANES.map(([lane]) => [lane, -1e9]));
  const labels = [];
  const dots = events.filter((e) => e.lane !== "Audit").map((e) => {
    const lane = LANES.findIndex(([name]) => name === e.lane), cx = x(e.date), cy = top + lane * laneH + laneH / 2;
    const color = e.bad ? FLAG_COLORS.bad : e.warn ? FLAG_COLORS.warn : LANES[lane][1];
    const dim = focus && e.node !== focus;
    const showLabel = (focus ? e.node === focus : e.bad) && cx - labelled.get(e.lane) > 150;
    if (showLabel) labelled.set(e.lane, cx);
    return svg("g", { class: `tl-dot${dim ? " dim" : ""}`, onclick: e.node ? () => pick(e.node) : null },
      svg("title", {}, `${e.date}  ${e.label}${e.bad ? " (problem)" : e.warn ? " (expiring soon)" : ""}`),
      e.kind.endsWith("expiry") || e.kind === "calibration_due" ? svg("path", { d: `M${cx},${cy - 6} L${cx + 6},${cy} L${cx},${cy + 6} L${cx - 6},${cy} z`, fill: color }) : svg("circle", { cx, cy, r: 5, fill: color }),
      (showLabel && labels.push(svg("text", { x: cx > W - 240 ? cx - 9 : cx + 9, y: cy + 3.5, class: "tl-label", "text-anchor": cx > W - 240 ? "end" : "start", fill: color }, e.label.replace(/ \(.*/, ""))), null));
  });
  const mark = (iso, color, label, anchor) => [svg("line", { x1: x(iso), x2: x(iso), y1: top - 6, y2: height - 16, stroke: color, "stroke-width": 1.6 }),
    svg("text", { x: x(iso), y: height - 4, class: "tl-axis", "text-anchor": anchor, fill: color }, `${label} ${iso}`)];
  return svg("svg", { viewBox: `0 0 ${W} ${height + 4}`, class: "tl-svg", role: "img", "aria-label": "Timeline of dated events" },
    svg("rect", { x: x(ctx.activation), y: top - 6, width: Math.max(0, x(ctx.warning) - x(ctx.activation)), height: LANES.length * laneH + 6, fill: "#fff3d9" }),
    ...LANES.map(([name], i) => [svg("rect", { x: left, y: top + i * laneH, width: W - left - right, height: laneH, fill: i % 2 ? "#f6f8fa" : "#fff" }), svg("text", { x: 6, y: top + i * laneH + 15, class: "tl-lane" }, name)]),
    ticks.map((t) => [svg("line", { x1: x(t), x2: x(t), y1: top, y2: top + LANES.length * laneH, stroke: "#e3e7ec" }), svg("text", { x: x(t), y: top + LANES.length * laneH + 11, class: "tl-axis", "text-anchor": "middle", fill: "#8795a8" }, t.slice(0, 7))]),
    mark(ctx.as_of, "#6b7a8c", "audit", "end"), mark(ctx.activation, "#1f4e79", "activation", "start"),
    dots, labels);
}

function binderGraphView(graph, schemaModel, ui) {
  const nodes = new Map(graph.nodes.map((n) => [n.id, n]));
  const groups = new Map(graph.groups.map((g) => [g.id, g]));
  const temporal = new Map(schemaModel.temporal.map((t) => [t.id, t]));
  const view = {};
  const host = h("div", { class: "og" });
  const canvas = h("div", { class: "og-canvas cg-tall" });
  const panel = h("aside", { class: "og-panel" });
  const strip = h("div", { class: "tl-wrap" });
  const state = ui;
  const reqOnPeople = (id) => {
    const subjects = graph.edges.filter((e) => e.source === id && e.rel !== "asserted_by").map((e) => nodes.get(e.target).class);
    return subjects.filter((c) => c === "Person").length * 2 >= subjects.length && subjects.length > 0;
  };
  const docColumn = (id) => {
    const owner = graph.edges.filter((e) => e.source === id || e.target === id).map((e) => nodes.get(e.source === id ? e.target : e.source)).find((o) => o.group !== "documents" && o.class !== "Requirement");
    return owner ? (owner.class === "Person" ? 0.5 : (COLUMNS[owner.class] ?? 4) + 0.5) : 6.5;
  };
  const incident = (id) => graph.edges.filter((e) => e.source === id || e.target === id);
  const other = (e, id) => (e.source === id ? e.target : e.source);

  function pick(id) {
    state.selected = id;
    if (id && nodes.get(id).class === "Person" && state.focus !== id) { state.focus = id; view.box = null; state.onChange?.(); }
    draw();
  }

  function visibleSet() {
    if (state.focus) {
      const ids = new Set([state.focus, ...incident(state.focus).map((e) => other(e, state.focus))]);
      return { ids, ego: true };
    }
    const ids = new Set();
    for (const n of graph.nodes) {
      if (n.group === "documents" ? state.docs : n.class === "Task" ? state.tasks : n.class === "Requirement" ? n.attrs.status === "violated" || state.satisfied : true) ids.add(n.id);
    }
    return { ids, ego: false };
  }

  function draw() {
    const { ids, ego } = visibleSet();
    const hidden = (id) => !ids.has(id);
    const keep = graph.edges.filter((e) => ids.has(e.source) && ids.has(e.target) && (e.rel !== "satisfied_for" || ego || state.selected === e.source || state.selected === e.target) && (ego || e.rel !== "asserted_by" || state.docs));
    const flagged = new Set(keep.filter((e) => e.rel === "violated_by").map((e) => e.target));
    const drawnNodes = graph.nodes.filter((n) => ids.has(n.id) && (ego || n.class !== "Requirement" || n.attrs.status === "violated" || state.satisfied)).map((n) => {
      const req = n.class === "Requirement", doc = n.group === "documents";
      const status = !req ? null : ego ? (graph.edges.some((e) => e.source === n.id && e.target === state.focus && e.rel === "violated_by") ? "violated" : "satisfied") : n.attrs.status;
      const color = groups.get(n.group).color;
      const hiddenKids = incident(n.id).map((e) => other(e, n.id)).filter((o) => hidden(o) && nodes.get(o).class !== "Requirement");
      const sub = n.class === "Person" ? n.attrs.role.replaceAll("_", " ") : n.class === "IrbAction" ? n.attrs.approval_date ?? n.attrs.letter_date : req ? `${n.attrs.tier} ${status.replace("_", " ")}` : n.attrs.on_file === false ? "not on file" : null;
      return {
        id: n.id, group: n.group, cls: n.class, column: req ? (reqOnPeople(n.id) ? 0 : 6) : doc ? docColumn(n.id) : null, label: req ? n.label.replace("req:", "") : n.label, sub, mono: req, status,
        fill: req ? REQ_COLORS[status] : doc ? "#eef1f5" : color, stroke: flagged.has(n.id) ? FLAG_COLORS.bad : req ? REQ_COLORS[status] : doc ? "#a8b1be" : color,
        text: doc ? "#1c2430" : "#fff", dash: n.attrs.on_file === false || n.attrs.required, badge: hiddenKids.length ? String(hiddenKids.length) : null,
        title: `${n.class}\n${Object.entries(n.attrs).filter(([k]) => !["facts", "constrains", "temporal"].includes(k)).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : v}`).join("\n")}`,
      };
    });
    const shown = new Set(drawnNodes.map((n) => n.id));
    const drawnEdges = keep.filter((e) => shown.has(e.source) && shown.has(e.target)).map((e) => {
      const violated = e.rel === "violated_by", satisfied = e.rel === "satisfied_for";
      return { id: e.id, source: e.source, target: e.target, rel: e.rel, flag: e.flag, label: violated ? "violated_by" : satisfied ? null : e.rel === "delegated" ? "delegated" : e.label, color: violated ? FLAG_COLORS.bad : satisfied ? REQ_COLORS.satisfied : null, dash: e.rel === "asserted_by" || satisfied, width: violated ? 2.4 : satisfied ? 1 : null, weight: violated ? 1.4 : satisfied ? 0.3 : 1,
        title: `${e.rel}\n${Object.entries(e.attrs).map(([k, v]) => `${k}: ${v}`).join("\n")}${e.evidence.length ? `\nevidence: ${e.evidence.join(", ")}` : ""}` };
    });
    const mode = ego ? "ego" : "layered";
    const key = `${mode}:${graph.nodes.length}:${graph.edges.length}:${graph.context.activation}:${graph.profile}:${ego ? state.focus : "all"}:${[...shown].sort().join(",")}`;
    const layout = placed(key, drawnNodes, drawnEdges, ego ? { [state.focus]: { x: 0, y: 0 } } : {}, mode);
    const near = state.selected && shown.has(state.selected) ? new Set([state.selected, ...drawnEdges.flatMap((e) => (e.source === state.selected ? [e.target] : e.target === state.selected ? [e.source] : []))]) : null;
    canvas.replaceChildren(renderGraph({ positions: layout, nodes: drawnNodes, edges: drawnEdges, selected: state.selected, near, onSelect: (id) => { if (id === null) { state.selected = null; draw(); } else pick(id); }, onDouble: null, view }));
    strip.replaceChildren(timelineStrip(graph, state.focus, pick));
    panel.replaceChildren(...detail());
  }

  function edgeLine(e, id) {
    const o = nodes.get(other(e, id));
    const attrs = Object.entries(e.attrs).filter(([k]) => k !== "violates").map(([k, v]) => `${k}=${v}`).join(" ");
    return h("li", { class: e.flag ? `cg-flag-${e.flag}` : "" }, h("span", { class: "small muted" }, `${e.source === id ? "→" : "←"} ${e.rel} `),
      h("button", { type: "button", class: "chip chip-button", onclick: () => pick(o.id) }, o.label), attrs ? h("div", { class: "mono small muted" }, attrs) : null);
  }

  function detail() {
    const id = state.selected ?? state.focus;
    const node = id && nodes.get(id);
    if (!node) return [h("p", { class: "muted" }, "Click a person to see their ego network: delegation, tasks, credentials with expiry, training, signatures and the requirements that apply. Click anything else to highlight what it connects to. Hover edges and nodes for dates. Documents and tasks are hidden behind their entities (badge = hidden neighbours); use the toggles to show them.")];
    const links = incident(id);
    const reqEdges = links.filter((e) => e.rel === "violated_by" || e.rel === "satisfied_for");
    const body = [h("div", { class: "og-title" }, h("strong", {}, node.label), h("span", { class: "chip" }, node.class)), h("p", { class: "small muted" }, groups.get(node.group).label)];
    if (node.class === "Person") body.push(h("button", { type: "button", class: "run-button", onclick: () => { state.focus = state.focus === id ? null : id; view.box = null; state.onChange?.(); draw(); } }, state.focus === id ? "Back to full graph" : "Focus ego network"));
    if (node.class === "Requirement") {
      const a = node.attrs;
      body.push(h("div", { class: "og-title" }, tierBadge(a.tier), h("strong", { style: `color:${REQ_COLORS[a.status]}` }, a.status.replace("_", " "))), h("p", { class: "small" }, a.title),
        section("Gate", h("p", { class: "small" }, a.gate)), section("Constrains", h("p", { class: "mono small" }, a.constrains.join(", "))));
      if (a.temporal.length) body.push(section("Temporal constraint", h("ul", { class: "og-list" }, a.temporal.map((tid) => { const t = temporal.get(tid); return h("li", {}, h("code", {}, `${t.left} ${t.op} ${t.right}`)); }))));
      body.push(section("Source", sourceLink(a.source)));
      body.push(section("Violations", h("ul", { class: "og-list" }, reqEdges.filter((e) => e.rel === "violated_by").map((e) => h("li", {}, h("button", { type: "button", class: "chip chip-button", onclick: () => pick(e.target) }, nodes.get(e.target).label), h("div", { class: "small" }, e.attrs.message))))));
      const ok = reqEdges.filter((e) => e.rel === "satisfied_for");
      if (ok.length) body.push(section(`Satisfied for (${ok.length})`, h("div", {}, chipList(ok.map((e) => [e.target, nodes.get(e.target).label]), pick))));
      return body;
    }
    body.push(section("Attributes", attrRows(Object.fromEntries(Object.entries(node.attrs).filter(([k]) => k !== "facts")))));
    const state_ = (e) => nodes.get(e.source).attrs.status;
    const problems = reqEdges.filter((e) => e.rel === "violated_by"), applies = reqEdges.filter((e) => e.rel === "satisfied_for");
    if (problems.length || applies.length) {
      body.push(section("Requirements that apply", h("ul", { class: "og-list" },
        problems.map((e) => h("li", {}, h("span", { class: "cg-bad" }, "violated "), h("button", { type: "button", class: "chip chip-button", onclick: () => pick(e.source) }, nodes.get(e.source).label), h("div", { class: "small" }, e.attrs.message))),
        applies.length ? h("li", { class: "small muted" }, `${applies.length} satisfied: ${applies.map((e) => nodes.get(e.source).label.replace("req:", "")).join(", ")}`) : null)));
    }
    body.push(section("Relations", h("ul", { class: "og-list" }, links.filter((e) => !["violated_by", "satisfied_for"].includes(e.rel)).map((e) => edgeLine(e, id)))));
    void state_;
    return body;
  }

  host.append(strip, h("div", { class: "og-body" }, canvas, panel));
  draw();
  return host;
}

function binderPage(binders, runs, schemaModel, route, navigate) {
  const options = binders.filter((b) => ["dev", "hard"].includes(b.split)).sort((a, b) => a.split.localeCompare(b.split) || a.id.localeCompare(b.id));
  const binderId = route.binder ?? "hard-03";
  const chosen = options.find((b) => b.id === binderId) ?? options[0];
  const sources = [["truth", "Truth documents"], ...runs.flatMap((run) => run.models.filter((m) => m.name.includes("oracle") && m.cases.some((c) => c.id === chosen.id)).map((m) => [`run:${run.id}:${m.name}`, `${run.id} / ${m.name}`]))];
  const source = sources.some(([id]) => id === route.source) ? route.source : "truth";
  const ui = { docs: false, tasks: false, satisfied: false, focus: route.focus || null, selected: null, side: "extracted" };
  const body = h("div", {});
  const url = source === "truth" ? `/api/data/${chosen.split}/${chosen.id}/concepts` : (() => { const [, run, ...model] = source.split(":"); return `/api/runs/${encodeURIComponent(run)}/models/${encodeURIComponent(model.join(":"))}/binders/${encodeURIComponent(chosen.id)}/concepts`; })();
  const go = (patch) => navigate({ binder: chosen.id, source, focus: null, ...patch });
  const sync = () => history.replaceState(null, "", `#/ontology/binder/${encodeURIComponent(chosen.id)}/${encodeURIComponent(source)}/${ui.focus ? encodeURIComponent(ui.focus) : ""}`);
  ui.onChange = sync;

  function show(graph) {
    const controls = h("div", { class: "og-controls" },
      chipToggle("Show documents", "#a8b1be", ui.docs, (on) => { ui.docs = on; remount(); }),
      chipToggle("Show tasks", "#2f6f9f", ui.tasks, (on) => { ui.tasks = on; remount(); }),
      chipToggle("Show satisfied requirements", REQ_COLORS.satisfied, ui.satisfied, (on) => { ui.satisfied = on; remount(); }),
      ui.focus ? h("button", { type: "button", class: "run-button", onclick: () => { ui.focus = null; ui.selected = null; sync(); remount(); } }, "Back to full graph") : null,
      h("span", { class: "og-note small muted" }, `Profile ${graph.profile ?? "none"} · audit ${graph.context.as_of} · activation ${graph.context.activation} · red = violated, green = satisfied, red edges = dated facts that break a constraint`));
    const holder = h("div", {}), roles = h("div", {});
    const roleState = { showNa: false, get focus() { return ui.focus; }, pick: (id) => { ui.focus = id; ui.selected = id; remount(); } };
    function remount() { sync(); roles.replaceChildren(roleAssignmentPanel(graph.assignment, roleState)); holder.replaceChildren(binderGraphView(graph, schemaModel, ui)); }
    controls.prepend(chipToggle("Show planned and not-applicable lines", "#8795a8", false, (on) => { roleState.showNa = on; remount(); }));
    body.replaceChildren(roles, controls, holder);
    remount();
  }

  fetchJson(url).then((result) => {
    if (result.extracted) {
      const bar = h("div", { class: "og-controls" }, ...["extracted", "truth"].map((side) => h("button", { type: "button", class: `run-button ${ui.side === side ? "selected" : ""}`, onclick: () => { ui.side = side; ui.focus = null; show(result[side] ?? result.extracted); bar.querySelectorAll("button").forEach((b) => b.classList.toggle("selected", b.textContent.toLowerCase().startsWith(side))); } }, `${side} documents`)));
      body.before(bar);
      show(result.extracted);
    } else show(result);
  }).catch((error) => body.replaceChildren(h("p", { class: "muted" }, `No concept graph for this case: ${error.message}`)));

  return h("div", {},
    h("div", { class: "og-controls" },
      h("label", { class: "small" }, "Binder ", h("select", { onchange: (ev) => go({ binder: ev.target.value, source: "truth" }) }, options.map((b) => h("option", { value: b.id, selected: b.id === chosen.id }, `${b.split}/${b.id}`)))),
      h("label", { class: "small" }, "Source ", h("select", { onchange: (ev) => go({ source: ev.target.value }) }, sources.map(([id, label]) => h("option", { value: id, selected: id === source }, label)))),
      h("span", { class: "small muted" }, chosen.note)),
    body);
}

window.schemaView = schemaView;
window.binderPage = binderPage;

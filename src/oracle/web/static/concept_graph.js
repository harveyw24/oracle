(() => {
const SVGNS = "http://www.w3.org/2000/svg";
const FONT = "system-ui, 'Segoe UI', sans-serif";
const RED = "#b3261e";
const TIER_CHIPS = {
  P0: ["#fbe3e1", "#b3261e", "#7a1712"], P1: ["#fdeadb", "#c2591b", "#7a3a0c"], P2: ["#fdf3d6", "#b7791f", "#6e4a07"], P3: ["#e8edf3", "#6b7a8c", "#3d4a5a"],
};
const LANE_COLORS = { IRB: "#2f6f9f", Credentials: "#2f7d5b", Delegation: "#c2591b", Equipment: "#6b7a8c" };
const LANES = Object.keys(LANE_COLORS);
const COL_W = [170, 136, 140, 140, 140, 140];
const COL_GAP = [190, 160, 150, 150, 150];
const COL_X = COL_W.map((_, i) => 24 + COL_W.slice(0, i).reduce((a, b) => a + b, 0) + COL_GAP.slice(0, i).reduce((a, b) => a + b, 0));
const LANE_EDGES = [COL_X[0] - 10, COL_X[0] + COL_W[0] + 10, COL_X[1] + COL_W[1] + 2, COL_X[4] - 10];
const LANE_SPANS = [["Roles and people", 0, 0], ["Credentials and person documents", 1, 1], ["Study spine", 2, 3], ["Facilities", 4, 5]];
const SPINE_ORDER = ["study", "pv", "consent", "ib", "task", "irba", "f1572", "sigpage", "site", "irb", "lab", "asset", "labcert", "ranges", "cal", "inv"];
const STUDY_KEYS = new Set(["study", "pv", "consent", "ib", "task", "irba"]);
const FACILITY_KEYS = new Set(["site", "irb", "lab", "asset"]);
const CHIP_H = 15, CHIP_STEP = 18;
const measurer = document.createElement("canvas").getContext("2d");

function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVGNS, tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value);
  }
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

function textWidth(text, px, weight = 400) {
  measurer.font = `${weight} ${px}px ${FONT}`;
  return measurer.measureText(text).width;
}

function fit(text, px, width, weight = 400) {
  if (!text || textWidth(text, px, weight) <= width) return text ?? "";
  let end = text.length;
  while (end > 1 && textWidth(`${text.slice(0, end)}…`, px, weight) > width) end -= 1;
  return `${text.slice(0, end)}…`;
}

function chipStyle(item, mode) {
  if (item.status === "planned") return { fill: "#fff", stroke: "#8795a8", text: "#5c6877", dash: "3 2" };
  if (item.status === "na") return { fill: "#fff", stroke: "#b8c0cc", text: "#8795a8", dash: "3 2", faded: true };
  if (mode === "schema") {
    const [fill, stroke, text] = TIER_CHIPS[item.tier];
    return { fill, stroke, text };
  }
  return item.status === "violated" ? { fill: RED, stroke: RED, text: "#fff" } : { fill: "#e4f2e9", stroke: "#2e7d4f", text: "#1d5a37" };
}

function chipItems(chips, ui, mode) {
  const list = chips.filter((c) => (ui.planned || !c.planned) && (!ui.violationsOnly || c.status === "violated"));
  if (mode === "schema" || ui.expand) return list.map((c) => ({ id: c.id, text: c.label, status: c.status, tier: c.tier, chips: [c] }));
  const out = list.filter((c) => c.status === "violated").map((c) => ({ id: c.id, text: c.label, status: "violated", tier: c.tier, chips: [c] }));
  for (const [status, mark, word] of [["satisfied", "✓", "ok"], ["planned", "○", "planned"], ["na", "–", "n/a"]]) {
    const some = list.filter((c) => c.status === status);
    if (some.length) out.push({ id: `sum:${status}:${some[0].id}`, text: `${mark} ${some.length} ${word}`, status, tier: some[0].tier, chips: some, summary: true });
  }
  return out;
}

function boardLayout(board, ui) {
  const nodes = new Map(board.nodes.map((n) => [n.id, n]));
  const violated = board.chips.filter((c) => c.status === "violated");
  const keepNodes = new Set(violated.flatMap((c) => c.nodes)), keepEdges = new Set(violated.flatMap((c) => c.edges));
  const shown = (n) => !(n.kind === "pill" && !ui.pillDocs) && !(n.kind === "spine" && n.doc && !ui.studyDocs) && (!ui.violationsOnly || keepNodes.has(n.id));
  const vnodes = new Set(board.nodes.filter(shown).map((n) => n.id));
  const vedges = new Map(board.edges.filter((e) => vnodes.has(e.src) && vnodes.has(e.dst) && (!ui.violationsOnly || e.bus || keepEdges.has(e.id))).map((e) => [e.id, e]));
  const groups = new Map();
  const put = (key, chip) => { if (!groups.has(key)) groups.set(key, []); groups.get(key).push(chip); };
  for (const chip of board.chips) {
    const a = chip.anchor;
    if (a.kind === "edge") vedges.has(a.id) ? put(`e:${a.id}`, chip) : vnodes.has(a.fallback) && put(`n:${a.fallback}`, chip);
    else if (a.kind === "pill") vnodes.has(a.id) ? put(`p:${a.id}:${a.side}`, chip) : vnodes.has(a.fallback) && put(`n:${a.fallback}`, chip);
    else vnodes.has(a.id) && put(`n:${a.id}`, chip);
  }
  const items = new Map([...groups].map(([key, chips]) => [key, chipItems(chips, ui, board.mode).map((i) => ({ ...i, w: textWidth(i.text, 9.5, 500) + 14 }))]));
  const count = (key) => (items.get(key) ?? []).length;
  const pos = new Map();
  const place = (id, x, y, w, h) => pos.set(id, { x, y, w, h, cy: y + h / 2, right: x + w });
  let y = 46;
  const sections = [];
  for (const section of board.sections) {
    const blocks = section.blocks.filter((b) => b.cards.some((c) => vnodes.has(c)));
    if (!blocks.length && ui.violationsOnly) continue;
    sections.push({ section, y });
    y += 22;
    for (const block of blocks) {
      let cursor = y;
      for (const id of block.pills.filter((p) => vnodes.has(p))) {
        const h = Math.max(30, Math.max(count(`p:${id}:l`), count(`p:${id}:r`)) * CHIP_STEP) + 6;
        place(id, COL_X[1], cursor + (h - 30) / 2, COL_W[1], 30);
        cursor += h;
      }
      const cardHeights = block.cards.map((c) => 40 + count(`n:${c}`) * CHIP_STEP + 4);
      const height = Math.max(cursor - y, cardHeights.reduce((a, b) => a + b, 0));
      let top = y + (block.cards.length === 1 ? (height - cardHeights[0]) / 2 : 0);
      block.cards.forEach((c, i) => { place(c, COL_X[0], top, COL_W[0], 40); top += cardHeights[i]; });
      y += height + 8;
    }
    y += blocks.length ? 6 : 10;
  }
  let bottom = y;
  for (const col of [2, 3, 4, 5]) {
    const members = board.nodes.filter((n) => n.kind === "spine" && n.col === col && vnodes.has(n.id)).sort((a, b) => SPINE_ORDER.indexOf(a.key) - SPINE_ORDER.indexOf(b.key)).map((n) => {
      const ys = [...vedges.values()].filter((e) => e.src === n.id || e.dst === n.id).map((e) => pos.get(e.src === n.id ? e.dst : e.src)).filter(Boolean).map((p) => p.cy);
      return { n, h: 36 + count(`n:${n.id}`) * CHIP_STEP + 4, want: ys.length ? ys.reduce((a, b) => a + b, 0) / ys.length : null };
    });
    let last = 60;
    members.forEach((m) => { m.want ??= last + 40; last = m.want; });
    members.sort((a, b) => a.want - b.want);
    let cursor = 50;
    for (const m of members) {
      const top = Math.max(cursor, m.want - 18);
      place(m.n.id, COL_X[col], top, COL_W[col], 36);
      cursor = top + m.h + 14;
    }
    bottom = Math.max(bottom, cursor);
  }
  return { nodes, vnodes, vedges, items, pos, sections, height: bottom + 10, width: COL_X[5] + COL_W[5] + 24 };
}

function edgeGeometry(e, pos) {
  const a = pos.get(e.src), b = pos.get(e.dst);
  if (e.bus) return { d: `M${a.right},${a.cy} H${a.right + 16} V${b.cy} H${b.x}`, mx: a.right + 60, my: b.cy };
  if (e.arc) return { d: `M${a.x + a.w / 2},${a.y + a.h} V${b.y}`, mx: a.x + a.w / 2, my: (a.y + a.h + b.y) / 2 };
  const [x1, x2] = a.x < b.x ? [a.right, b.x] : [a.x, b.right];
  const xm = (x1 + x2) / 2;
  return { d: `M${x1},${a.cy} C${xm},${a.cy} ${xm},${b.cy} ${x2},${b.cy}`, mx: xm, my: (a.cy + b.cy) / 2 };
}

function focusSet(layout, board, ui) {
  const chip = ui.selected && board.chips.find((c) => c.id === ui.selected);
  if (chip) return { nodes: new Set(chip.nodes), edges: new Set(chip.edges), chip };
  const seed = [ui.focus, ui.selected].find((id) => id && layout.nodes.has(id));
  if (!seed) return null;
  const nodes = new Set([seed]), edges = new Set();
  const around = (id) => [...layout.vedges.values()].filter((e) => e.src === id || e.dst === id);
  const spread = (id) => around(id).forEach((e) => { edges.add(e.id); nodes.add(e.src); nodes.add(e.dst); });
  spread(seed);
  [...nodes].filter((n) => ["pill", "card"].includes(layout.nodes.get(n).kind)).forEach(spread);
  return { nodes, edges };
}

function drawBoard(board, ui, hooks) {
  const layout = boardLayout(board, ui);
  const { pos, items, vedges, vnodes } = layout;
  const near = focusSet(layout, board, ui);
  const violated = board.chips.filter((c) => c.status === "violated");
  const nodeKind = (id) => layout.nodes.get(id)?.kind;
  const badNodes = new Set(violated.flatMap((c) => c.nodes)), badEdges = new Set(violated.flatMap((c) => c.edges));
  const mark = (id, color) => svg("marker", { id: `ar-${id}`, viewBox: "0 0 8 8", refX: 7, refY: 4, markerWidth: 6, markerHeight: 6, orient: "auto" }, svg("path", { d: "M0,0 L8,4 L0,8 z", fill: color }));
  const root = svg("svg", { viewBox: `0 0 ${layout.width} ${layout.height}`, class: "cg-svg", role: "img", "aria-label": "Site board", onclick: hooks.clear }, svg("defs", {}, mark("red", RED), mark("grey", "#8795a8")));
  LANE_SPANS.forEach(([name, from, to], i) => {
    const x = LANE_EDGES[i], end = LANE_EDGES[i + 1] ?? layout.width - 4;
    root.append(svg("rect", { x, y: 8, width: end - x - 4, height: layout.height - 14, rx: 8, class: `cg-lane cg-lane-${i}` }), svg("text", { x: x + 8, y: 26, class: "cg-lane-title" }, name));
  });
  for (const { section, y } of layout.sections) {
    const empty = section.state === "empty", none = board.mode === "binder" && !section.count && !empty;
    root.append(svg("g", { class: none ? "cg-section faded" : "cg-section" },
      svg("text", { x: COL_X[0], y: y + 13, class: "cg-section-label", fill: empty ? RED : null }, fit(section.label, 11, COL_W[0] - (section.badge ? 34 : 0), 700)),
      section.badge ? svg("text", { x: COL_X[0] + COL_W[0], y: y + 13, class: "cg-section-badge", "text-anchor": "end" }, section.badge.replace("exactly ", "")) : null,
      empty ? svg("text", { x: COL_X[1], y: y + 13, class: "cg-section-empty" }, "required slot is empty") : null,
      section.generated === false ? svg("text", { x: COL_X[1], y: y + 13, class: "cg-section-note" }, "not generated in these binders") : null));
  }
  const edgeLayer = svg("g", {}), nodeLayer = svg("g", {}), chipLayer = svg("g", {});
  root.append(edgeLayer, nodeLayer, chipLayer);
  for (const e of vedges.values()) {
    const g = edgeGeometry(e, pos), bad = badEdges.has(e.id), quiet = !bad && !near && !e.bus && !e.arc && (nodeKind(e.src) === "pill" || nodeKind(e.dst) === "card"), label = [e.rel, e.label].filter(Boolean).join(" ");
    edgeLayer.append(svg("g", { class: `cg-edge${quiet ? " quiet" : ""}${near && !near.edges.has(e.id) ? " dim" : ""}${e.bus ? " bus" : ""}${ui.selected === e.id ? " selected" : ""}`, onclick: (ev) => { ev.stopPropagation(); hooks.pick(e.id); } },
      svg("path", { d: g.d, class: "cg-hit" }),
      svg("path", { d: g.d, class: "cg-line", stroke: bad ? RED : e.absent ? "#c58b87" : "#9aa5b4", "stroke-width": bad ? 2.2 : e.bus ? 1 : 1.5, "stroke-dasharray": e.absent || e.rel === "acknowledges" ? "5 3" : null, "marker-end": e.bus ? null : `url(#ar-${bad ? "red" : "grey"})` }),
      svg("text", { x: g.mx, y: g.my - 5, class: "cg-edge-label" }, e.absent ? `${e.rel}: not listed` : label),
      svg("title", {}, e.absent ? `${e.rel}: not on the form` : label)));
  }
  for (const n of board.nodes.filter((x) => vnodes.has(x.id))) nodeLayer.append(drawNode(n, pos.get(n.id), board, ui, badNodes.has(n.id), near && !near.nodes.has(n.id), violated, hooks));
  const placement = (key) => {
    const [kind, ...rest] = key.split(":");
    if (kind === "n") { const p = pos.get(rest.join(":")); return { x: p.x, y: p.y + p.h + 4, anchor: "start" }; }
    if (kind === "p") { const side = rest.pop(), p = pos.get(rest.join(":")); return side === "l" ? { x: p.x - 8, y: p.cy, anchor: "end", center: true } : { x: p.right + 8, y: p.cy, anchor: "start", center: true }; }
    const g = edgeGeometry(vedges.get(rest.join(":")), pos);
    return { x: g.mx, y: g.my, anchor: "middle", center: true };
  };
  const stacks = [...items].filter(([, list]) => list.length).map(([key, list]) => {
    const at = placement(key), h = list.length * CHIP_STEP - (CHIP_STEP - CHIP_H), w = Math.max(...list.map((i) => i.w));
    return { list, at, h, w, top: at.center ? at.y - h / 2 : at.y, x: at.anchor === "end" ? at.x - w : at.anchor === "middle" ? at.x - w / 2 : at.x, movable: key.startsWith("e:") };
  });
  const obstacles = [...stacks, ...[...pos].filter(([id]) => vnodes.has(id)).map(([, p]) => ({ x: p.x, w: p.w, top: p.y, h: p.h }))];
  const clash = (a, top) => obstacles.some((b) => a !== b && a.x < b.x + b.w + 2 && b.x < a.x + a.w + 2 && top < b.top + b.h + 3 && b.top < top + a.h + 3);
  for (const a of stacks.filter((st) => st.movable).sort((p, q) => p.top - q.top)) {
    const base = a.top;
    for (let k = 0; k < 40 && clash(a, a.top); k++) a.top = base + Math.ceil(k / 2) * 9 * (k % 2 ? 1 : -1);
  }
  for (const st of stacks) {
    st.list.forEach((item, i) => chipLayer.append(drawChip(item, st.at.anchor === "end" ? st.at.x - item.w : st.at.anchor === "middle" ? st.at.x - item.w / 2 : st.at.x, st.top + i * CHIP_STEP, board, ui, near, hooks)));
  }
  return root;
}

function drawNode(n, p, board, ui, bad, dim, violated, hooks) {
  const selected = ui.selected === n.id || ui.focus === n.id;
  const study = STUDY_KEYS.has(n.key), facility = FACILITY_KEYS.has(n.key), dashed = n.state === "missing" || n.state === "planned" || n.planned;
  const dark = n.kind === "spine" && (study || facility) && n.state !== "missing";
  const fill = n.state === "missing" || n.kind === "card" ? "#fff" : dark ? (study ? "#2f6f9f" : "#2f7d5b") : "#eef1f5";
  const stroke = bad ? RED : n.kind === "card" ? "#c2591b" : dark ? fill : "#a8b1be";
  const count = violated.filter((c) => c.nodes.includes(n.id)).length;
  const badge = n.kind === "card" ? (board.mode === "schema" ? n.badge.replace("exactly ", "") : count || null) : null;
  const badgeW = badge ? Math.max(22, textWidth(String(badge), 9, 700) + 10) : 0;
  const tx = p.x + (n.kind === "card" ? 10 : 6);
  return svg("g", { class: `cg-node${dim ? " dim" : ""}${selected ? " selected" : ""}`, onclick: (ev) => { ev.stopPropagation(); hooks.pick(n.id, true); } },
    svg("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: n.kind === "pill" ? 4 : 6, fill, stroke, "stroke-width": bad || selected ? 2.6 : 1.3, "stroke-dasharray": dashed ? "4 3" : null }),
    n.kind === "card" ? svg("rect", { x: p.x, y: p.y, width: 4, height: p.h, rx: 2, fill: "#c2591b" }) : null,
    svg("text", { x: tx, y: p.y + (n.sub ? p.h / 2 - 2 : p.h / 2 + 4), class: "cg-node-text", fill: dark ? "#fff" : "#1c2430" }, fit(n.label, 10.5, p.w - 16, 600)),
    n.sub ? svg("text", { x: tx, y: p.y + p.h / 2 + 10, class: "cg-node-sub", fill: n.state === "missing" ? RED : dark ? "#dbe7f2" : "#5c6877" }, fit(n.sub, 8.5, p.w - 14 - badgeW)) : null,
    badge ? svg("g", {}, svg("rect", { x: p.right - 4 - badgeW, y: p.y + p.h - 17, width: badgeW, height: 13, rx: 6.5, fill: board.mode === "schema" ? "#eef1f5" : RED, stroke: board.mode === "schema" ? "#a8b1be" : null }),
      svg("text", { x: p.right - 4 - badgeW / 2, y: p.y + p.h - 7.5, class: "cg-badge", fill: board.mode === "schema" ? "#3d4a5a" : "#fff" }, String(badge))) : null,
    svg("title", {}, `${n.label}${n.sub ? `\n${n.sub}` : ""}`));
}

function drawChip(item, x, y, board, ui, near, hooks) {
  const style = chipStyle(item, board.mode), ids = item.chips.map((c) => c.id);
  const selected = ids.includes(ui.selected);
  const lit = ui.linked && ids.some((id) => ui.linked.has(id));
  const dim = near && !(near.chip ? ids.includes(near.chip.id) : item.chips.some((c) => c.nodes.every((n) => near.nodes.has(n)) || near.nodes.has(c.anchor.id) || near.edges.has(c.anchor.id)));
  const title = item.chips.map((c) => `${c.req} [${c.tier} ${c.gate}${c.planned ? ", planned" : ""}]\n${c.statement}\n${c.window}`).join("\n\n");
  const target = item.summary && item.chips[0].anchor.kind !== "edge" ? () => hooks.pick(item.chips[0].anchor.kind === "pill" ? item.chips[0].anchor.id : item.chips[0].anchor.id, true) : () => hooks.chip(ids[0]);
  return svg("g", { class: `cg-chip${dim ? " dim" : ""}${selected ? " selected" : ""}${lit ? " picked" : ""}${style.faded ? " faded" : ""}`, onclick: (ev) => { ev.stopPropagation(); target(); } },
    svg("rect", { x, y, width: item.w, height: CHIP_H, rx: 7.5, fill: style.fill, stroke: style.stroke, "stroke-dasharray": style.dash }),
    svg("text", { x: x + item.w / 2, y: y + 10.8, class: "cg-chip-text", fill: style.text }, item.text),
    svg("title", {}, title));
}

function statusWord(status) {
  return { violated: "Violated", satisfied: "Satisfied", planned: "Planned, not checked", na: "Not applicable or not evaluated" }[status];
}

function chipDetail(chip, board, nodes, hooks) {
  const color = chip.status === "violated" ? RED : chip.status === "satisfied" ? "#2e7d4f" : "#5c6877";
  const gate = chip.gate === "monitor" ? "monitor: a dated warning, apart from activation blockers" : "activation: must hold by planned activation";
  const rows = [["Window", chip.window], ["Gate", gate], ["Condition", chip.condition], ["Checks", chip.checks.length ? chip.checks.join(", ") : "none yet (planned)"], ["Documents", chip.documents.join(", ")]].filter(([, v]) => v);
  return [
    h("div", { class: "og-title" }, tierBadge(chip.tier), board.mode === "binder" ? h("strong", { style: `color:${color}` }, statusWord(chip.status)) : h("span", { class: "chip" }, chip.planned ? "planned" : "checked"), chip.ind_only ? flag("IND only", "ind") : null),
    h("p", {}, chip.statement),
    h("dl", { class: "cg-attrs" }, rows.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
    chip.findings?.length ? section("Findings", h("ul", { class: "og-list" }, chip.findings.map((f) => h("li", { class: "cg-flag-bad" }, h("div", { class: "mono small" }, f.check), h("div", {}, f.message), f.documents.length ? h("div", { class: "small muted" }, `Evidence: ${f.documents.join(", ")}`) : null)))) : null,
    section("Constrains", h("div", {}, chip.nodes.filter((id) => nodes.has(id)).map((id) => h("button", { type: "button", class: "chip chip-button", onclick: () => hooks.pick(id, true) }, nodes.get(id).label)))),
    section("Source", sourceLink(chip.source)),
  ];
}

function nodeDetail(n, board, nodes, hooks) {
  const mine = board.chips.filter((c) => (n.kind === "card" ? c.nodes.includes(n.id) : c.anchor.id === n.id || c.anchor.fallback === n.id));
  const attrs = Object.entries(n.attrs ?? {}).filter(([, v]) => v !== null && v !== "" && typeof v !== "object");
  const links = board.edges.filter((e) => e.src === n.id || e.dst === n.id).filter((e) => nodes.has(e.src === n.id ? e.dst : e.src));
  return [
    h("div", { class: "og-title" }, h("strong", {}, n.label), h("span", { class: "chip" }, n.kind === "card" ? "role" : n.key)),
    n.sub ? h("p", { class: "small muted" }, n.sub) : null, n.note ? h("p", { class: "small muted" }, n.note) : null,
    attrs.length ? h("dl", { class: "cg-attrs" }, attrs.flatMap(([k, v]) => [h("dt", {}, k), h("dd", { class: "mono small" }, String(v))])) : null,
    section(`Requirements (${mine.length})`, h("ul", { class: "og-list" }, mine.map((c) => h("li", {}, h("button", { type: "button", class: "chip chip-button", style: c.status === "violated" ? `color:${RED}` : "", onclick: () => hooks.chip(c.id) }, c.label), h("span", { class: "small muted" }, ` ${board.mode === "schema" ? c.tier : c.status}`))))),
    section("Relations", h("ul", { class: "og-list" }, links.map((e) => {
      const o = nodes.get(e.src === n.id ? e.dst : e.src);
      return h("li", {}, h("span", { class: "small muted" }, `${e.src === n.id ? "→" : "←"} ${e.rel} `), h("button", { type: "button", class: "chip chip-button", onclick: () => hooks.pick(o.id, true) }, o.label));
    }))),
  ];
}

function eventMatch(board, ui) {
  const chip = ui.selected && board.chips.find((c) => c.id === ui.selected);
  if (chip) return chip.events.kinds.length ? (e) => chip.events.kinds.includes(e.kind) && chip.events.nodes.includes(e.node) : null;
  const id = ui.focus ?? ui.selected;
  return id ? (e) => e.node === id : null;
}

function timelineStrip(board, ui, hooks) {
  const ctx = board.context, day0 = Date.parse(ctx.activation), at = (iso) => Date.parse(iso);
  const events = board.events.filter((e) => Math.abs(at(e.date) - day0) < (at(e.date) < day0 ? 700 : 420) * 864e5);
  const lo = Math.min(...events.map((e) => at(e.date))) - 12 * 864e5, hi = Math.max(...events.map((e) => at(e.date))) + 12 * 864e5;
  const W = 1560, left = 84, right = 14, laneH = 22, top = 16, height = top + LANES.length * laneH + 40;
  const x = (iso) => left + ((Math.min(Math.max(at(iso), lo), hi) - lo) / (hi - lo)) * (W - left - right);
  const match = ui.pick ? (e) => e.kind === ui.pick.kind && e.node === ui.pick.node : eventMatch(board, ui);
  const ticks = [];
  for (let d = new Date(lo); d.getTime() < hi; d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 3, 1))) ticks.push(d.toISOString().slice(0, 10));
  const labelled = new Map(LANES.map((l) => [l, -1e9]));
  const bars = (board.intervals ?? []).filter((s) => s.start && at(s.end) > lo && at(s.start) < hi).map((s) => {
    const cy = top + LANES.indexOf(s.lane) * laneH + laneH / 2;
    const dim = match && !(ui.pick ? s.node === ui.pick.node : match({ kind: s.kind, node: s.node }) || s.node === (ui.focus ?? ui.selected));
    return svg("g", { class: `tl-bar${dim ? " dim" : ""}`, onclick: () => hooks.pickNode(s.node) }, svg("title", {}, `${s.label}: ${s.start ?? "before the window"} to ${s.end}`),
      svg("line", { x1: s.start ? x(s.start) : left, x2: x(s.end), y1: cy, y2: cy, stroke: s.bad ? RED : s.warn ? "#c98a00" : LANE_COLORS[s.lane], "stroke-width": 4, "stroke-linecap": "round", opacity: 0.35 }));
  });
  const dots = events.filter((e) => e.lane !== "Audit").map((e) => {
    const lane = LANES.indexOf(e.lane), cx = x(e.date), cy = top + lane * laneH + laneH / 2;
    const color = e.bad ? RED : e.warn ? "#c98a00" : LANE_COLORS[e.lane], dim = match && !match(e);
    const labelOn = (match ? match(e) : e.bad) && cx - labelled.get(e.lane) > 150;
    if (labelOn) labelled.set(e.lane, cx);
    return svg("g", { class: `tl-dot${dim ? " dim" : ""}`, onclick: () => hooks.pickEvent(e) }, svg("title", {}, `${e.date}  ${e.label}${e.bad ? " (problem)" : e.warn ? " (expiring soon)" : ""}`),
      e.kind.endsWith("expiry") || e.kind === "calibration_due" ? svg("path", { d: `M${cx},${cy - 6} L${cx + 6},${cy} L${cx},${cy + 6} L${cx - 6},${cy} z`, fill: color }) : svg("circle", { cx, cy, r: 5, fill: color }),
      labelOn ? svg("text", { x: cx > W - 240 ? cx - 9 : cx + 9, y: cy + 3.5, class: "tl-label", "text-anchor": cx > W - 240 ? "end" : "start", fill: color }, e.label.replace(/ \(.*/, "")) : null);
  });
  const rule = (iso, color, label, anchor) => [svg("line", { x1: x(iso), x2: x(iso), y1: top - 6, y2: height - 16, stroke: color, "stroke-width": 1.6 }), svg("text", { x: x(iso), y: height - 4, class: "tl-axis", "text-anchor": anchor, fill: color }, `${label} ${iso}`)];
  return svg("svg", { viewBox: `0 0 ${W} ${height + 4}`, class: "tl-svg", role: "img", "aria-label": "Timeline of dated events and periods" },
    svg("rect", { x: x(ctx.activation), y: top - 6, width: Math.max(0, x(ctx.warning) - x(ctx.activation)), height: LANES.length * laneH + 6, fill: "#fff3d9" }),
    LANES.map((name, i) => [svg("rect", { x: left, y: top + i * laneH, width: W - left - right, height: laneH, fill: i % 2 ? "#f6f8fa" : "#fff" }), svg("text", { x: 6, y: top + i * laneH + 15, class: "tl-lane" }, name)]),
    ticks.map((t) => [svg("line", { x1: x(t), x2: x(t), y1: top, y2: top + LANES.length * laneH, stroke: "#e3e7ec" }), svg("text", { x: x(t), y: top + LANES.length * laneH + 11, class: "tl-axis", "text-anchor": "middle", fill: "#8795a8" }, t.slice(0, 7))]),
    rule(ctx.as_of, "#6b7a8c", "audit", "end"), rule(ctx.activation, "#1f4e79", "activation", "start"), bars, dots);
}

function section(title, body) {
  return h("section", {}, h("h4", {}, title), body);
}

function toggle(label, color, on, change) {
  return h("label", { class: "og-toggle" }, h("input", { type: "checkbox", checked: on, onchange: (ev) => change(ev.target.checked) }), h("span", { class: "og-swatch", style: `background:${color}` }), label);
}

function legend(mode) {
  const sample = (text, s) => h("span", { class: "cg-key", style: `background:${s.fill};border-color:${s.stroke};color:${s.text};${s.dash ? "border-style:dashed" : ""}` }, text);
  const notes = { P0: "P0 blocks use", P1: "P1 blocks activation", P2: "P2 needs correction", P3: "P3 monitor" };
  const parts = mode === "schema" ? Object.entries(notes).map(([t, text]) => sample(text, chipStyle({ tier: t }, "schema"))) : [sample("violated", chipStyle({ status: "violated" }, "binder")), sample("satisfied", chipStyle({ status: "satisfied" }, "binder"))];
  return h("span", { class: "cg-legend" }, ...parts, sample("planned, not checked", chipStyle({ status: "planned" }, mode)), sample("not applicable", chipStyle({ status: "na" }, mode)));
}

function boardView(board, ui, options = {}) {
  const canvas = h("div", { class: "og-canvas cg-tall" }), panel = h("aside", { class: "cg-panel hidden" }), strip = h("div", { class: "tl-wrap" });
  const nodes = new Map(board.nodes.map((n) => [n.id, n])), chips = new Map(board.chips.map((c) => [c.id, c]));
  const hooks = {
    clear: () => { ui.selected = ui.focus = ui.pick = null; draw(); },
    pick: (id, focus = false) => { ui.pick = null; ui.selected = ui.selected === id ? null : id; ui.focus = focus && ui.selected ? id : null; draw(); },
    chip: (id) => { ui.pick = ui.focus = null; ui.selected = ui.selected === id ? null : id; draw(); },
    pickNode: (id) => { if (nodes.has(id)) { ui.pick = null; ui.selected = ui.focus = id; draw(); } },
    pickEvent: (e) => {
      ui.pick = { kind: e.kind, node: e.node };
      ui.selected = ui.focus = nodes.has(e.node) ? e.node : null;
      ui.linked = new Set(board.chips.filter((c) => c.events.kinds.includes(e.kind) && c.events.nodes.includes(e.node)).map((c) => c.id));
      draw();
    },
  };
  function draw() {
    if (!ui.pick) ui.linked = null;
    options.sync?.();
    canvas.replaceChildren(drawBoard(board, ui, hooks));
    if (board.mode === "binder") strip.replaceChildren(timelineStrip(board, ui, hooks));
    const chip = ui.selected && chips.get(ui.selected), node = !chip && nodes.get(ui.focus ?? ui.selected);
    panel.classList.toggle("hidden", !chip && !node);
    panel.replaceChildren(h("button", { type: "button", class: "cg-close", onclick: hooks.clear, "aria-label": "Close" }, "×"), ...(chip ? chipDetail(chip, board, nodes, hooks) : node ? nodeDetail(node, board, nodes, hooks) : []).filter(Boolean));
  }
  const names = [...new Set([...board.nodes.filter((n) => n.kind !== "pill").map((n) => n.label), ...board.chips.map((c) => c.req)])];
  const search = h("input", { type: "search", list: `cg-names-${board.mode}`, placeholder: "Jump to a person, document or requirement", class: "cg-search", onchange: (ev) => {
    const q = ev.target.value.trim().toLowerCase();
    const chip = board.chips.find((c) => c.req === q && c.status === "violated") ?? board.chips.find((c) => c.req === q);
    const node = board.nodes.find((n) => n.label.toLowerCase() === q) ?? board.nodes.find((n) => n.kind !== "pill" && n.label.toLowerCase().includes(q));
    if (chip) { ui.selected = null; hooks.chip(chip.id); } else if (node) hooks.pickNode(node.id);
  } });
  const refresh = (key) => (on) => { ui[key] = on; draw(); };
  const controls = h("div", { class: "og-controls" },
    toggle("Person documents", "#a8b1be", ui.pillDocs, refresh("pillDocs")), toggle("Study documents", "#a8b1be", ui.studyDocs, refresh("studyDocs")), toggle("Planned requirements", "#8795a8", ui.planned, refresh("planned")),
    board.mode === "binder" ? [toggle("Violations only", RED, ui.violationsOnly, refresh("violationsOnly")), toggle("Expand all chips", "#2e7d4f", ui.expand, refresh("expand"))] : null,
    search, h("datalist", { id: `cg-names-${board.mode}` }, names.map((n) => h("option", { value: n }))),
    h("button", { type: "button", class: "run-button", onclick: hooks.clear }, "Clear focus"), legend(board.mode));
  const host = h("div", { class: "og cg-board" }, controls, board.mode === "binder" ? strip : null, h("div", { class: "cg-stage" }, canvas, panel));
  draw();
  return host;
}

const defaultUi = () => ({ pillDocs: true, studyDocs: true, planned: true, violationsOnly: false, expand: false, focus: null, selected: null, pick: null, linked: null });

function schemaView(profile) {
  const board = profile.board, d = board.defaults;
  return h("div", {},
    h("p", { class: "small muted" }, `${board.counts.checked} requirements are checked and ${board.counts.planned} are planned. Each chip sits on the document or relation it constrains and carries its time window (warning ${d.warning_days} days, CV ${d.cv_max_age_months} months, GCP ${d.gcp_validity_months} months). Chip colour is the tier. Hover a line for its relation. Click a chip for statement, gate and source, or a role or entity to focus its neighbourhood.`),
    boardView(board, defaultUi()));
}

function binderPage(binders, runs, route, navigate) {
  const options = binders.filter((b) => ["dev", "hard"].includes(b.split)).sort((a, b) => a.split.localeCompare(b.split) || a.id.localeCompare(b.id));
  const chosen = options.find((b) => b.id === (route.binder ?? "hard-03")) ?? options[0];
  const sources = [["truth", "Truth documents"], ...runs.flatMap((run) => run.models.filter((m) => m.name.includes("oracle") && m.cases.some((c) => c.id === chosen.id)).map((m) => [`run:${run.id}:${m.name}`, `${run.id} / ${m.name}`]))];
  const source = sources.some(([id]) => id === route.source) ? route.source : "truth";
  const ui = { ...defaultUi(), focus: route.focus || null, selected: route.focus || null };
  const body = h("div", {});
  const url = source === "truth" ? `/api/data/${chosen.split}/${chosen.id}/concepts` : (() => { const [, run, ...model] = source.split(":"); return `/api/runs/${encodeURIComponent(run)}/models/${encodeURIComponent(model.join(":"))}/binders/${encodeURIComponent(chosen.id)}/concepts`; })();
  const sync = () => history.replaceState(null, "", `#/ontology/binder/${encodeURIComponent(chosen.id)}/${encodeURIComponent(source)}/${ui.focus?.startsWith("person:") ? encodeURIComponent(ui.focus) : ""}`);
  const show = (graph) => body.replaceChildren(h("p", { class: "small muted" }, `Profile ${graph.profile ?? "none"} · audit ${graph.context.as_of} · activation ${graph.context.activation}. Same layout as the schema, filled with this binder's people and documents. Red chips are violated requirements, green are satisfied, grey are planned. A violated chip turns its relation and both ends red. Click a timeline dot to see the chips it belongs to.`), boardView(graph.board, ui, { sync }));
  fetchJson(url).then((result) => {
    if (result.extracted) {
      const bar = h("div", { class: "og-controls" }, ...["extracted", "truth"].map((side) => h("button", { type: "button", class: `run-button ${side === "extracted" ? "selected" : ""}`, onclick: () => { ui.focus = ui.selected = null; show(result[side] ?? result.extracted); bar.querySelectorAll("button").forEach((b) => b.classList.toggle("selected", b.textContent.startsWith(side))); } }, `${side} documents`)));
      body.before(bar);
      show(result.extracted);
    } else show(result);
  }).catch((error) => body.replaceChildren(h("p", { class: "muted" }, `No concept graph for this case: ${error.message}`)));
  const go = (patch) => navigate({ binder: chosen.id, source, focus: null, ...patch });
  return h("div", {},
    h("div", { class: "og-controls" },
      h("label", { class: "small" }, "Binder ", h("select", { onchange: (ev) => go({ binder: ev.target.value, source: "truth" }) }, options.map((b) => h("option", { value: b.id, selected: b.id === chosen.id }, `${b.split}/${b.id}`)))),
      h("label", { class: "small" }, "Source ", h("select", { onchange: (ev) => go({ source: ev.target.value }) }, sources.map(([id, label]) => h("option", { value: id, selected: id === source }, label)))),
      h("span", { class: "small muted" }, chosen.note)),
    body);
}

  window.schemaView = schemaView;
  window.binderPage = binderPage;
})();

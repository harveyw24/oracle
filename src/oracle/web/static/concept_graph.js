(() => {
const SVGNS = "http://www.w3.org/2000/svg";
const FONT = "system-ui, 'Segoe UI', sans-serif";
const RED = "#dc2626", GREEN = ["#ecfdf5", "#059669", "#065f46"];
const TIER_CHIPS = {
  P0: ["#fef2f2", "#dc2626", "#991b1b"], P1: ["#fff7ed", "#ea580c", "#9a3412"], P2: ["#fefce8", "#ca8a04", "#854d0e"], P3: ["#f1f5f9", "#64748b", "#334155"],
};
const LANE_COLORS = { IRB: "#2f6f9f", Credentials: "#2f7d5b", Delegation: "#c2591b", Equipment: "#6b7a8c" };
const LANES = Object.keys(LANE_COLORS);
const COL_W = [172, 208, 160, 160, 160, 160];
const COL_GAP = [110, 90, 100, 120, 100];
const COL_X = COL_W.map((_, i) => 24 + COL_W.slice(0, i).reduce((a, b) => a + b, 0) + COL_GAP.slice(0, i).reduce((a, b) => a + b, 0));
const LANE_SPANS = [["Roles and people", 0, 0], ["Staff records", 1, 1], ["Study spine", 2, 3], ["Facilities", 4, 5]];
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
  if (item.status === "na") return { fill: "#fff", stroke: "#b8c0cc", text: "#8795a8", dash: "3 2", faded: true };
  if (mode === "schema") {
    const [fill, stroke, text] = TIER_CHIPS[item.tier];
    return { fill, stroke, text };
  }
  return item.status === "violated" ? { fill: RED, stroke: RED, text: "#fff" } : { fill: GREEN[0], stroke: GREEN[1], text: GREEN[2] };
}

function chipItems(chips, ui, mode) {
  const list = chips.filter((c) => (!ui.violationsOnly || c.status === "violated"));
  const text = (c) => `${c.scope === "relation" ? "⇄ " : ""}${c.timed ? "◔ " : ""}${c.label}`;
  if (mode === "schema" || ui.expand) return list.map((c) => ({ id: c.id, text: text(c), status: c.status, tier: c.tier, chips: [c] }));
  return list.filter((c) => c.status === "violated").map((c) => ({ id: c.id, text: text(c), status: "violated", tier: c.tier, chips: [c] }));
}

function boardLayout(board, ui) {
  const nodes = new Map(board.nodes.map((n) => [n.id, n]));
  const violated = board.chips.filter((c) => c.status === "violated");
  const keepNodes = new Set(violated.flatMap((c) => c.nodes)), keepEdges = new Set(violated.flatMap((c) => c.edges));
  const shown = (n) => !ui.violationsOnly || keepNodes.has(n.id);
  const vnodes = new Set(board.nodes.filter(shown).map((n) => n.id));
  const vedges = new Map(board.edges.filter((e) => vnodes.has(e.src) && vnodes.has(e.dst) && (!ui.violationsOnly || e.bus || keepEdges.has(e.id))).map((e) => [e.id, e]));
  const groups = new Map();
  const put = (key, chip) => { if (!groups.has(key)) groups.set(key, []); groups.get(key).push(chip); };
  const marks = new Map();
  for (const chip of board.chips) {
    const edge = chip.scope === "relation" && chip.edges.find((id) => vedges.has(id));
    if (edge) {
      if (!marks.has(edge)) marks.set(edge, []);
      marks.get(edge).push(chip);
      continue;
    }
    const home = [chip.home, chip.fallback].find((id) => vnodes.has(id));
    if (home) put(home, chip);
  }
  const items = new Map([...groups].map(([key, chips]) => [key, chipItems(chips, ui, board.mode).map((i) => ({ ...i, w: textWidth(i.text, 9.5, 500) + 14 }))]));
  const count = (id) => (items.get(id) ?? []).length;
  const below = (id, base) => base + count(id) * CHIP_STEP + (count(id) ? 4 : 0);
  const pos = new Map();
  const place = (id, x, y, w, h) => pos.set(id, { x, y, w, h, cy: y + h / 2, right: x + w });
  let y = 38;
  const sections = [];
  for (const section of board.sections) {
    const blocks = section.blocks.filter((b) => b.cards.some((c) => vnodes.has(c)));
    if (!blocks.length && ui.violationsOnly) continue;
    sections.push({ section, y });
    y += 22;
    for (const block of blocks) {
      let cursor = y;
      for (const id of block.pills.filter((p) => vnodes.has(p))) {
        const h = below(id, 30) + 6;
        place(id, COL_X[1], cursor, COL_W[1], 30);
        cursor += h;
      }
      const cardHeights = block.cards.map((c) => below(c, 40) + 4);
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
      return { n, h: below(n.id, 36), want: ys.length ? ys.reduce((a, b) => a + b, 0) / ys.length : null };
    });
    let last = 60;
    members.forEach((m) => { m.want ??= last + 40; last = m.want; });
    members.sort((a, b) => a.want - b.want);
    let cursor = 42;
    for (const m of members) {
      const top = Math.max(cursor, m.want - 18);
      place(m.n.id, COL_X[col], top, COL_W[col], 36);
      cursor = top + m.h + 14;
    }
    bottom = Math.max(bottom, cursor);
  }
  const reach = (id) => { const p = pos.get(id); return p ? Math.max(p.right, p.x + Math.max(0, ...(items.get(id) ?? []).map((i) => i.w))) : 0; };
  const width = Math.max(COL_X[5] + COL_W[5], ...[...vnodes].map(reach)) + 24;
  return { nodes, vnodes, vedges, items, marks, pos, sections, reach, height: bottom + 10, width };
}

function cubic(p0, p1, p2, p3) {
  return (t) => {
    const u = 1 - t, w = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t];
    return { x: w[0] * p0[0] + w[1] * p1[0] + w[2] * p2[0] + w[3] * p3[0], y: w[0] * p0[1] + w[1] * p1[1] + w[2] * p2[1] + w[3] * p3[1] };
  };
}

function edgeGeometry(e, pos) {
  const a = pos.get(e.src), b = pos.get(e.dst);
  if (e.bus) return { d: `M${a.right},${a.cy} H${a.right + 16} V${b.cy} H${b.x}`, at: (t) => ({ x: a.right + 16 + (b.x - a.right - 16) * t, y: b.cy }), fixed: true };
  if (e.arc) {
    const y1 = a.cy + 7, y2 = b.cy - 7, xl = a.x - 34;
    return { d: `M${a.x},${y1} C${xl},${y1} ${xl},${y2} ${b.x},${y2}`, at: cubic([a.x, y1], [xl, y1], [xl, y2], [b.x, y2]), fixed: true };
  }
  const [x1, x2] = a.x < b.x ? [a.right, b.x] : [a.x, b.right];
  const xm = (x1 + x2) / 2;
  return { d: `M${x1},${a.cy} C${xm},${a.cy} ${xm},${b.cy} ${x2},${b.cy}`, at: cubic([x1, a.cy], [xm, a.cy], [xm, b.cy], [x2, b.cy]) };
}

const MARK_T = [0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.2, 0.8];

function overlap(r, boxes) {
  let area = 0;
  for (const o of boxes) {
    const w = Math.min(r.x + r.w, o.x + o.w) - Math.max(r.x, o.x), h = Math.min(r.y + r.h, o.y + o.h) - Math.max(r.y, o.y);
    if (w > 0 && h > 0) area += w * h;
  }
  return area;
}

function placeMark(g, w, boxes) {
  let best = null;
  for (const t of g.fixed ? [0.5] : MARK_T) {
    const p = g.at(t), r = { x: p.x - w / 2 - 2, y: p.y - CHIP_H / 2 - 2, w: w + 4, h: CHIP_H + 4 };
    const cost = overlap(r, boxes);
    if (!best || cost < best.cost) best = { ...p, r, cost };
    if (!cost) break;
  }
  boxes.push(best.r);
  return best;
}

function focusSet(layout, board, ui) {
  const chip = ui.selected && board.chips.find((c) => c.id === ui.selected);
  if (chip) return { nodes: new Set(chip.nodes), edges: new Set(chip.edges), chip };
  const edge = ui.selected && layout.vedges.get(ui.selected);
  if (edge) return { nodes: new Set([edge.src, edge.dst]), edges: new Set([edge.id]) };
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
  const view = svg("g", { class: "cg-viewport" });
  const root = svg("svg", { class: "cg-svg", role: "img", "aria-label": "Site board", onclick: hooks.clear }, svg("defs", {}, mark("red", RED), mark("grey", "#8795a8")), view);
  LANE_SPANS.forEach(([name, from, to], i) => {
    const members = [...vnodes].filter((id) => pos.has(id) && layout.nodes.get(id).col >= from && layout.nodes.get(id).col <= to);
    if (!members.length) return;
    const x = Math.min(COL_X[from], ...members.map((id) => pos.get(id).x)) - 12, end = Math.max(COL_X[to] + COL_W[to], ...members.map(layout.reach)) + 12;
    view.append(svg("rect", { x, y: 8, width: end - x, height: layout.height - 14, rx: 8, class: `cg-lane cg-lane-${i}` }), svg("text", { x: x + 8, y: 26, class: "cg-lane-title" }, name));
  });
  for (const { section, y } of layout.sections) {
    const showBadge = section.badge && board.mode === "schema";
    const empty = section.state === "empty", none = board.mode === "binder" && !section.count && !empty;
    view.append(svg("g", { class: none ? "cg-section faded" : "cg-section" },
      svg("text", { x: COL_X[0], y: y + 13, class: "cg-section-label", fill: empty ? RED : null }, fit(section.label, 11, COL_W[0] - (showBadge ? 34 : 0), 700)),
      showBadge ? svg("text", { x: COL_X[0] + COL_W[0], y: y + 13, class: "cg-section-badge", "text-anchor": "end" }, section.badge.replace("exactly ", "")) : null,
      empty ? svg("text", { x: COL_X[1], y: y + 13, class: "cg-section-empty" }, "required slot is empty") : null,
      section.generated === false ? svg("text", { x: COL_X[1], y: y + 13, class: "cg-section-note" }, "not generated in these binders") : null));
  }
  const edgeLayer = svg("g", {}), nodeLayer = svg("g", {}), chipLayer = svg("g", {}), edgeEls = new Map();
  view.append(edgeLayer, nodeLayer, chipLayer);
  for (const e of vedges.values()) {
    const g = edgeGeometry(e, pos), bad = badEdges.has(e.id), quiet = !bad && !near && !e.bus && !e.arc && !layout.marks.has(e.id) && (nodeKind(e.src) === "pill" || nodeKind(e.dst) === "card"), label = [e.rel, e.label].filter(Boolean).join(" ");
    const tier = board.mode === "schema" && layout.marks.has(e.id) ? markTier(layout.marks.get(e.id)) : null;
    const el = svg("g", { "data-tier": tier, class: `cg-edge${quiet ? " quiet" : ""}${near && !near.edges.has(e.id) ? " dim" : ""}${e.bus ? " bus" : ""}${ui.selected === e.id ? " selected" : ""}`, onclick: (ev) => { ev.stopPropagation(); hooks.pick(e.id); } },
      svg("path", { d: g.d, class: "cg-hit" }),
      svg("path", { d: g.d, class: "cg-line", stroke: bad ? RED : e.absent ? "#f0a3a3" : tier ? TIER_CHIPS[tier][1] : "#a3abb8", "stroke-width": bad ? 2.2 : e.bus ? 1 : 1.5, "stroke-dasharray": e.absent || e.rel === "acknowledges" ? "5 3" : null, "marker-end": e.bus ? null : `url(#ar-${bad ? "red" : "grey"})` }),
      svg("text", { x: g.at(0.5).x, y: g.at(0.5).y - 9, class: "cg-edge-label" }, e.absent ? `${e.rel}: not listed` : label),
      svg("title", {}, e.absent ? `${e.rel}: not on the form` : label));
    edgeEls.set(e.id, el);
    edgeLayer.append(el);
  }
  for (const n of board.nodes.filter((x) => vnodes.has(x.id))) nodeLayer.append(drawNode(n, pos.get(n.id), board, ui, badNodes.has(n.id), near && !near.nodes.has(n.id), violated, hooks));
  const stacks = [...items].filter(([, list]) => list.length).map(([id, list]) => {
    const p = pos.get(id);
    return { list, x: p.x, top: p.y + p.h + 4 };
  });
  const boxes = [...vnodes].map((id) => pos.get(id)).filter(Boolean).map((p) => ({ x: p.x, y: p.y, w: p.w, h: p.h }));
  for (const st of stacks) st.list.forEach((item, i) => {
    boxes.push({ x: st.x, y: st.top + i * CHIP_STEP, w: item.w, h: CHIP_H });
    chipLayer.append(drawChip(item, st.x, st.top + i * CHIP_STEP, board, ui, near, hooks));
  });
  for (const [id, chips] of layout.marks) {
    const e = vedges.get(id), style = markStyle(chips, board.mode), w = textWidth(style.text_, 9.5, 700) + 14;
    const spot = placeMark(edgeGeometry(e, pos), w, boxes);
    chipLayer.append(drawMark(e, chips, style, w, spot.x, spot.y, ui, near, hooks, edgeEls.get(id)));
  }
  return { root, view, layout };
}

function markTier(chips) {
  return chips.map((c) => c.tier).sort()[0];
}

function markStyle(chips, mode) {
  const live = chips.filter((c) => c.status !== "na");
  if (!live.length) return { ...chipStyle({ status: "na" }, mode), text_: `⇄ ${chips.length}` };
  if (mode === "schema") return { ...chipStyle({ tier: markTier(live) }, mode), text_: `⇄ ${live.length}` };
  const bad = live.filter((c) => c.status === "violated").length;
  return { ...chipStyle({ status: bad ? "violated" : "satisfied" }, mode), text_: `⇄ ${live.length - bad}/${live.length}` };
}

function drawMark(e, chips, style, w, cx, cy, ui, near, hooks, edgeEl) {
  const dim = near && !near.edges.has(e.id);
  const title = chips.map((c) => `${c.timed ? "◔ " : ""}${c.label} [${c.tier}]\n${c.statement}`).join("\n\n");
  const hot = (on) => () => edgeEl?.classList.toggle("hot", on);
  return svg("g", { class: `cg-chip cg-mark${dim ? " dim" : ""}${ui.selected === e.id ? " selected" : ""}`, onmouseenter: hot(true), onmouseleave: hot(false), onclick: (ev) => { ev.stopPropagation(); hooks.pick(e.id); } },
    svg("rect", { x: cx - w / 2 - 2, y: cy - CHIP_H / 2 - 2, width: w + 4, height: CHIP_H + 4, rx: 9.5, fill: "#fff" }),
    svg("rect", { x: cx - w / 2, y: cy - CHIP_H / 2, width: w, height: CHIP_H, rx: 7.5, fill: style.fill, stroke: style.stroke, "stroke-dasharray": style.dash }),
    svg("text", { x: cx, y: cy + 3.3, class: "cg-chip-text", fill: style.text, "font-weight": 700 }, style.text_),
    svg("title", {}, title));
}

function nodeSummary(n, board) {
  const mine = board.chips.filter((c) => (n.kind === "card" ? c.nodes.includes(n.id) : c.home === n.id && c.scope !== "relation") && c.status !== "na");
  if (!mine.length && n.kind !== "card") return null;
  if (board.mode === "schema") return { text_: `${mine.length} check${mine.length === 1 ? "" : "s"}`, fill: "#fff", stroke: "#a8b1be", text: "#3d4a5a" };
  const bad = mine.filter((c) => c.status === "violated").length, ok = mine.filter((c) => c.status === "satisfied").length;
  return { text_: `${ok}/${ok + bad}`, fill: bad ? RED : GREEN[0], stroke: bad ? RED : GREEN[1], text: bad ? "#fff" : GREEN[2] };
}

function drawNode(n, p, board, ui, bad, dim, violated, hooks) {
  const selected = ui.selected === n.id || ui.focus === n.id;
  const study = STUDY_KEYS.has(n.key), facility = FACILITY_KEYS.has(n.key), dashed = n.state === "missing" || n.generated === false;
  const dark = n.kind === "spine" && (study || facility) && n.state !== "missing";
  const fill = n.state === "missing" || n.kind === "card" ? "#fff" : dark ? (study ? "#2f6f9f" : "#2f7d5b") : "#eef1f5";
  const stroke = bad ? RED : n.kind === "card" ? "#c2591b" : dark ? fill : "#a8b1be";
  const badge = nodeSummary(n, board);
  const badgeW = badge ? Math.max(22, textWidth(badge.text_, 9, 700) + 10) : 0;
  const tx = p.x + (n.kind === "card" ? 10 : 6);
  return svg("g", { class: `cg-node${dim ? " dim" : ""}${selected ? " selected" : ""}`, onclick: (ev) => { ev.stopPropagation(); hooks.pick(n.id, true); } },
    svg("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: n.kind === "pill" ? 4 : 6, fill, stroke, "stroke-width": bad || selected ? 2.6 : 1.3, "stroke-dasharray": dashed ? "4 3" : null }),
    n.kind === "card" ? svg("rect", { x: p.x, y: p.y, width: 4, height: p.h, rx: 2, fill: "#c2591b" }) : null,
    svg("text", { x: tx, y: p.y + (n.sub ? p.h / 2 - 2 : p.h / 2 + 4), class: "cg-node-text", fill: dark ? "#fff" : "#1c2430" }, fit(n.label, 10.5, p.w - 16 - (n.sub ? 0 : badgeW + 4), 600)),
    n.sub ? svg("text", { x: tx, y: p.y + p.h / 2 + 10, class: "cg-node-sub", fill: n.state === "missing" ? RED : dark ? "#dbe7f2" : "#5c6877" }, fit(n.sub, 8.5, p.w - 14 - badgeW)) : null,
    badge ? svg("g", {}, svg("rect", { x: p.right - 4 - badgeW, y: p.y + p.h - 17, width: badgeW, height: 13, rx: 6.5, fill: badge.fill, stroke: badge.stroke }),
      svg("text", { x: p.right - 4 - badgeW / 2, y: p.y + p.h - 7.5, class: "cg-badge", fill: badge.text }, badge.text_)) : null,
    svg("title", {}, `${n.label}${n.sub ? `\n${n.sub}` : ""}`));
}

function drawChip(item, x, y, board, ui, near, hooks) {
  const style = chipStyle(item, board.mode), ids = item.chips.map((c) => c.id);
  const selected = ids.includes(ui.selected);
  const lit = ui.linked && ids.some((id) => ui.linked.has(id));
  const dim = near && !(near.chip ? ids.includes(near.chip.id) : item.chips.some((c) => c.nodes.every((n) => near.nodes.has(n)) || near.nodes.has(c.home) || c.edges.some((e) => near.edges.has(e))));
  const title = item.chips.map((c) => `${c.req} [${c.tier} ${c.gate}]\n${c.statement}\n${c.window}`).join("\n\n");
  const target = item.summary && item.chips[0].scope !== "relation" ? () => hooks.pick(item.chips[0].home, true) : () => hooks.chip(ids[0]);
  return svg("g", { class: `cg-chip${dim ? " dim" : ""}${selected ? " selected" : ""}${lit ? " picked" : ""}${style.faded ? " faded" : ""}`, onclick: (ev) => { ev.stopPropagation(); target(); } },
    svg("rect", { x, y, width: item.w, height: CHIP_H, rx: 7.5, fill: style.fill, stroke: style.stroke, "stroke-dasharray": style.dash }),
    svg("text", { x: x + item.w / 2, y: y + 10.8, class: "cg-chip-text", fill: style.text }, item.text),
    svg("title", {}, title));
}

const STATUS = { violated: [RED, "Violated"], satisfied: [GREEN[1], "Satisfied"], na: ["#8795a8", "Not applicable"], schema: ["#4f46e5", ""] };
const SCOPE_TEXT = { record: "on a record", entity: "on an entity", person: "on the person", relation: "on a relation" };
const STATUS_ORDER = ["violated", "satisfied", "schema", "na"];
const REL = {
  governs: ["governs", "governed by"], approves: ["approves", "approved by"], issued_by: ["issued by", "issues"], conducts: ["conducts", "conducted by"],
  lists: ["lists", "listed on"], certifies: ["certifies", "certified by"], ranges_for: ["gives normal ranges for", "normal ranges from"], calibrates: ["calibrates", "calibrated by"],
  inventories: ["inventories", "inventoried by"], requires: ["requires", "required by"], names: ["names", "named by"], issued_for: ["is issued for", "licenses"], signs: ["signs", "signed by"], acknowledges: ["acknowledges", "acknowledged by"], trained_on: ["trained on", "training recorded by"],
  trained: ["has training record", "training record of"], delegated: ["delegated", "delegated to"], holds: ["holds", "held by"], before: ["must precede", "must follow"],
};

const CITATION_KIND = { regulation: ["Regulation", "#1f4e79"], guideline: ["Guideline", "#2f7d5b"], policy: ["Policy", "#7b4fa0"], practice: ["Practice", "#8a6d3b"] };

function citationList(sources) {
  return h("div", { class: "cg-cites" }, (sources ?? []).map((c) => {
    const [word, color] = CITATION_KIND[c.kind] ?? ["Source", "#6b7a8c"];
    return h("a", { class: "cg-cite", href: c.url, target: "_blank", rel: "noreferrer" },
      h("span", { class: "cg-kind", style: `background:${color}` }, word),
      h("span", { class: "cg-cite-text" }, h("strong", {}, c.title), c.locator ? h("span", { class: "small muted" }, ` · ${c.locator}`) : null));
  }), h("p", { class: "small muted" }, "Regulations bind; guidelines are ICH or FDA guidance; policies bind a funder's or sponsor's trials; practice is a published audit finding or convention with no rule behind it."));
}

function kindOf(n, mode) {
  if (n.kind === "card") return [mode === "schema" ? "Role" : "Person", "#c2591b"];
  if (n.kind === "pill") return ["Person record", "#8a6d3b"];
  if (STUDY_KEYS.has(n.key)) return ["Study", "#2f6f9f"];
  if (FACILITY_KEYS.has(n.key)) return ["Facility", "#2f7d5b"];
  return ["Document", "#6b7a8c"];
}

function kindTag(n, mode) {
  const [name, color] = kindOf(n, mode);
  return h("span", { class: "cg-kind", style: `background:${color}` }, name);
}

function nodeButton(n, board, hooks) {
  const [, color] = kindOf(n, board.mode);
  return h("button", { type: "button", class: "cg-node-chip", onclick: () => hooks.pickNode(n.id) }, h("span", { class: "cg-dot", style: `background:${color}` }), n.label);
}

function statusTag(status) {
  if (status === "schema") return null;
  const [color, word] = STATUS[status] ?? STATUS.na;
  return h("span", { class: "cg-status", style: `color:${color};border-color:${color}` }, word);
}

function tierTag(tier) {
  return tierBadge(tier, `${tier} · ${TIER_INFO[tier].name}`);
}

function requirementCard(c, hooks, board, here) {
  const home = board.nodes.find((n) => n.id === c.home);
  const [color] = STATUS[c.status] ?? STATUS.na;
  return h("button", { type: "button", class: "cg-req", style: `border-left-color:${color}`, onclick: () => hooks.chip(c.id) },
    h("div", { class: "cg-req-head" }, tierTag(c.tier), statusTag(c.status), c.scope === "relation" ? h("span", { class: "cg-mini" }, "⇄ relation") : null, h("span", { class: "cg-mini" }, SCOPE_TEXT[c.scope])),
    h("div", { class: "cg-req-title" }, c.statement),
    here && c.home !== here && !c.edges.includes(here) && home ? h("div", { class: "cg-req-home" }, c.scope === "relation" ? `on the ${home.label} edge` : `shown on ${home.label}`) : null,
    h("div", { class: "cg-req-meta" }, [c.window, c.gate === "monitor" ? "monitored after activation" : "must hold at activation"].filter(Boolean).join(" · ")),
    (c.findings ?? []).map((f) => h("div", { class: "cg-req-finding" }, f.message)));
}

function grouped(chips, hooks, board, here) {
  return STATUS_ORDER.map((status) => {
    const some = chips.filter((c) => c.status === status);
    return some.length ? h("div", { class: "cg-group" }, status === "schema" ? null : h("div", { class: "cg-group-head" }, `${(STATUS[status] ?? STATUS.na)[1]} (${some.length})`), some.map((c) => requirementCard(c, hooks, board, here))) : null;
  });
}

function tally(chips) {
  if (chips.every((c) => c.status === "schema")) return null;
  return h("div", { class: "cg-tally" }, STATUS_ORDER.map((status) => {
    const n = chips.filter((c) => c.status === status).length;
    const [color, word] = STATUS[status];
    return n ? h("span", { class: "cg-tally-item", style: `color:${color}` }, h("strong", {}, n), ` ${word.split(",")[0].toLowerCase()}`) : null;
  }));
}

function humanKey(key) {
  return key.replace(/_/g, " ");
}

function chipDetail(chip, board, nodes, hooks) {
  const rows = [["Window", chip.window], ["Gate", chip.gate === "monitor" ? "Monitor: a dated warning, apart from activation blockers" : "Activation: must hold by the planned activation date"], ["Applies when", chip.condition], ["Under an IND only", chip.ind_only ? "yes" : null], ["Evidence", chip.documents.join(", ")]].filter(([, v]) => v);
  const code = chip.checks.flatMap((check) => board.rules?.[check] ?? []);
  return [
    h("div", { class: "cg-head" }, h("span", { class: "cg-kind", style: "background:#7b4fa0" }, "Requirement"), tierTag(chip.tier), statusTag(chip.status)),
    h("h3", { class: "cg-title" }, chip.statement),
    h("div", { class: "mono small muted" }, chip.req),
    h("dl", { class: "cg-attrs" }, rows.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
    chip.findings?.length ? section("What the binder shows", chip.findings.map((f) => h("div", { class: "cg-finding" }, h("div", {}, f.message), f.documents.length ? h("div", { class: "small muted" }, `Evidence: ${f.documents.join(", ")}`) : null))) : null,
    section("Constrains", h("div", { class: "cg-chips" }, chip.nodes.filter((id) => nodes.has(id)).map((id) => nodeButton(nodes.get(id), board, hooks)))),
    code.length ? section("Rule", code.map((text) => h("pre", { class: "cg-code" }, highlight(text)))) : null,
    section("Sources", citationList(chip.source)),
  ];
}

function edgeDetail(e, board, nodes, hooks) {
  const [src, dst] = [nodes.get(e.src), nodes.get(e.dst)];
  const mine = board.chips.filter((c) => c.edges.includes(e.id) && c.scope === "relation");
  const [fwd] = REL[e.rel] ?? [humanKey(e.rel)];
  return [
    h("div", { class: "cg-head" }, h("span", { class: "cg-kind", style: "background:#5c6877" }, "Relation"), e.absent ? h("span", { class: "cg-status", style: `color:${RED};border-color:${RED}` }, "Missing") : null),
    h("h3", { class: "cg-title" }, `${src.label} ${fwd} ${dst.label}`),
    h("div", { class: "cg-chips" }, nodeButton(src, board, hooks), nodeButton(dst, board, hooks)),
    mine.length ? tally(mine) : null,
    section(`Checks on this relation (${mine.length})`, mine.length ? grouped(mine, hooks, board, e.id) : h("p", { class: "small muted" }, "No check compares these two yet.")),
    e.paths?.length ? section("Documents", h("ul", { class: "cg-docs" }, e.paths.map((p) => h("li", { class: "mono small", title: p }, p.split("/").pop())))) : null,
  ];
}

function nodeDetail(n, board, nodes, hooks) {
  const mine = board.chips.filter((c) => (n.kind === "card" ? c.nodes.includes(n.id) : c.home === n.id || c.fallback === n.id || c.nodes.includes(n.id)));
  const attrs = Object.entries(n.attrs ?? {}).filter(([k, v]) => v !== null && v !== "" && typeof v !== "object" && k !== "path");
  const links = board.edges.filter((e) => (e.src === n.id || e.dst === n.id) && nodes.has(e.src === n.id ? e.dst : e.src));
  const verbs = new Map();
  for (const e of links) {
    const out = e.src === n.id, [fwd, back] = REL[e.rel] ?? [humanKey(e.rel), `${humanKey(e.rel)} by`];
    const verb = `${out ? fwd : back}${e.absent ? " (missing)" : ""}`;
    if (!verbs.has(verb)) verbs.set(verb, []);
    verbs.get(verb).push(nodes.get(out ? e.dst : e.src));
  }
  const state = n.state === "missing" ? h("span", { class: "cg-status", style: `color:${RED};border-color:${RED}` }, "Missing") : n.generated === false ? h("span", { class: "badge badge-outline" }, "Not in the generated binders") : null;
  return [
    h("div", { class: "cg-head" }, kindTag(n, board.mode), state),
    h("h3", { class: "cg-title" }, n.label),
    n.sub ? h("p", { class: "small muted" }, n.sub) : null, n.note ? h("p", { class: "small muted" }, n.note) : null,
    mine.length ? tally(mine) : null,
    verbs.size ? section("Relations", h("div", { class: "cg-rels" }, [...verbs].map(([verb, others]) => h("div", { class: "cg-rel" }, h("span", { class: "cg-rel-verb" }, verb), h("div", { class: "cg-chips" }, others.map((o) => nodeButton(o, board, hooks))))))) : null,
    section(`Requirements (${mine.length})`, mine.length ? grouped(mine, hooks, board, n.id) : h("p", { class: "small muted" }, "None attach here.")),
    n.paths?.length ? section("Documents", h("ul", { class: "cg-docs" }, n.paths.map((p) => h("li", { class: "mono small", title: p }, p.split("/").pop())))) : null,
    attrs.length ? h("details", { class: "cg-more" }, h("summary", {}, "Extracted fields"), h("dl", { class: "cg-attrs" }, attrs.flatMap(([k, v]) => [h("dt", {}, humanKey(k)), h("dd", { class: "mono small" }, String(v))]))) : null,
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
      labelOn ? svg("text", { x: cx > W - 240 ? cx - 9 : cx + 9, y: cy - 6, class: "tl-label", "text-anchor": cx > W - 240 ? "end" : "start", fill: color }, e.label) : null);
  });
  const rule = (iso, color, label, anchor) => [svg("line", { x1: x(iso), x2: x(iso), y1: top - 6, y2: height - 16, stroke: color, "stroke-width": 1.6 }), svg("text", { x: x(iso), y: height - 4, class: "tl-axis", "text-anchor": anchor, fill: color }, `${label} ${iso}`)];
  return svg("svg", { viewBox: `0 0 ${W} ${height + 4}`, class: "tl-svg", role: "img", "aria-label": "Timeline of dated events and periods" },
    svg("rect", { x: x(ctx.activation), y: top - 6, width: Math.max(0, x(ctx.warning) - x(ctx.activation)), height: LANES.length * laneH + 6, fill: "#fff3d9" }),
    LANES.map((name, i) => [svg("rect", { x: left, y: top + i * laneH, width: W - left - right, height: laneH, fill: i % 2 ? "#f6f8fa" : "#fff" }), svg("text", { x: 6, y: top + i * laneH + 15, class: "tl-lane" }, name)]),
    ticks.map((t) => [svg("line", { x1: x(t), x2: x(t), y1: top, y2: top + LANES.length * laneH, stroke: "#e3e7ec" }), svg("text", { x: x(t), y: top + LANES.length * laneH + 11, class: "tl-axis", "text-anchor": "middle", fill: "#8795a8" }, t.slice(0, 7))]),
    rule(ctx.as_of, "#6b7a8c", "audit", "end"), rule(ctx.activation, "#1f4e79", "activation", "start"), bars, dots);
}

function timelineKey() {
  const mark = (shape, color) => svg("svg", { width: 14, height: 12, viewBox: "0 0 14 12", "aria-hidden": "true" },
    shape === "dot" ? svg("circle", { cx: 7, cy: 6, r: 4.5, fill: color }) : shape === "diamond" ? svg("path", { d: "M7,0.5 L12.5,6 L7,11.5 L1.5,6 z", fill: color })
      : shape === "bar" ? svg("line", { x1: 1, x2: 13, y1: 6, y2: 6, stroke: color, "stroke-width": 4, "stroke-linecap": "round", opacity: 0.4 }) : svg("rect", { x: 1, y: 1, width: 12, height: 10, fill: "#fff3d9" }));
  const item = (shape, color, text) => h("span", { class: "tl-key-item" }, mark(shape, color), text);
  return h("div", { class: "tl-key small muted" },
    item("dot", "#6b7a8c", "dated event"), item("diamond", "#6b7a8c", "expiry or due date"), item("bar", "#6b7a8c", "valid period"),
    item("dot", RED, "problem"), item("dot", "#c98a00", "expires in the warning window"), item("band", null, "warning window after activation"));
}

function section(title, body) {
  return h("section", {}, h("h4", {}, title), body);
}

function toggle(label, on, change) {
  return h("label", { class: "og-toggle" }, h("input", { type: "checkbox", checked: on, onchange: (ev) => change(ev.target.checked) }), label);
}

function legend(mode) {
  const sample = (text, s) => h("span", { class: "cg-key", style: `background:${s.fill};border-color:${s.stroke};color:${s.text};${s.dash ? "border-style:dashed" : ""}` }, text);
  const parts = mode === "schema" ? Object.entries(TIER_INFO).map(([t, info]) => sample(`${t} ${info.name}`, chipStyle({ tier: t }, "schema"))) : [sample("violated", chipStyle({ status: "violated" }, "binder")), sample("satisfied", chipStyle({ status: "satisfied" }, "binder"))];
  const kinds = [["Role or person", "#fff", "#c2591b"], ["Study entity", "#2f6f9f", "#2f6f9f"], ["Facility", "#2f7d5b", "#2f7d5b"], ["Document", "#eef1f5", "#a8b1be"]];
  return h("div", { class: "cg-legends" },
    h("span", { class: "cg-legend" }, h("span", { class: "cg-legend-title" }, "Nodes"), kinds.map(([name, fill, stroke]) => h("span", { class: "cg-node-key" }, h("span", { class: "cg-node-swatch", style: `background:${fill};border-color:${stroke}` }), name))),
    h("span", { class: "cg-legend" }, h("span", { class: "cg-legend-title" }, mode === "schema" ? "Checks by tier" : "Checks"), ...parts, sample("not applicable", chipStyle({ status: "na" }, mode)), h("span", { class: "cg-key-note" }, mode === "schema" ? "⇄ N: checks on an edge · ◔ time window" : "N/M: checks met out of those that apply, red when any fails · ◔ time window")));
}

const CODE_TOKEN = /("(?:[^"\\]|\\.)*")|(\?[A-Za-z_]\w*)|\b(violation|not|evidence|message|true|false)\b|([A-Za-z_][\w.]*)(?=\()|([A-Za-z_]\w*)(?=:\s)|(:-)/g;

function highlight(text) {
  const out = [];
  let last = 0;
  for (const m of text.matchAll(CODE_TOKEN)) {
    out.push(text.slice(last, m.index));
    const kind = ["str", "var", "kw", "fn", "key", "kw"][m.slice(1).findIndex((g) => g !== undefined)];
    out.push(h("span", { class: `tok-${kind}` }, m[0]));
    last = m.index + m[0].length;
  }
  out.push(text.slice(last));
  return out;
}

function codeView(board) {
  const violated = new Set(board.chips.filter((c) => c.status === "violated").flatMap((c) => c.checks));
  const tiers = new Map(board.chips.flatMap((c) => c.checks.map((check) => [check, c.tier])));
  const rules = Object.entries(board.rules ?? {}).sort(([a], [b]) => (violated.has(b) - violated.has(a)) || a.localeCompare(b));
  const records = board.records ?? [];
  const lists = h("div", { class: "cg-codeview-body" });
  const render = (q) => {
    const hit = (text) => !q || text.toLowerCase().includes(q);
    const shownRules = rules.filter(([check, texts]) => hit(check) || texts.some(hit));
    const shownRecords = records.filter(hit);
    lists.replaceChildren(
      h("p", { class: "small muted" }, `${shownRules.length} rules. A violation is derived when every clause matches the records and no not { } block does. ?name is a variable shared across clauses.`),
      h("div", { class: "cg-rule-grid" }, shownRules.map(([check, texts]) => h("article", { class: `cg-rule${violated.has(check) ? " bad" : ""}` },
        h("header", { class: "cg-rule-head" }, h("span", { class: "mono cg-rule-id" }, check),
          tiers.has(check) ? tierBadge(tiers.get(check), TIER_INFO[tiers.get(check)].name) : null,
          board.mode === "binder" ? statusTag(violated.has(check) ? "violated" : "satisfied") : null),
        texts.map((text) => h("pre", { class: "cg-code" }, highlight(text.replace(/^violation [\w.]+/, "violation"))))))),
      board.mode === "binder" ? h("details", { class: "cg-records-fold" }, h("summary", {}, `Records (${shownRecords.length}): the flat facts projected from this binder's documents, which the rules run over`),
        h("div", { class: "cg-code cg-records" }, shownRecords.map((r) => h("div", { class: "cg-record" }, highlight(r))))) : "");
  };
  render("");
  return h("div", { class: "cg-codeview" },
    h("input", { type: "search", class: "cg-search", placeholder: "Filter rules and records, e.g. delegate or 1572", oninput: (ev) => render(ev.target.value.trim().toLowerCase()) }),
    lists);
}

const DEFAULT_ZOOM = 1.15;

function zoomer(canvas, ui) {
  let current = null, suppress = false;
  const apply = () => current?.view.setAttribute("transform", `translate(${ui.view.x},${ui.view.y}) scale(${ui.view.k})`);
  const zoomAt = (factor, cx, cy) => {
    const v = ui.view, k = Math.min(3, Math.max(0.3, v.k * factor));
    v.x = cx - (cx - v.x) * (k / v.k); v.y = cy - (cy - v.y) * (k / v.k); v.k = k;
    apply();
  };
  const fit = () => {
    const { width, height } = current.layout, cw = canvas.clientWidth, ch = canvas.clientHeight;
    const k = Math.min(cw / width, ch / height, 1.2);
    ui.view = { k, x: (cw - width * k) / 2, y: 8 };
    apply();
  };
  const reveal = (id) => {
    const p = current?.layout.pos.get(id);
    if (!p) return;
    const { k } = ui.view, cx = ui.view.x + (p.x + p.w / 2) * k, cy = ui.view.y + p.cy * k;
    if (cx < 0 || cx > canvas.clientWidth - 420 || cy < 0 || cy > canvas.clientHeight) {
      ui.view = { k, x: (canvas.clientWidth - 420) / 2 - (p.x + p.w / 2) * k, y: Math.min(8, canvas.clientHeight / 2 - p.cy * k) };
      apply();
    }
    const scroller = canvas.closest(".page") ?? document.scrollingElement;
    const top = canvas.getBoundingClientRect().top - scroller.getBoundingClientRect().top + scroller.scrollTop + ui.view.y + p.cy * k;
    scroller.scrollTo({ top: top - scroller.clientHeight / 2, behavior: "smooth" });
  };
  canvas.addEventListener("wheel", (ev) => {
    if (!ev.ctrlKey && !ev.metaKey) return;
    ev.preventDefault();
    const r = canvas.getBoundingClientRect();
    zoomAt(Math.exp(-ev.deltaY * (ev.deltaMode ? 0.05 : 0.0015)), ev.clientX - r.left, ev.clientY - r.top);
  }, { passive: false });
  canvas.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0 || ev.target.closest(".cg-zoombar")) return;
    const start = { x: ev.clientX, y: ev.clientY, vx: ui.view.x, vy: ui.view.y };
    let moved = false;
    const move = (e) => {
      const dx = e.clientX - start.x, dy = e.clientY - start.y;
      if (!moved && Math.hypot(dx, dy) < 4) return;
      moved = true;
      canvas.classList.add("panning");
      ui.view.x = start.vx + dx; ui.view.y = start.vy + dy;
      apply();
    };
    const up = () => {
      suppress = moved;
      canvas.classList.remove("panning");
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
  canvas.addEventListener("click", (ev) => { if (suppress) { ev.stopPropagation(); suppress = false; } }, true);
  const button = (label, title, act) => h("button", { type: "button", class: "cg-zoombtn", title, onclick: (ev) => { ev.stopPropagation(); act(); } }, label);
  const center = () => [canvas.clientWidth / 2, canvas.clientHeight / 2];
  const bar = h("div", { class: "cg-zoombar cg-float", title: "Drag to pan · Ctrl + scroll to zoom" },
    button("−", "Zoom out", () => zoomAt(0.8, ...center())), button("+", "Zoom in", () => zoomAt(1.25, ...center())),
    button("Fit", "Fit the whole graph", fit), button("Reset", "Default size", () => { ui.view = { k: DEFAULT_ZOOM, x: 8, y: 4 }; apply(); }));
  return {
    mount(drawn) {
      current = drawn;
      canvas.replaceChildren(drawn.root);
      if (!ui.view) {
        ui.view = { k: 1, x: 0, y: 0 };
        requestAnimationFrame(() => {
          const width = canvas.clientWidth;
          if (width <= 0) return;
          const k = Math.max(DEFAULT_ZOOM, Math.min(width / drawn.layout.width, 1.6));
          ui.view = { k, x: Math.max(8, (width - drawn.layout.width * k) / 2), y: 4 };
          apply();
        });
      }
      apply();
    },
    reveal,
    bar,
  };
}

function boardView(board, ui, options = {}) {
  const canvas = h("div", { class: "cg-zoom" }), panel = h("aside", { class: "cg-panel hidden" }), strip = h("div", { class: "tl-wrap" });
  const stage = h("div", { class: "cg-stage" }, canvas, panel), code = h("div", { class: "hidden" }, codeView(board));
  const nodes = new Map(board.nodes.map((n) => [n.id, n])), chips = new Map(board.chips.map((c) => [c.id, c])), edges = new Map(board.edges.map((e) => [e.id, e]));
  const zoom = zoomer(canvas, ui);
  const hooks = {
    clear: () => { ui.selected = ui.focus = ui.pick = null; draw(); },
    pick: (id, focus = false) => { ui.pick = null; ui.selected = ui.selected === id ? null : id; ui.focus = focus && ui.selected ? id : null; draw(); },
    chip: (id) => { ui.pick = ui.focus = null; ui.selected = ui.selected === id ? null : id; draw(); },
    pickNode: (id) => { if (nodes.has(id)) { ui.pick = null; ui.selected = ui.focus = id; draw(); zoom.reveal(id); } },
    pickEvent: (e) => {
      const bad = e.bad && board.chips.find((c) => c.status === "violated" && c.events.kinds.includes(e.kind) && c.events.nodes.includes(e.node));
      if (bad) { ui.pick = ui.focus = null; ui.selected = bad.id; draw(); zoom.reveal(bad.home); return; }
      ui.pick = { kind: e.kind, node: e.node };
      ui.selected = ui.focus = nodes.has(e.node) ? e.node : null;
      ui.linked = new Set(board.chips.filter((c) => c.events.kinds.includes(e.kind) && c.events.nodes.includes(e.node)).map((c) => c.id));
      draw();
    },
  };
  function draw() {
    if (!ui.pick) ui.linked = null;
    options.sync?.();
    zoom.mount(drawBoard(board, ui, hooks));
    if (board.mode === "binder") strip.replaceChildren(timelineStrip(board, ui, hooks), timelineKey());
    const chip = ui.selected && chips.get(ui.selected), edge = !chip && edges.get(ui.selected), node = !chip && !edge && nodes.get(ui.focus ?? ui.selected);
    panel.classList.toggle("hidden", !chip && !edge && !node);
    panel.replaceChildren(h("button", { type: "button", class: "cg-close", onclick: hooks.clear, "aria-label": "Close" }, "×"), ...(chip ? chipDetail(chip, board, nodes, hooks) : edge ? edgeDetail(edge, board, nodes, hooks) : node ? nodeDetail(node, board, nodes, hooks) : []).filter(Boolean));
  }
  const names = [...new Set([...board.nodes.filter((n) => n.kind !== "pill").map((n) => n.label), ...board.chips.map((c) => c.req)])];
  const search = h("input", { type: "search", list: `cg-names-${board.mode}`, placeholder: "Search the graph", class: "cg-search", onchange: (ev) => {
    const q = ev.target.value.trim().toLowerCase();
    const chip = board.chips.find((c) => c.req === q && c.status === "violated") ?? board.chips.find((c) => c.req === q);
    const node = board.nodes.find((n) => n.label.toLowerCase() === q) ?? board.nodes.find((n) => n.kind !== "pill" && n.label.toLowerCase().includes(q));
    if (chip) { ui.selected = null; hooks.chip(chip.id); zoom.reveal(chip.home); } else if (node) hooks.pickNode(node.id);
  } });
  const refresh = (key) => (on) => { ui[key] = on; draw(); };
  const tabs = h("div", { class: "segmented" }, ["Graph", "Rules as code"].map((name) => h("button", { type: "button", class: name === "Graph" ? "active" : "", onclick: (ev) => {
    tabs.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b === ev.currentTarget));
    graphOnly.forEach((el) => el.classList.toggle("hidden", name !== "Graph"));
    code.classList.toggle("hidden", name !== "Rules as code");
  } }, name)));
  const filters = h("div", { class: "cg-filters" },
    search, h("datalist", { id: `cg-names-${board.mode}` }, names.map((n) => h("option", { value: n }))),
    h("button", { type: "button", class: "cg-zoombtn", onclick: hooks.clear }, "Clear focus"),
    board.mode === "binder" ? [toggle("Violations only", ui.violationsOnly, refresh("violationsOnly")), toggle("Passing checks", ui.expand, refresh("expand"))] : null);
  stage.append(zoom.bar);
  const key = legend(board.mode);
  const graphOnly = [key, strip, filters, stage];
  const host = h("div", { class: "og cg-board" }, h("div", { class: "og-controls cg-topline" }, tabs, key), board.mode === "binder" ? strip : null, filters, stage, code);
  draw();
  host.hooks = hooks;
  host.zoom = zoom;
  return host;
}

const defaultUi = () => ({ violationsOnly: false, expand: false, focus: null, selected: null, pick: null, linked: null, view: null });

function schemaView(profile) {
  return h("div", {}, boardView(profile.board, defaultUi()));
}

function field(label, control) {
  return h("label", { class: "cg-field" }, h("span", { class: "cg-field-label" }, label), control);
}

const CATEGORY_NAMES = {
  cv: "CVs", delegation: "Delegation", deviation: "Deviations", document: "Documents", equipment: "Equipment", financial_disclosure: "Financial disclosure",
  form1572: "Form 1572", ib: "Investigator's brochure", identity: "Identity", ip: "Investigational product", ip_label: "IP label", irb: "IRB",
  lab: "Laboratories", license: "Licenses", pi: "Principal investigator", training: "Training", consent: "Consent", protocol: "Protocol",
  advertisement: "Advertisements", agreement: "Agreements", blinding: "Blinding",
};

window.CATEGORY_NAMES = CATEGORY_NAMES;

function binderPage(binders, runs, route, navigate) {
  const options = binders.slice().sort((a, b) => a.split.localeCompare(b.split) || a.id.localeCompare(b.id));
  const chosen = options.find((b) => b.id === (route.binder ?? "d11")) ?? options[0];
  const extracted = runs.flatMap((run) => run.models.filter((m) => (m.agent_version || m.name.includes("oracle")) && m.cases.some((c) => c.id === chosen.id && c.has_graph !== false))
    .map((m) => ({ id: `run:${run.id}:${m.name}`, label: `${m.agent_version ? `Oracle ${m.agent_version}` : m.name} · ${run.id}`, name: m.agent_version ? `Oracle ${m.agent_version}` : m.name, production: Boolean(m.production) })));
  const sources = [["truth", "Generator truth"], ...extracted.map((e) => [e.id, e.label])];
  const preferred = extracted.find((e) => e.production)?.id ?? "truth";
  const source = sources.some(([id]) => id === route.source) ? route.source : preferred;
  const made = extracted.find((e) => e.id === source);
  const ui = { ...defaultUi(), focus: route.focus || null, selected: route.focus || null };
  const truthNote = h("p", { class: "cg-scenario muted cg-truth-note", hidden: true },
    "Generator truth: records of held-out types have no typed facts here. They are untyped Other documents, so checks that read them show as not applicable or satisfied. Switch to what Oracle extracted to see those checks fire.");
  const body = h("div", {}), facts = h("div", { class: "cg-facts" });
  const url = source === "truth" ? `/api/data/${chosen.split}/${chosen.id}/concepts` : (() => { const [, run, ...model] = source.split(":"); return `/api/runs/${encodeURIComponent(run)}/models/${encodeURIComponent(model.join(":"))}/binders/${encodeURIComponent(chosen.id)}/concepts`; })();
  const sync = () => history.replaceState(null, "", `#/ontology/binder/${encodeURIComponent(chosen.id)}/${encodeURIComponent(source)}/${ui.focus?.startsWith("person:") ? encodeURIComponent(ui.focus) : ""}`);
  const issues = h("section", { class: "cg-issues" });
  const matchChip = (board, e) => {
    const bad = board.chips.filter((c) => c.status === "violated" && c.checks.includes(e.check));
    return bad.find((c) => c.nodes.includes(e.subject_id) || c.concerns.includes(e.subject_id)) ?? bad[0];
  };
  const drawIssues = (board, host) => {
    const key = chosen.expected;
    if (!key.length) return issues.replaceChildren(h("span", { class: "cg-issues-label" }, "Answer key · clean"),
      h("span", { class: "muted small" }, "A correct audit reports nothing, so every check that applies should pass."));
    const rows = key.map((e) => [e, matchChip(board, e)]);
    const pill = ([e, chip]) => h("button", { type: "button", class: "cg-issue", disabled: !chip, title: chip ? `${e.subject}. Click to find it on the graph.` : "This issue has no check on the graph",
      onclick: () => { ui.selected = null; host.hooks.chip(chip.id); host.zoom.reveal(chip.home); } }, tierBadge(e.tier), h("span", { class: "cg-issue-title" }, e.title));
    const groups = new Map();
    for (const row of rows) {
      const category = row[0].check.split(".")[0];
      if (!groups.has(category)) groups.set(category, []);
      groups.get(category).push(row);
    }
    const worst = (items) => Math.min(...items.map(([e]) => TIERS.indexOf(e.tier)));
    const ordered = [...groups].sort(([, x], [, y]) => worst(x) - worst(y) || y.length - x.length);
    const tiers = TIERS.map((t) => [t, key.filter((e) => e.tier === t).length]).filter(([, count]) => count);
    const off = rows.filter(([, chip]) => !chip).length;
    issues.replaceChildren(h("details", { class: "cg-issues-box" },
      h("summary", {}, h("span", { class: "cg-issues-label" }, `Answer key · ${key.length} issue${key.length === 1 ? "" : "s"}`), h("span", { class: "muted small" }, "Counts by tier and category")),
      h("div", { class: "cg-issues-summary" },
        tiers.map(([t, count]) => h("span", { class: "cg-issues-tier", title: TIER_INFO[t].note }, tierBadge(t), `${count} ${TIER_INFO[t].name.toLowerCase()}`)),
        off ? h("span", { class: "muted small" }, `${off} with no check on the graph`) : null),
      h("div", { class: "cg-issue-groups" }, ordered.map(([category, items]) => h("details", { class: "cg-issue-group" },
        h("summary", {}, h("span", { class: "cg-issue-group-name" }, CATEGORY_NAMES[category] ?? humanize(category)), h("span", { class: "count" }, items.length),
          h("span", { class: "cg-issue-group-dots" }, TIERS.filter((t) => items.some(([e]) => e.tier === t)).map((t) => h("span", { class: `dot dot-${t}`, title: t })))),
        h("div", { class: "cg-issues-list" }, items.map(pill)))))));
  };
  const show = (graph) => {
    const bad = new Set(graph.board.chips.filter((c) => c.status === "violated").flatMap((c) => c.findings.map((f) => `${f.check} ${f.message}`))).size;
    facts.replaceChildren(h("span", {}, "Audit ", h("strong", {}, graph.context.as_of)), h("span", {}, "Activation ", h("strong", {}, graph.context.activation)),
      h("span", { class: bad ? "cg-fact-bad" : null }, h("strong", {}, String(bad)), ` failed check${bad === 1 ? "" : "s"}`));
    const host = boardView(graph.board, ui, { sync });
    drawIssues(graph.board, host);
    body.replaceChildren(host);
  };
  fetchJson(url).then((result) => {
    if (result.extracted) {
      const side = made ? "extracted" : "truth";
      truthNote.hidden = side !== "truth";
      show(result[side] ?? result.extracted);
    } else {
      truthNote.hidden = false;
      show(result);
    }
  }).catch((error) => body.replaceChildren(h("p", { class: "muted" }, `No concept graph for this case: ${error.message}`)));
  const go = (patch) => navigate({ binder: chosen.id, source, focus: null, ...patch });
  const binderSelect = selectMenu({ label: "Binder", value: chosen.id, className: "cg-binder-select", onChange: (value) => go({ binder: value, source: "" }),
    options: options.map((b) => ({ value: b.id, label: `${b.id} · ${b.title}`, badge: b.split === "holdout" ? "holdout" : null })) });
  const run = made ?? extracted.find((e) => e.production) ?? extracted[0];
  const factsFrom = extracted.length
    ? h("div", { class: "cg-facts-from" },
      h("span", { class: "cg-field-label" }, "Facts from:"),
      h("div", { class: "segmented", role: "group", "aria-label": "Facts from" },
        [[run.id, `${run.name} extraction`, `The documents ${run.name} read from the PDFs, with every check run on them.`, Boolean(made)],
          ["truth", "Answer-key documents", "The generator's own facts for this binder, before any extraction. Held-out record types have no typed facts here.", !made]].map(([id, label, tip, on]) =>
          h("button", { type: "button", class: on ? "active" : "", title: tip, "aria-pressed": String(on), onclick: () => { if (!on) go({ source: id }); } }, label))),
      extracted.length > 1 ? field("Run", selectMenu({ label: "Run", value: run.id, className: "cg-source", onChange: (value) => go({ source: value }),
        options: extracted.map((e) => ({ value: e.id, label: e.label })) })) : h("span", { class: "muted small" }, run.label.split(" · ").slice(1).join(" · ")))
    : h("div", { class: "cg-facts-from" }, h("span", { class: "cg-field-label" }, "Facts from:"), h("span", {}, "Answer-key documents"),
      h("span", { class: "muted small" }, "No run has extracted this binder yet."));
  return h("div", { class: "cg-binder" },
    h("section", { class: "card cg-select" },
      h("div", { class: "cg-select-row" }, binderSelect, factsFrom,
        h("a", { href: `#/binders/${encodeURIComponent(chosen.id)}`, class: "btn btn-primary cg-open" }, "Open binder →")),
      chosen.blurb ? h("p", { class: "cg-scenario muted" }, chosen.blurb) : null,
      facts,
      truthNote,
      issues),
    body);
}

  window.schemaView = schemaView;
  window.binderPage = binderPage;
})();

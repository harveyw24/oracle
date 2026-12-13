// Agent version trendlines and the cost-versus-accuracy scatter on the runs page. Data: /api/trends.

const SVG_NS = "http://www.w3.org/2000/svg";
const TREND_METRICS = [
  { key: "f1", label: "F1", format: (v) => v.toFixed(2), domain: [0, 1] },
  { key: "recall", label: "Recall", format: (v) => `${Math.round(v * 100)}%`, domain: [0, 1] },
  { key: "false_positives_per_binder", label: "False positives per binder", format: (v) => v.toFixed(1) },
  { key: "top_blocker_first", label: "Top blocker first", format: (v) => `${Math.round(v * 100)}%`, domain: [0, 1] },
  { key: "usd_per_binder", label: "Auditor $ per binder", format: (v) => `$${v.toFixed(3)}` },
];
const KIND_LABEL = { agent: "Our agent", native: "Native CLI baseline", plugin: "CLI + plugin" };

function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) if (value != null) el.setAttribute(key, value);
  el.append(...children.flat().filter((c) => c != null));
  return el;
}

function cohortKey(point) {
  return `${point.split}|${point.cohort.join(",")}`;
}

function cohortLabel(points) {
  const ids = points[0].cohort;
  const shown = ids.length > 4 ? `${ids.slice(0, 3).join(", ")} … ${ids.at(-1)}` : ids.join(", ");
  return `${points[0].split}: ${shown} (${ids.length} binders)`;
}

function cohorts(points) {
  const groups = new Map();
  for (const point of points) {
    const key = cohortKey(point);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(point);
  }
  return [...groups.entries()]
    .filter(([, rows]) => rows.some((p) => p.kind === "agent"))
    .map(([key, rows]) => ({ key, rows, label: cohortLabel(rows), versions: new Set(rows.filter((p) => p.version).map((p) => p.version)).size }))
    .sort((a, b) => b.versions - a.versions || b.rows[0].binders - a.rows[0].binders);
}

function mean(values) {
  const present = values.filter((v) => v != null);
  return present.length ? present.reduce((a, b) => a + b, 0) / present.length : null;
}

function byVersion(points, versions) {
  return versions.map((version) => {
    const rows = points.filter((p) => p.kind === "agent" && p.version === version);
    if (!rows.length) return null;
    const row = { version, runs: rows.map((p) => p.run), trials: rows.length };
    for (const metric of TREND_METRICS) row[metric.key] = mean(rows.map((p) => p[metric.key]));
    return row;
  }).filter(Boolean);
}

function niceCeiling(value) {
  const magnitude = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 2.5, 5, 10].map((step) => step * magnitude).find((candidate) => candidate >= value);
}

function tooltip() {
  return h("div", { class: "viz-tooltip", role: "status", hidden: true });
}

function showTip(tip, event, lines) {
  tip.replaceChildren(...lines.map((line, i) => h(i ? "div" : "strong", {}, line)));
  tip.hidden = false;
  const box = tip.parentElement.getBoundingClientRect();
  tip.style.left = `${Math.min(event.clientX - box.left + 12, box.width - 220)}px`;
  tip.style.top = `${event.clientY - box.top + 12}px`;
}

function trendPanel(metric, rows, tip) {
  const width = 210, height = 136, left = 44, right = 22, top = 24, bottom = 28, inset = 18;
  const values = rows.map((r) => r[metric.key]).filter((v) => v != null);
  const [low, high] = metric.domain ?? [0, niceCeiling(Math.max(...values, 0.0001) * 1.1)];
  const span = width - left - right - 2 * inset;
  const x = (i) => left + inset + (rows.length === 1 ? span / 2 : i * span / (rows.length - 1));
  const y = (v) => top + (1 - (v - low) / (high - low)) * (height - top - bottom);
  const series = rows.map((r, i) => [i, r[metric.key]]).filter(([, v]) => v != null);
  const path = series.map(([i, v], n) => `${n ? "L" : "M"}${x(i)},${y(v)}`).join(" ");
  return h("figure", { class: "trend-panel" },
    h("figcaption", {}, metric.label),
    svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": `${metric.label} by agent version` },
      [low, (low + high) / 2, high].map((tick) => svg("g", {},
        svg("line", { x1: left, x2: width - right, y1: y(tick), y2: y(tick), class: "viz-grid" }),
        svg("text", { x: left - 6, y: y(tick) + 3, class: "viz-axis", "text-anchor": "end" }, metric.format(tick)),
      )),
      rows.map((r, i) => svg("text", { x: x(i), y: height - 8, class: "viz-axis", "text-anchor": "middle" }, r.version)),
      svg("path", { d: path, class: "trend-line" }),
      series.map(([i, v]) => svg("g", {},
        svg("circle", { cx: x(i), cy: y(v), r: 4.5, class: "trend-dot" }),
        svg("text", { x: x(i), y: y(v) - 9, class: "viz-value", "text-anchor": "middle" }, metric.format(v)),
        svg("circle", { cx: x(i), cy: y(v), r: 14, class: "viz-hit" }),
      )),
    ),
  );
}

function bindTrendHover(panel, rows, metric, tip) {
  panel.querySelectorAll(".viz-hit").forEach((hit, n) => {
    const row = rows.filter((r) => r[metric.key] != null)[n];
    hit.addEventListener("mousemove", (event) => showTip(tip, event, [
      `agent ${row.version}`, `${metric.label}: ${metric.format(row[metric.key])}`,
      `${row.trials} run${row.trials > 1 ? "s" : ""}: ${row.runs.join(", ")}`,
    ]));
    hit.addEventListener("mouseleave", () => { tip.hidden = true; });
  });
}

function frontier(points) {
  const priced = points.filter((p) => p.usd_per_binder != null).sort((a, b) => a.usd_per_binder - b.usd_per_binder || b.f1 - a.f1);
  const edge = [];
  for (const point of priced) if (!edge.length || point.f1 > edge.at(-1).f1) edge.push(point);
  return edge;
}

function scatter(points, tip) {
  const width = 720, height = 360, left = 56, right = 24, top = 20, bottom = 46, strip = 70;
  const priced = points.filter((p) => p.usd_per_binder != null);
  const unpriced = points.filter((p) => p.usd_per_binder == null);
  const costs = priced.map((p) => Math.max(p.usd_per_binder, 0.001));
  const lo = Math.log10(Math.min(...costs, 0.01) / 2), hi = Math.log10(Math.max(...costs, 0.03) * 2);
  const plotLeft = left + (unpriced.length ? strip : 0);
  const x = (cost) => plotLeft + (Math.log10(Math.max(cost, 0.001)) - lo) / (hi - lo) * (width - plotLeft - right);
  const y = (f1) => top + (1 - f1) * (height - top - bottom);
  const edge = frontier(points);
  const onEdge = new Set(edge);
  const ticks = [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1].filter((t) => Math.log10(t) >= lo && Math.log10(t) <= hi);
  const stripX = (i) => left + 14 + (i % 3) * 18;
  const position = (p) => (p.usd_per_binder == null ? [stripX(unpriced.indexOf(p)), y(p.f1)] : [x(p.usd_per_binder), y(p.f1)]);
  const labelled = new Set([...edge, ...points.filter((p) => p.kind === "agent" || p.binders >= 2)]);
  const placed = [];
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Cost per binder against F1" },
    [0, 0.25, 0.5, 0.75, 1].map((t) => svg("g", {},
      svg("line", { x1: left, x2: width - right, y1: y(t), y2: y(t), class: "viz-grid" }),
      svg("text", { x: left - 8, y: y(t) + 4, class: "viz-axis", "text-anchor": "end" }, t.toFixed(2)),
    )),
    ticks.map((t) => svg("text", { x: x(t), y: height - bottom + 18, class: "viz-axis", "text-anchor": "middle" }, `$${t}`)),
    unpriced.length ? svg("text", { x: left + 30, y: height - bottom + 18, class: "viz-axis", "text-anchor": "middle" }, "not metered") : null,
    unpriced.length ? svg("line", { x1: plotLeft - 8, x2: plotLeft - 8, y1: top, y2: height - bottom, class: "viz-divider" }) : null,
    svg("text", { x: (plotLeft + width - right) / 2, y: height - 6, class: "viz-axis-title", "text-anchor": "middle" }, "Auditor cost per binder (log scale)"),
    svg("text", { x: 14, y: (top + height - bottom) / 2, class: "viz-axis-title", "text-anchor": "middle", transform: `rotate(-90 14 ${(top + height - bottom) / 2})` }, "F1"),
    edge.length > 1 ? svg("path", { d: edge.map((p, i) => `${i ? "L" : "M"}${x(p.usd_per_binder)},${y(p.f1)}`).join(" "), class: "frontier-line" }) : null,
    points.map((p) => {
      const [cx, cy] = position(p);
      const mark = svg("g", { class: `scatter-point ${p.kind}${onEdge.has(p) ? " on-frontier" : ""}`, tabindex: 0 },
        svg("circle", { cx, cy, r: onEdge.has(p) ? 7 : 5.5 }),
        labelled.has(p) ? placeLabel(placed, cx, cy, p.kind === "agent" ? p.label : p.label.split(" (")[0]) : null,
        svg("circle", { cx, cy, r: 14, class: "viz-hit" }),
      );
      const lines = () => [p.label, `F1 ${p.f1} · recall ${p.recall ?? "—"} · ${p.false_positives} false positives`,
        `${p.usd_per_binder == null ? "cost not metered" : `$${p.usd_per_binder} per binder`} · ${p.binders} binders`,
        `run ${p.run}${p.inferred && p.kind === "agent" ? " · version inferred" : ""}${onEdge.has(p) ? " · on the frontier" : ""}`];
      mark.addEventListener("mousemove", (event) => showTip(tip, event, lines()));
      mark.addEventListener("focus", () => showTip(tip, { clientX: mark.getBoundingClientRect().x, clientY: mark.getBoundingClientRect().y }, lines()));
      mark.addEventListener("mouseleave", () => { tip.hidden = true; });
      mark.addEventListener("blur", () => { tip.hidden = true; });
      return mark;
    }),
  );
  return chart;
}

function placeLabel(placed, cx, cy, text) {
  // Greedy: move a label down until its box clears every label already placed; draw a leader when it moved.
  const width = text.length * 6.2, height = 13;
  let y = cy - 7;
  const clashes = (top) => placed.some((b) => cx + 9 < b.x + b.w && b.x < cx + 9 + width && top - height < b.y && b.y - height < top);
  for (let tries = 0; tries < 12 && clashes(y); tries++) y += height;
  placed.push({ x: cx + 9, y, w: width });
  return svg("g", {},
    Math.abs(y - (cy - 7)) > 1 ? svg("line", { x1: cx + 4, y1: cy + 2, x2: cx + 9, y2: y - 4, class: "viz-leader" }) : null,
    svg("text", { x: cx + 9, y, class: "viz-label" }, text),
  );
}

function pointsTable(points) {
  const edge = new Set(frontier(points));
  return h("details", { class: "viz-table" }, h("summary", {}, "Table view"),
    h("table", { class: "grid" },
      h("thead", {}, h("tr", {}, ["Arm", "Run", "Binders", "F1", "Recall", "False positives", "Top blocker first", "$ per binder", "Frontier"].map((c) => h("th", { scope: "col" }, c)))),
      h("tbody", {}, points.map((p) => h("tr", {},
        [p.label, p.run, p.binders, p.f1, p.recall ?? "—", p.false_positives, p.top_blocker_first ?? "—",
          p.usd_per_binder ?? "not metered", edge.has(p) ? "yes" : ""].map((c) => h("td", {}, String(c))),
      ))),
    ));
}

function agentTrends(data, selected, onSelect) {
  if (!data?.points?.length) return null;
  const groups = cohorts(data.points);
  const choice = groups.find((g) => g.key === selected) ?? (selected === "all" ? null : groups[0]);
  const points = choice ? choice.rows : data.points.filter((p) => p.binders >= 2);
  const rows = byVersion(points, data.versions);
  const tip = tooltip();
  const panels = TREND_METRICS.map((metric) => {
    const panel = trendPanel(metric, rows, tip);
    bindTrendHover(panel, rows, metric, tip);
    return panel;
  });
  const select = h("select", { "aria-label": "Binder cohort", onchange: (event) => onSelect(event.target.value) },
    groups.map((g) => h("option", { value: g.key, selected: g === choice || null }, g.label)),
    h("option", { value: "all", selected: !choice || null }, "All runs with 2+ binders (mixed binder sets)"),
  );
  return h("section", { class: "run-card agent-trends" },
    h("div", { class: "run-index-heading" },
      h("h2", {}, "Agent versions"),
      h("label", { class: "small muted trend-filter" }, "Cohort ", select),
    ),
    h("p", { class: "small muted" }, choice
      ? "Same binders for every point. Versions with several runs show their mean."
      : "Points come from different binder sets and dataset versions; compare within one cohort."),
    rows.length ? h("div", { class: "trend-grid" }, panels) : h("p", { class: "muted" }, "No agent version in this cohort."),
    h("h3", {}, "Cost against accuracy"),
    h("div", { class: "scatter-legend small" },
      h("span", { class: "legend-key agent" }, KIND_LABEL.agent),
      h("span", { class: "legend-key native" }, `${KIND_LABEL.native} or plugin`),
      h("span", { class: "legend-key frontier" }, "Frontier: no cheaper arm scores higher"),
    ),
    h("div", { class: "scatter-wrap" }, scatter(points, tip)),
    pointsTable(points),
    tip,
  );
}

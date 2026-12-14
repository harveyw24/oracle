// Evaluations: dataset, one expandable row per arm with its runs, binders and grading, each metric's trend over agent
// versions against the native baselines, score against cost and latency, and the promoted chain of agent versions.
// Routes: #/runs, #/runs/<run>[/<model>[/<binder>]] opens that arm, run and binder inline.
// Data: /api/evals?split=, /api/datasets, /api/agents/<name>, and the run split, case and trace endpoints.

const pct = (v) => `${Math.round(v * 100)}%`;
const EVAL_METRICS = [
  { key: "score", label: "Score", note: "F2 of precision and recall weighted by tier (P0 8, P1 4, P2 2, P3 1), with half credit for a severity one class off. A miss counts four times a false alarm.", format: pct, max: 1, better: "higher" },
  { key: "weighted_recall", label: "Weighted recall", note: "Share of the answer key found, each issue weighted by tier (P0 8, P1 4, P2 2, P3 1). Misses are false negatives.", format: pct, max: 1, better: "higher" },
  { key: "precision", label: "Precision", note: "Share of reported issues that are real: in the key, or judged valid. The rest are false positives.", format: pct, max: 1, better: "higher" },
  { key: "severity_accuracy", label: "Severity accuracy", note: "Share of found issues reported at the key's tier, pooled over every found issue. An arm that found nothing has no bar.", format: pct, max: 1, better: "higher" },
  { key: "usd_per_binder", label: "Cost", note: "Dollars per binder, extraction included. Terra is priced at the API list price. Extraction calls cached without a recorded price count at the mean cached call price.", format: (v) => `$${v.toFixed(2)}`, better: "lower" },
  { key: "seconds_per_binder", label: "Latency", note: "Wall-clock seconds per binder.", format: (v) => `${Math.round(v)}s`, better: "lower" },
];
const METRIC = Object.fromEntries([...EVAL_METRICS,
  { key: "severity_mean_error", label: "Mean tier error", format: (v) => `${v.toFixed(2)} tiers` },
  { key: "f1", label: "F1", format: pct },
  { key: "false_positives_per_binder", label: "False positives per binder", format: (v) => v.toFixed(2) },
  { key: "tokens_per_binder", label: "Tokens", format: (v) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : `${Math.round(v / 1e3)}k`) },
  { key: "cache_read_tokens_per_binder", label: "Cache reads", format: (v) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : `${Math.round(v / 1e3)}k`) },
].map((m) => [m.key, m]));
const HARNESS_CLASS = { Oracle: "oracle", "Native Claude": "claude", "Native Codex": "codex" };
const SPLIT_VALUES = ["holdout", "dev"];
const harnessClass = (arm) => `h-${HARNESS_CLASS[arm.harness] ?? "other"}`;
const modelOf = (arm) => arm.label.split(" · ").pop();
const armSub = (arm) => (arm.version ? arm.label.split(" · ")[1] ?? "" : "");
const oracleName = (version) => `Oracle ${version}`;
const armName = (arm) => (arm.version ? oracleName(arm.version) : modelOf(arm));
const star = (arm) => (arm.earlier ? "*" : "");
const pointLabel = (arm) => `${arm.version && armSub(arm) !== "Haiku 5.5" ? `${armName(arm)} · ${armSub(arm)}` : armName(arm)}${star(arm)}`;
const buildName = (build) => (/^v\d+\.\d/.test(build) ? `${build} build` : build);

function earlierArms(bench) {
  return (bench.earlier_builds ?? []).filter((g) => g.charted).flatMap((g) => g.arms.filter((a) => a.kind === "agent")
    .map((a) => ({ ...a, earlier: g.build, buildLabel: g.label, footnote: g.footnote })));
}

function chartFootnote(bench) {
  const note = earlierArms(bench)[0]?.footnote;
  return note ? h("p", { class: "muted small ev-footnote" }, `* ${note}.`) : null;
}
const when = (iso) => (iso ? new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : null);

const evalApi = {
  benchmark: (split) => fetchJson(`/api/evals?split=${split}`, true),
  runSplit: (run) => fetchJson(`/api/runs/${encodeURIComponent(run)}/split`, true),
  version: (name) => fetchJson(`/api/agents/${encodeURIComponent(name)}`),
};

function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) if (value != null) el.setAttribute(key, value);
  el.append(...children.flat().filter(Boolean));
  return el;
}

function tooltip(arm, keys) {
  const lines = keys.filter((k) => arm.metrics[k] != null).map((k) => `${METRIC[k].label}: ${METRIC[k].format(arm.metrics[k])}`);
  return `${pointLabel(arm)}${arm.version ? "" : ` (${arm.harness})`}${arm.earlier ? `\nEarlier build: ${arm.buildLabel}` : ""}\n${lines.join("\n")}${arm.runs.length > 1 ? `\nmean of ${arm.runs.length} runs` : ""}`;
}

function metricCard(metric, body) {
  return h("section", { class: "card card-pad ev-metric" },
    h("div", { class: "ev-metric-head" }, h("h3", {}, metric.label),
      h("span", { class: "muted small" }, metric.better === "higher" ? "higher is better" : "lower is better")),
    h("p", { class: "muted small ev-note" }, metric.note),
    body);
}

const HAIKU = "Haiku 5.5";

function lineage(versions) {
  return versions.filter((v) => v.promoted).map((v) => v.name);
}

function emptyText(bench) {
  const hidden = bench.earlier_build_runs;
  return hidden
    ? `No graded runs on this build yet. ${hidden} ${hidden === 1 ? "run" : "runs"} graded on an earlier build of these binders ${hidden === 1 ? "is" : "are"} listed separately below.`
    : `No graded runs on this dataset's ${bench.split} split yet.`;
}

const CHART_W = 390, CHART_H = 220;

function trendChart(metric, bench) {
  const promoted = new Set(lineage(bench.versions));
  const current = new Map(bench.arms.filter((a) => a.version && armSub(a) === HAIKU).map((a) => [a.version, a]));
  const before = new Map(earlierArms(bench).filter((a) => armSub(a) === HAIKU).map((a) => [a.version, a]));
  const has = (map, n) => map.get(n)?.metrics[metric.key] != null;
  const byVersion = new Map([...before, ...[...current].filter(([n]) => has(current, n))]);
  const names = bench.versions.map((v) => v.name).filter((n) => has(byVersion, n));
  const alsoBefore = (n) => has(current, n) && has(before, n);
  const natives = bench.arms.filter((a) => !a.version && a.metrics[metric.key] != null);
  if (!names.length && !natives.length) return null;
  const value = (arm) => arm.metrics[metric.key];
  const values = [...names.map((n) => value(byVersion.get(n))), ...names.filter(alsoBefore).map((n) => value(before.get(n))), ...natives.map(value)];
  const low = metric.max ? Math.max(0, Math.floor((Math.min(...values) - 0.05) * 10) / 10) : 0;
  const high = metric.max ? 1 : Math.max(...values) * 1.15 || 1;
  const width = CHART_W, height = CHART_H, left = 42, right = 92, top = 14;
  const slot = (width - left - right) / Math.max(names.length, 1);
  const tilted = slot < 44;
  const bottom = tilted ? 44 : 30;
  const x = (i) => left + slot * (i + 0.5);
  const y = (v) => top + ((high - v) / (high - low || 1)) * (height - top - bottom);
  const step = metric.max ? (high - low > 0.5 ? 0.2 : 0.1) : niceStep(high / 4);
  const ticks = [];
  for (let v = low; v <= high + 1e-9; v += step) ticks.push(Math.round(v * 1000) / 1000);
  const spots = names.map((n, i) => ({ cx: x(i), cy: y(value(byVersion.get(n))) }));
  const segments = spots.slice(1).map((q, i) => [[spots[i].cx, spots[i].cy], [q.cx, q.cy]]);
  let lastLabel = -Infinity;
  const baselines = natives.slice().sort((a, b) => value(b) - value(a)).map((arm) => {
    const ly = Math.max(y(value(arm)) + 4, lastLabel + 13);
    lastLabel = ly;
    return svg("g", { class: `ev-baseline ${harnessClass(arm)}` },
      svg("title", {}, tooltip(arm, [metric.key])),
      svg("line", { x1: left, x2: width - right, y1: y(value(arm)), y2: y(value(arm)) }),
      svg("text", { x: width - right + 6, y: ly, class: "ev-baseline-label" }, `${modelOf(arm)} ${metric.format(value(arm))}`));
  });
  const [end] = names.length ? placeLabels([{ ...spots.at(-1), text: metric.format(value(byVersion.get(names.at(-1)))) }], width - right + 6, [...segments, ...natives.map((a) => [[left, y(value(a))], [width - right, y(value(a))]])]) : [];
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, class: "ev-chart", role: "img", "aria-label": `${metric.label} by agent version` },
    ticks.map((v) => svg("g", {},
      svg("line", { x1: left, x2: width - right, y1: y(v), y2: y(v), class: v > low ? "ev-grid-line" : "ev-axis" }),
      svg("text", { x: left - 6, y: y(v) + 3.5, class: "ev-axis-label", "text-anchor": "end" }, metric.format(v)))),
    names.map((n, i) => svg("text", { x: x(i), y: height - (tilted ? 24 : 10), class: `ev-tick${promoted.has(n) ? "" : " ev-sub"}`, ...(tilted ? { transform: `rotate(-40 ${x(i)} ${height - 24})`, "text-anchor": "end" } : {}) }, `${n}${byVersion.get(n).earlier ? "*" : ""}`)),
    baselines,
    spots.length > 1 ? svg("path", { d: `M${spots.map((p) => `${p.cx},${p.cy}`).join("L")}`, class: "ev-trend-line" }) : null,
    names.filter(alsoBefore).map((n) => ghostPoint(metric, before.get(n), x(names.indexOf(n)), y(value(before.get(n))))),
    names.map((n, i) => {
      const arm = byVersion.get(n);
      return svg("g", { class: `ev-trend-point${promoted.has(n) ? "" : " variant"}${arm.earlier ? " earlier" : ""}` },
        svg("title", {}, `${oracleName(n)}${arm.earlier ? "*" : ""}${promoted.has(n) ? "" : " (variant, not promoted)"}${arm.earlier ? `\nEarlier build: ${arm.buildLabel}` : ""}\n${metric.label}: ${metric.format(value(arm))}${arm.runs.length > 1 ? `\nmean of ${arm.runs.length} runs` : ""}`),
        svg("circle", { cx: x(i), cy: y(value(arm)), r: 4.5 }));
    }),
    end ? svg("text", { x: end.lx, y: end.ly, class: "ev-value", "text-anchor": end.anchor }, end.text) : null);
  return metricCard(metric, chart);
}

function ghostPoint(metric, arm, cx, cy) {
  return svg("g", { class: "ev-trend-point earlier ghost" },
    svg("title", {}, `${oracleName(arm.version)}*\nEarlier build: ${arm.buildLabel}\n${metric.label}: ${metric.format(arm.metrics[metric.key])}`),
    svg("rect", { x: cx - 4, y: cy - 4, width: 8, height: 8, transform: `rotate(45 ${cx} ${cy})` }));
}

function trendLegend(bench) {
  const key = (...marks) => svg("svg", { width: 22, height: 10, viewBox: "0 0 22 10", "aria-hidden": "true" }, ...marks);
  const natives = bench.arms.filter((a) => !a.version);
  return h("div", { class: "ev-legend small muted" },
    h("span", {}, key(svg("line", { x1: 0, x2: 22, y1: 5, y2: 5, class: "ev-trend-line" }), svg("g", { class: "ev-trend-point" }, svg("circle", { cx: 11, cy: 5, r: 4 }))), "Promoted version"),
    h("span", {}, key(svg("line", { x1: 0, x2: 22, y1: 5, y2: 5, class: "ev-trend-line" }), svg("g", { class: "ev-trend-point variant" }, svg("circle", { cx: 11, cy: 5, r: 3.5 }))), "Variant, not promoted"),
    earlierArms(bench).length ? h("span", {}, key(svg("g", { class: "ev-trend-point earlier" }, svg("circle", { cx: 11, cy: 5, r: 3.5 }))), "* Earlier build") : null,
    natives.map((arm) => h("span", {}, key(svg("g", { class: `ev-baseline ${harnessClass(arm)}` }, svg("line", { x1: 0, x2: 22, y1: 5, y2: 5 }))), `${modelOf(arm)} (${arm.harness})`)));
}

function niceStep(raw) {
  const power = 10 ** Math.floor(Math.log10(raw || 1));
  return [1, 2, 5, 10].map((m) => m * power).find((v) => v >= raw);
}

function frontier(points) {
  const best = [];
  for (const p of [...points].sort((a, b) => a.x - b.x || b.y - a.y)) if (!best.length || p.y > best.at(-1).y) best.push(p);
  return best;
}

function placeLabels(points, edge, lines) {
  const boxes = [
    ...points.map((p) => ({ x1: p.cx - 7, x2: p.cx + 7, y1: p.cy - 7, y2: p.cy + 7 })),
    ...lines.map(([[ax, ay], [bx, by]]) => ({ x1: Math.min(ax, bx) - 2, x2: Math.max(ax, bx) + 2, y1: Math.min(ay, by) - 2, y2: Math.max(ay, by) + 2 })),
  ];
  const hits = (b) => boxes.some((o) => b.x1 < o.x2 && b.x2 > o.x1 && b.y1 < o.y2 && b.y2 > o.y1);
  return [...points].sort((a, b) => a.cy - b.cy).map((p) => {
    const w = p.text.length * 6.9;
    const sides = p.cx + 9 + w <= edge ? ["start", "end"] : ["end", "start"];
    let best = null;
    for (let step = 0; step < 12 && !best; step++) {
      const ly = p.cy + 4 + (step % 2 ? 1 : -1) * Math.ceil(step / 2) * 13;
      for (const anchor of sides) {
        const lx = anchor === "start" ? p.cx + 9 : p.cx - 9;
        const box = { x1: anchor === "start" ? lx : lx - w, x2: anchor === "start" ? lx + w : lx, y1: ly - 10, y2: ly + 3 };
        if (!hits(box)) { best = { lx, ly, anchor, box }; break; }
      }
    }
    best ??= { lx: p.cx + 9, ly: p.cy + 4, anchor: "start", box: { x1: p.cx + 9, x2: p.cx + 9 + w, y1: p.cy - 6, y2: p.cy + 7 } };
    boxes.push(best.box);
    return { ...p, lx: best.lx, ly: best.ly, anchor: best.anchor };
  });
}

function tradeoffChart(xKey, arms, extra = []) {
  const xm = METRIC[xKey];
  const scored = [...arms, ...extra].filter((arm) => arm.metrics.score != null);
  const rows = scored.filter((arm) => arm.metrics[xKey] != null);
  const missing = scored.filter((arm) => arm.metrics[xKey] == null);
  if (!rows.length) return null;
  const title = `Score against ${xm.label.toLowerCase()}`;
  const width = CHART_W, height = CHART_H, left = 40, right = 14, top = 14, bottom = 42;
  const values = rows.map((arm) => Math.max(arm.metrics[xKey], 1e-3));
  const lo = Math.log10(Math.min(...values) / 1.6), hi = Math.log10(Math.max(...values) * 1.6);
  const x = (v) => left + ((Math.log10(Math.max(v, 1e-3)) - lo) / (hi - lo)) * (width - left - right);
  const y = (v) => top + (1 - v) * (height - top - bottom);
  const points = rows.map((arm) => ({ arm, x: arm.metrics[xKey], y: arm.metrics.score }));
  const edge = frontier(points.filter((p) => !p.arm.earlier));
  const steps = edge.flatMap((p, i) => (i ? [[x(p.x), y(edge[i - 1].y)], [x(p.x), y(p.y)]] : [[x(p.x), y(p.y)]]));
  const xTicks = [];
  for (let k = Math.floor(lo); k <= Math.ceil(hi); k++) for (const m of [1, 2, 5]) if (Math.log10(m * 10 ** k) >= lo && Math.log10(m * 10 ** k) <= hi) xTicks.push(m * 10 ** k);
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, class: "ev-chart", role: "img", "aria-label": title },
    [0, 0.25, 0.5, 0.75, 1].map((v) => svg("g", {},
      svg("line", { x1: left, x2: width - right, y1: y(v), y2: y(v), class: v ? "ev-grid-line" : "ev-axis" }),
      svg("text", { x: left - 6, y: y(v) + 3.5, class: "ev-axis-label", "text-anchor": "end" }, pct(v)))),
    xTicks.map((v) => svg("line", { x1: x(v), x2: x(v), y1: top, y2: y(0), class: "ev-grid-line" })),
    xTicks.map((v) => svg("text", { x: x(v), y: height - bottom + 15, class: "ev-axis-label", "text-anchor": "middle" }, xm.format(v))),
    svg("text", { x: width - right, y: height - 2, class: "ev-axis-label", "text-anchor": "end" }, `${xm.label} per binder (log)`),
    steps.length > 1 ? svg("path", { d: `M${steps.map((p) => p.join(",")).join("L")}`, class: "ev-frontier" }) : null,
    placeLabels(points.map((p) => ({ ...p, cx: x(p.x), cy: y(p.y), text: pointLabel(p.arm) })), width - right, steps.slice(1).map((q, i) => [steps[i], q])).map((p) =>
      svg("g", { class: `ev-point ${harnessClass(p.arm)}${p.arm.earlier ? " earlier" : ""}` },
        svg("title", {}, tooltip(p.arm, ["score", xKey, ...(xKey === "tokens_per_binder" ? ["cache_read_tokens_per_binder"] : []), "precision"])),
        Math.abs(p.ly - p.cy) > 2 ? svg("line", { x1: p.cx, y1: p.cy, x2: p.lx + (p.anchor === "start" ? -3 : 3), y2: p.ly - 4, class: "ev-leader" }) : null,
        svg("circle", { cx: p.cx, cy: p.cy, r: 5.5 }),
        svg("text", { x: p.lx, y: p.ly, class: "ev-point-label", "text-anchor": p.anchor }, p.text))));
  return h("section", { class: "card card-pad ev-metric" },
    h("div", { class: "ev-metric-head" }, h("h3", {}, title), h("span", { class: "muted small" }, "top left is best")),
    h("p", { class: "muted small ev-note" }, TRADEOFF_NOTES[xKey]),
    chart, tradeoffLegend(rows, xm),
    missing.length ? h("p", { class: "muted small ev-unrecorded" }, `Not recorded: ${missing.map(pointLabel).join(", ")}.`) : null);
}

const TRADEOFF_NOTES = {
  usd_per_binder: "Each point is one agent or baseline. Cost is dollars per binder on a log scale.",
  seconds_per_binder: "Each point is one agent or baseline. Latency is wall-clock seconds per binder on a log scale.",
  tokens_per_binder: "Input plus output tokens per binder, log scale; cache reads are listed in each tooltip. Oracle counts the agent session only, not extraction.",
};

function tradeoffLegend(rows, xm) {
  const key = (...marks) => svg("svg", { width: 22, height: 10, viewBox: "0 0 22 10", "aria-hidden": "true" }, ...marks);
  const harnesses = [...new Map(rows.map((arm) => [arm.harness, arm])).values()];
  return h("div", { class: "ev-legend small muted" },
    harnesses.map((arm) => h("span", {}, key(svg("g", { class: `ev-point ${harnessClass(arm)}` }, svg("circle", { cx: 11, cy: 5, r: 4.5 }))), arm.harness === "Oracle" ? "Oracle agent" : arm.harness)),
    rows.some((arm) => arm.earlier) ? h("span", {}, key(svg("g", { class: "ev-point earlier h-oracle" }, svg("circle", { cx: 11, cy: 5, r: 4.5 }))), "* Earlier build (hollow)") : null,
    h("span", {}, key(svg("path", { d: "M1,8 H11 V2 H21", class: "ev-frontier" })), `Pareto frontier: higher score at lower ${xm.label.toLowerCase()}`));
}

function delta(metric, value, parent) {
  if (value == null || parent == null) return null;
  const diff = value - parent;
  if (metric.format(value) === metric.format(parent)) return h("span", { class: "ev-delta" }, "±0");
  const good = metric.better === "higher" ? diff > 0 : diff < 0;
  const text = metric.max ? `${diff > 0 ? "+" : "−"}${Math.round(Math.abs(diff) * 100)} pts` : `${diff > 0 ? "+" : "−"}${metric.format(Math.abs(diff))}`;
  return h("span", { class: `ev-delta ${good ? "good" : "bad"}` }, text);
}

function earlierMetrics(v, earlier) {
  const found = earlier.map((g) => [g, g.versions.find((row) => row.name === v.name)]).find(([, row]) => row);
  return found ? { build: found[0].build, label: found[0].label, ...found[1] } : null;
}

function versionNode(v, parent, role, earlier = []) {
  const before = v.metrics ? null : earlierMetrics(v, earlier);
  const badge = v.production ? h("span", { class: "badge badge-good" }, "production")
    : role === "promoted" ? h("span", { class: "badge" }, "promoted")
    : role === "candidate" ? h("span", { class: "badge badge-warn" }, `candidate from ${v.parent}`)
    : h("span", { class: "badge badge-outline" }, `variant of ${v.parent}`);
  return h("button", { type: "button", class: `card ev-node${role === "promoted" ? "" : " variant"}`, onclick: () => openVersion(v.name), title: v.changes.join("\n\n") },
    h("div", { class: "ev-node-top" }, h("span", { class: "ev-version-name mono" }, v.name), badge, h("span", { class: "ev-node-open small" }, "Details")),
    h("div", { class: "ev-node-title" }, v.title || v.name),
    v.metrics || before
      ? [before ? h("span", { class: "badge badge-warn ev-earlier-badge", title: `${before.label}. Not comparable with the current build.` }, `${before.build} build`) : null,
        h("div", { class: "ev-node-metrics" }, ["score", "precision", "usd_per_binder"].map((key) => {
          const m = METRIC[key], metrics = v.metrics ?? before.metrics;
          return h("div", {}, h("span", { class: "stat-label" }, m.label),
            h("span", { class: "ev-version-value" }, metrics[key] == null ? "n/a" : m.format(metrics[key]), before ? null : delta(m, metrics[key], parent?.metrics?.[key])));
        }))]
      : h("span", { class: "muted small ev-unrun" }, "Not run on this dataset"));
}

function versionLanes(versions, earlier = []) {
  const byName = new Map(versions.map((v) => [v.name, v]));
  const chain = lineage(versions);
  const promoted = new Set(chain);
  const order = versions.map((v) => v.name);
  const beatenBy = (v) => chain.find((n) => order.indexOf(n) > order.indexOf(v.name));
  const columns = chain.map((n) => ({ head: byName.get(n), variants: [] }));
  const candidates = { head: null, variants: [] };
  for (const v of versions) {
    if (promoted.has(v.name)) continue;
    const winner = beatenBy(v);
    (winner ? columns[chain.indexOf(winner)] : candidates).variants.push(v);
  }
  if (candidates.variants.length) columns.push(candidates);
  const scroller = h("div", { class: "ev-lanes-scroll" },
    h("div", { class: "ev-lanes" }, columns.map((col, i) => h("div", { class: "ev-lane" },
      col.head ? h("div", { class: `ev-lane-head${i < chain.length - 1 ? " linked" : ""}` }, versionNode(col.head, byName.get(col.head.parent), "promoted", earlier))
        : h("div", { class: "ev-lane-head ev-lane-empty" }),
      col.variants.map((v) => versionNode(v, byName.get(v.parent), col.head ? "variant" : "candidate", earlier))))));
  requestAnimationFrame(() => { scroller.scrollLeft = scroller.scrollWidth; });
  return scroller;
}

const unwrap = (text) => text.replace(/([^\n])\n(?!\n|\s*(?:[-*]|\d+\.)\s)/g, "$1 ");

const VERSION_TABS = [["changes", "Changes"], ["prompt", "System prompt"], ["context", "Context"], ["tools", "Tools"], ["skills", "Skills"]];

function versionTab(tab, d) {
  if (tab === "changes") return h("ul", { class: "ev-changes" }, d.changes.map((c) => h("li", {}, c)));
  if (tab === "prompt") return h("div", { class: "ev-sections" },
    h("p", { class: "muted small" }, `From prompts/${d.prompt_file}. The world model and skills are part of the same prompt and have their own tabs.`),
    d.prompt.map((s) => h("section", {}, h("h4", {}, s.title), h("pre", { class: "ev-pre" }, unwrap(s.text)))),
    d.verifier_prompt ? h("section", {}, h("h4", {}, "Verifier prompt (separate call)"), h("pre", { class: "ev-pre" }, unwrap(d.verifier_prompt))) : null);
  if (tab === "context") return d.world_model
    ? h("div", { class: "ev-sections" }, h("p", { class: "muted small" }, `The rendered ontology, appended to the system prompt: ${d.world_model.length.toLocaleString()} characters.`), h("pre", { class: "ev-pre" }, d.world_model))
    : h("p", { class: "muted" }, "No world model. The agent sees only the prompt and what its tools return.");
  if (tab === "tools") return h("div", { class: "ev-tools" }, d.tools.map((t) => {
    const props = Object.entries(t.parameters?.properties ?? {});
    const required = new Set(t.parameters?.required ?? []);
    return h("section", { class: "ev-tool" }, h("div", { class: "mono ev-tool-name" }, t.name),
      h("p", {}, t.description),
      props.length ? h("div", { class: "ev-params" }, props.map(([name, p]) => h("span", { class: "badge badge-outline mono" }, `${name}${required.has(name) ? "" : "?"}: ${p.type ?? "any"}`))) : h("span", { class: "muted small" }, "No arguments"));
  }));
  return d.skills.length
    ? h("div", { class: "ev-sections" }, d.skills.map((s) => h("section", {}, h("h4", {}, s.title), h("p", { class: "ev-skill" }, s.text))))
    : h("p", { class: "muted" }, "No skills in this version.");
}

async function openVersion(name) {
  const dialog = h("dialog", { class: "ev-dialog", onclose: () => dialog.remove() });
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  document.body.append(dialog);
  dialog.append(h("p", { class: "muted ev-dialog-loading" }, "Loading…"));
  dialog.showModal();
  const d = await evalApi.version(name);
  let tab = "changes";
  const steps = Object.keys(d.models).join(", ");
  const draw = () => dialog.replaceChildren(
    h("header", { class: "ev-dialog-head" },
      h("div", {},
        h("div", { class: "ev-lineage small" }, d.lineage.map((n, i) => [i ? h("span", { class: "muted" }, " → ") : null, h("span", { class: n === d.name ? "mono ev-lineage-here" : "mono muted" }, n)])),
        h("h2", {}, d.title, d.production ? h("span", { class: "badge badge-good ev-prod" }, "production") : null)),
      h("button", { type: "button", class: "btn", onclick: () => dialog.close() }, "Close")),
    h("div", { class: "ev-features" },
      h("span", { class: "badge badge-accent", title: "Which extraction variant reads the binder's documents" }, `Extraction ${d.extraction}`),
      h("span", { class: "badge" }, `${d.tools.length} tools`),
      h("span", { class: "badge" }, d.world_model ? "world model" : "no world model"),
      d.skills.length ? h("span", { class: "badge" }, `${d.skills.length} skills`) : null,
      h("span", { class: "badge" }, d.verify === "none" ? "no verification" : `verify: ${d.verify}`),
      d.cite ? h("span", { class: "badge" }, "citations") : null,
      h("span", { class: "badge badge-outline" }, `one model for ${steps}`)),
    h("div", { class: "segmented ev-tabs", role: "tablist" }, VERSION_TABS.map(([id, label]) =>
      h("button", { type: "button", role: "tab", class: tab === id ? "active" : null, onclick: () => { tab = id; draw(); } }, label))),
    h("div", { class: "ev-dialog-body" }, versionTab(tab, d)));
  draw();
}

const SPLIT_NOTES = {
  holdout: "Holdout binders are run once per candidate version and never used for tuning.",
  dev: "Dev binders are the ones agent versions were tuned on.",
};

function datasetCard(bench, info, split, setSplit) {
  const d = bench.dataset;
  const here = info?.versions.find((v) => v.name === info.current);
  const picker = info && info.versions.length > 1
    ? selectMenu({ label: "Benchmark dataset", value: info.current, onChange: chooseDataset,
      options: info.versions.slice().reverse().map((v) => ({ value: v.name, label: `Dataset ${v.name}`, badge: versionTags(v, info).join(" · ") || null, detail: v.summary })) })
    : h("span", { class: "ev-dataset-name" }, d ? `Dataset ${d.name}` : "Not frozen", here ? versionTags(here, info).map((t) => h("span", { class: "badge badge-good" }, t)) : null);
  const toggle = h("div", { class: "segmented", role: "group", "aria-label": "Split" },
    [["holdout", "Holdout"], ["dev", "Dev"]].map(([value, label]) => h("button", {
      type: "button", class: split === value ? "active" : null, "aria-pressed": String(split === value), onclick: () => setSplit(value),
    }, label)));
  return h("div", { class: "card card-pad ev-dataset" },
    h("div", { class: "ev-controls" }, picker, toggle),
    h("div", { class: "ev-dataset-facts" },
      h("span", { class: "ev-fact" }, h("strong", {}, bench.binders), " binders"),
      h("span", { class: "ev-fact" }, h("strong", {}, bench.expected), " expected issues"),
      h("span", { class: "muted small" }, SPLIT_NOTES[split]),
      d && !d.matches ? h("span", { class: "badge badge-bad" }, "files changed since the freeze") : null));
}

const SATURATED = 0.95;

function versionTags(v, info) {
  return [v.name === info.latest ? "latest" : null, v.best_agent && v.best_agent.score >= SATURATED ? "saturated" : null].filter(Boolean);
}

const ARM_COLUMNS = ["Score", "Weighted recall", "Precision", "False positives / binder", "Cost / binder", "Latency / binder"];

const ARM_KEYS = ["score", "weighted_recall", "precision", "false_positives_per_binder", "usd_per_binder", "seconds_per_binder"];
const LOWER_IS_BETTER = new Set(["false_positives_per_binder", "usd_per_binder", "seconds_per_binder"]);

function bestValues(arms) {
  return Object.fromEntries(ARM_KEYS.map((key) => {
    const values = arms.map((arm) => arm.metrics[key]).filter((v) => v != null);
    return [key, values.length > 1 ? (LOWER_IS_BETTER.has(key) ? Math.min(...values) : Math.max(...values)) : null];
  }));
}

function armStats(arm, best) {
  return ARM_KEYS.map((key, i) => {
    const value = arm.metrics[key];
    const text = value == null ? "n/a" : key === "false_positives_per_binder" ? value.toFixed(1) : METRIC[key].max ? `${(value * 100).toFixed(1)}%` : METRIC[key].format(value);
    const top = value != null && value === best[key];
    return h("span", { class: `ev-cell${i === 0 ? " ev-cell-score" : ""}${top ? " ev-best" : ""}`, title: top ? "Best in this column" : null },
      text, METRIC[key].max && value != null ? h("span", { class: "ev-bar", "aria-hidden": "true" }, h("span", { style: `width:${Math.round(value * 100)}%` })) : null);
  });
}

const EXTRA_LABELS = {
  false_positive: ["False positive", "badge-bad"],
  valid_unlabeled: ["Valid, not in key", "badge-warn"],
  duplicate: ["Duplicate", ""],
};

function runEvidence(result, paths) {
  return paths.length ? h("div", { class: "key-docs" }, paths.map((path) => {
    const normalized = path.replace(/^\.\//, "");
    return result.available_paths.includes(normalized) ? docLink(result.binder, normalized) : h("span", { class: "doc-chip", title: path }, basename(path));
  })) : null;
}

function caseVerdict(result) {
  const grade = result.grades[0];
  if (!grade) return h("div", { class: "notice" }, result.predictions === null ? "Audit pending." : "Audit saved. Awaiting a grade.");
  const keyRows = result.key?.expected_findings ?? [];
  const predictions = result.predictions ?? [];
  const matchOf = new Map(grade.matches.map((row) => [row.index, row]));
  const byPrediction = new Map(grade.matches.filter((row) => row.prediction != null).map((row) => [row.prediction, row]));
  const extras = new Map(grade.extras.map((row) => [row.prediction, row]));
  const falsePositives = [...extras.values()].filter((row) => row.label === "false_positive").length;
  const missed = keyRows.filter((row) => matchOf.get(row.index)?.prediction == null);
  return h("div", { class: "case" },
    h("p", { class: "ev-case-line" }, h("strong", {}, `Found ${grade.found} of ${grade.expected}`), ` · ${falsePositives} false positive${falsePositives === 1 ? "" : "s"} · ${predictions.length} issues reported`),
    missed.length ? h("p", { class: "notice notice-warn" }, h("strong", {}, "Missed: "), missed.map((row) => row.title).join("; ")) : null,
    h("div", { class: "case-columns" },
      h("section", { class: "card card-pad" },
        h("div", { class: "card-head" }, h("h3", {}, "Answer key"), h("p", {}, keyRows.length ? `${keyRows.length} expected` : "clean")),
        keyRows.length ? h("ol", { class: "issue-list" }, keyRows.map((row) => {
          const match = matchOf.get(row.index);
          const hit = match?.prediction != null;
          return h("li", { class: `issue ${hit ? "hit" : "miss"}` },
            h("div", { class: "issue-top" }, h("span", { class: `mark ${hit ? "good" : "bad"}` }, hit ? "✓" : "✗"), severityBadge(row.severity), h("strong", { class: "issue-title" }, row.title),
              hit ? h("span", { class: "badge badge-good" }, `reported #${match.prediction + 1}`) : h("span", { class: "badge badge-bad" }, "missed")),
            h("p", { class: "issue-desc" }, row.issue),
            match?.reason ? h("p", { class: "judge-note" }, h("span", { class: "field-label" }, "Judge "), match.reason) : null,
            runEvidence(result, row.reference_paths ?? []));
        })) : h("p", { class: "muted" }, "Nothing should be reported.")),
      h("section", { class: "card card-pad" },
        h("div", { class: "card-head" }, h("h3", {}, "What the auditor reported"), h("p", {}, `${predictions.length} issues, in its order`)),
        predictions.length ? h("ol", { class: "issue-list" }, predictions.map((row, i) => {
          const match = byPrediction.get(i);
          const extra = extras.get(i);
          const [label, tone] = match ? ["Matches key", "badge-good"] : EXTRA_LABELS[extra?.label] ?? ["Not matched", ""];
          return h("li", { class: `issue ${match ? "hit" : extra?.label === "false_positive" ? "miss" : ""}` },
            h("div", { class: "issue-top" }, h("span", { class: "issue-rank" }, i + 1), severityBadge(row.severity), h("strong", { class: "issue-title" }, row.title ?? `Issue ${i + 1}`), h("span", { class: `badge ${tone}` }, label)),
            row.description ? h("p", { class: "issue-desc" }, row.description) : null,
            match ? h("p", { class: "judge-note" }, h("span", { class: "field-label" }, "Key "), keyRows.find((k) => k.index === match.index)?.title ?? "") : null,
            extra?.reason ? h("p", { class: "judge-note" }, h("span", { class: "field-label" }, "Judge "), extra.reason) : null,
            runEvidence(result, row.documents ?? []));
        })) : h("p", { class: "muted" }, "The auditor reported nothing."))));
}

async function caseDetail(run, binder) {
  const result = await api.runCase(run.run, run.model, binder);
  return h("div", { class: "ev-case" },
    h("p", { class: "ev-case-links small" }, h("a", { href: traceHash(run.run, run.model, binder) }, "What it tried: full trace →"), h("a", { href: binderHash(binder) }, "Open binder →")),
    caseVerdict(result));
}

function setRoute(...parts) {
  history.replaceState(null, "", runHash(...parts));
}

function casesTable(run, open) {
  const rows = run.cases.map((c) => {
    const detail = h("tr", { class: "ev-detail-row", hidden: true }, h("td", { colspan: 7 }));
    const caret = h("span", { class: "ev-caret", "aria-hidden": "true" });
    let loaded = false;
    const row = h("tr", { class: "clickable ev-case-row", tabindex: 0, role: "button", "aria-expanded": "false", id: `case-${run.run}-${c.binder}` },
      h("td", { class: "mono" }, caret, c.binder),
      h("td", { class: "right" }, c.expected == null ? "n/a" : c.expected === 0 ? "clean" : `${c.found ?? "?"} / ${c.expected}`),
      h("td", { class: "right" }, c.false_positives ?? "n/a"),
      h("td", { class: "right" }, c.reported ?? "n/a"),
      h("td", { class: "right" }, c.score == null ? "n/a" : pct(c.score)),
      h("td", { class: "right" }, money(c.usd) ?? "n/a"),
      h("td", { class: "right" }, seconds(c.seconds) ?? "n/a"));
    const toggle = async (force) => {
      const show = force ?? detail.hidden;
      detail.hidden = !show;
      row.setAttribute("aria-expanded", String(show));
      row.classList.toggle("open", show);
      setRoute(run.run, run.model, ...(show ? [c.binder] : []));
      if (show && !loaded) {
        loaded = true;
        const cell = detail.firstChild;
        cell.replaceChildren(h("p", { class: "muted small" }, "Loading…"));
        cell.replaceChildren(await caseDetail(run, c.binder).catch((error) => h("p", { class: "notice notice-warn" }, `Could not load: ${error.message}`)));
      }
    };
    row.addEventListener("click", () => toggle());
    row.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); toggle(); } });
    if (open === c.binder) {
      toggle(true);
      requestAnimationFrame(() => row.scrollIntoView({ block: "start" }));
    }
    return [row, detail];
  });
  return h("table", { class: "table ev-cases" },
    h("thead", {}, h("tr", {}, [["Binder"], ["Found / expected", 1], ["False positives", 1], ["Reported", 1], ["Score", 1], ["Cost", 1], ["Latency", 1]].map(([t, right]) => h("th", { class: right ? "right" : null }, t)))),
    h("tbody", {}, rows.flat()));
}

function armBody(arm, bench, route) {
  const body = h("div", { class: "ev-arm-body" });
  let current = arm.runs.find((r) => r.run === route.run && (!route.model || r.model === route.model)) ?? arm.runs.at(-1);
  let open = route.binder;
  const draw = () => {
    body.replaceChildren(
      h("div", { class: "ev-runs" }, h("span", { class: "stat-label" }, arm.runs.length > 1 ? "Runs" : "Run"),
        h("div", { class: "segmented seg-sm", role: "group", "aria-label": "Run" }, arm.runs.map((r) => h("button", {
          type: "button", class: r === current ? "active" : null, title: r.judge ? `judge ${r.judge}` : null,
          onclick: () => { current = r; open = null; setRoute(r.run, r.model); draw(); } }, r.run))),
        h("span", { class: "muted small" }, [`${current.binders} of ${bench.binders} binders`, current.complete ? null : "partial", current.finished ? `finished ${when(current.finished)}` : null, `score ${pct(current.score)}`, arm.runs.length > 1 ? `the row above averages ${arm.runs.length} runs` : null].filter(Boolean).join(" · "))),
      h("div", { class: "table-card ev-cases-wrap" }, casesTable(current, open)));
    open = null;
  };
  draw();
  return body;
}

const latestRun = (arm) => arm.runs.map((r) => r.finished).filter(Boolean).sort().at(-1);

function armCard(arm, bench, route, startOpen, best) {
  const card = h("section", { class: `ev-arm ${harnessClass(arm)}`, id: `arm-${arm.key}` });
  const caret = h("span", { class: "ev-caret", "aria-hidden": "true" });
  const head = h("button", { type: "button", class: "ev-arm-head", "aria-expanded": "false" },
    h("div", { class: "ev-arm-name" }, caret, h("span", { class: "ev-swatch" }), h("div", {}, h("strong", {}, armName(arm)),
      h("div", { class: "muted small" }, [arm.version ? armSub(arm) : arm.harness, arm.runs.length > 1 ? `mean of ${arm.runs.length} runs` : null, arm.complete ? null : "partial", latestRun(arm) ? `last ${when(latestRun(arm))}` : null].filter(Boolean).join(" · ")))),
    armStats(arm, best));
  let body = null;
  const toggle = (show) => {
    head.setAttribute("aria-expanded", String(show));
    card.classList.toggle("open", show);
    if (show && !body) { body = armBody(arm, bench, route); card.append(body); }
    if (body) body.hidden = !show;
  };
  head.addEventListener("click", () => {
    const show = head.getAttribute("aria-expanded") !== "true";
    toggle(show);
    if (show) setRoute(arm.runs.at(-1).run, arm.runs.at(-1).model); else setRoute();
  });
  card.append(head);
  if (startOpen) {
    toggle(true);
    if (!route.binder) requestAnimationFrame(() => card.scrollIntoView({ block: "start" }));
  }
  return card;
}

function armsSection(bench, route) {
  const target = route.run ? bench.arms.find((a) => a.runs.some((r) => r.run === route.run && (!route.model || r.model === route.model))) : null;
  const earlierTarget = route.run && (bench.earlier_builds ?? []).some((g) => g.arms.some((a) => a.runs.some((r) => r.run === route.run)));
  const warning = route.run && !target && !earlierTarget ? h("p", { class: "notice notice-warn" }, `Run ${route.run} is not in this dataset's ${bench.split} results. Pick the other split or dataset.`) : null;
  if (!bench.arms.length) return [warning, earlierSection(bench, route)];
  const best = bestValues(bench.arms);
  return [
    h("h2", { class: "ev-section" }, "Evaluation runs"),
    h("p", { class: "muted small ev-section-note" }, "Open an arm for its per-binder results. Open a binder to compare its report with the answer key. The best value in each column is highlighted."),
    warning,
    h("div", { class: "card ev-arms" },
      h("div", { class: "ev-arm-columns", role: "row" }, h("span", {}, "Agent"), ARM_COLUMNS.map((c) => h("span", { class: "ev-cell" }, c))),
      bench.arms.map((arm) => armCard(arm, bench, route, arm === target, best))),
    earlierSection(bench, route),
  ];
}

function earlierSection(bench, route) {
  return (bench.earlier_builds ?? []).map((group) => {
    const here = group.arms.some((a) => a.runs.some((r) => r.run === route.run));
    const view = { ...bench, arms: group.arms };
    const best = bestValues(group.arms);
    return h("details", { class: "ev-earlier", open: here || null },
      h("summary", {}, h("h2", { class: "ev-section" }, group.label), h("span", { class: "badge badge-warn" }, buildName(group.build))),
      h("p", { class: "muted small ev-section-note" }, `Runs graded on an earlier build of this dataset, kept out of the arms above. Scores are not comparable with the current build, and per-binder scores are not recomputed.`),
      h("div", { class: "card ev-arms" },
        h("div", { class: "ev-arm-columns", role: "row" }, h("span", {}, "Agent"), ARM_COLUMNS.map((c) => h("span", { class: "ev-cell" }, c))),
        group.arms.map((arm) => armCard(arm, view, route, here && arm.runs.some((r) => r.run === route.run), best))));
  });
}

function skeleton(...lines) {
  return h("div", { class: "skel-block", "aria-hidden": "true" }, lines.map((height) => h("div", { class: "skel", style: `height:${height}px` })));
}

const nextFrame = () => new Promise((resolve) => requestAnimationFrame(() => resolve()));

function evalsIndex() {
  const version = renderVersion;
  const route = { run: state.runId, model: state.runModel, binder: state.runBinder };
  const slots = {
    dataset: h("div", { class: "card card-pad ev-dataset" }, skeleton(34, 18)),
    charts: h("div", { class: "ev-slot", "aria-busy": "true" }, skeleton(18, 220, 220)),
    versions: h("div", { class: "ev-slot", "aria-busy": "true" }, skeleton(18, 150)),
    arms: h("div", { class: "ev-slot", "aria-busy": "true" }, skeleton(18, 52, 52, 52)),
  };
  const current = () => version === renderVersion;
  const fill = async (slot, build) => {
    await nextFrame();
    if (!current()) return;
    slot.replaceChildren(...[build()].flat(Infinity).filter(Boolean));
    slot.removeAttribute("aria-busy");
  };
  (async () => {
    let split = state.evalSplit ?? "holdout";
    if (route.run) {
      const hint = await evalApi.runSplit(route.run);
      if (SPLIT_VALUES.includes(hint.split)) split = hint.split;
    }
    const datasetUrl = split === "dev" ? "/api/datasets?summary=false" : "/api/datasets";
    const history = fetchJson(datasetUrl, true);
    const bench = await evalApi.benchmark(split);
    if (!current()) return;
    state.evalSplit = split;
    const setSplit = (value) => { state.evalSplit = value; setRoute(); state.runId = state.runModel = state.runBinder = null; render(); };
    const card = (info) => datasetCard(bench, info, split, setSplit);
    slots.dataset.replaceWith(slots.dataset = card(null));
    history.then((info) => { if (current()) slots.dataset.replaceWith(slots.dataset = card(info)); }, () => {});
    await fill(slots.charts, () => {
      const trends = EVAL_METRICS.map((metric) => trendChart(metric, bench)).filter(Boolean);
      const tradeoffs = ["usd_per_binder", "seconds_per_binder", "tokens_per_binder"].map((metric) => tradeoffChart(metric, bench.arms, earlierArms(bench))).filter(Boolean);
      return [
        bench.arms.length ? null : h("p", { class: "notice" }, emptyText(bench)),
        trends.length ? [
          h("h2", { class: "ev-section" }, "Progress by agent version"),
          h("p", { class: "muted small ev-section-note" }, "Oracle on Haiku 5.5 for each agent version run on this dataset, against the native baselines."),
          trendLegend(bench),
          h("div", { class: "ev-grid ev-grid-metrics" }, trends),
          chartFootnote(bench),
        ] : null,
        tradeoffs.length ? [
          h("h2", { class: "ev-section" }, "Efficiency"),
          h("div", { class: "ev-grid ev-grid-wide" }, tradeoffs),
          chartFootnote(bench),
        ] : null,
      ];
    });
    await fill(slots.versions, () => [
      h("h2", { class: "ev-section" }, "Agent versions"),
      h("p", { class: "muted small ev-section-note" }, "Top row: each promoted version, oldest to production. Below a promoted version: the variants it was chosen over. Numbers are Haiku 5.5 on this split, with the change from the version each one builds on. Open a version for what changed, its prompt, context, tools and skills."),
      versionLanes(bench.versions, bench.earlier_builds ?? []),
    ]);
    await fill(slots.arms, () => armsSection(bench, route));
  })().catch((error) => {
    if (!current()) return;
    for (const slot of Object.values(slots)) slot.removeAttribute("aria-busy");
    slots.charts.replaceChildren(h("div", { class: "empty" }, h("p", {}, `Could not load: ${error.message}`), h("button", { type: "button", onclick: render }, "Try again")));
    slots.versions.replaceChildren();
    slots.arms.replaceChildren();
  });
  return h("div", { class: "page-inner ev-page" },
    h("header", { class: "page-head" },
      h("h1", {}, "Evaluations"), h("p", { class: "muted" }, "Oracle agent versions and native baselines on one benchmark dataset. Several runs of one arm average into one point.")),
    slots.dataset, slots.charts, slots.versions, slots.arms);
}

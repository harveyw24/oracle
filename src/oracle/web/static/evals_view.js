// Evaluations: dataset, progress across agent versions, metric charts per arm against the Haiku baseline, score against
// cost and latency, the agent version tree, and one expandable card per arm with its runs, binders, grading and trace.
// Routes: #/runs, #/runs/<run>[/<model>[/<binder>]] opens that arm, run and binder inline.
// Data: /api/evals?split=, /api/datasets, /api/agents/<name>, /api/runs, the run case and trace endpoints.

const pct = (v) => `${Math.round(v * 100)}%`;
const EVAL_METRICS = [
  { key: "score", label: "Score", note: "F2 of precision and recall weighted by tier (P0 8, P1 4, P2 2, P3 1), with half credit for a severity one class off. A miss counts four times a false alarm.", format: pct, max: 1, better: "higher" },
  { key: "weighted_recall", label: "Weighted recall", note: "Share of the answer key found, each issue weighted by tier (P0 8, P1 4, P2 2, P3 1). Misses are false negatives.", format: pct, max: 1, better: "higher" },
  { key: "precision", label: "Precision", note: "Share of reported issues that are real: in the key, or judged valid. The rest are false positives.", format: pct, max: 1, better: "higher" },
  { key: "severity_accuracy", label: "Severity accuracy", note: "Share of found issues reported at the key's tier, pooled over every found issue. An arm that found nothing has no bar.", format: pct, max: 1, better: "higher" },
  { key: "usd_per_binder", label: "Cost", note: "Dollars per binder, extraction included. Terra is priced at the API list price.", format: (v) => `$${v.toFixed(2)}`, better: "lower" },
  { key: "seconds_per_binder", label: "Latency", note: "Wall-clock seconds per binder.", format: (v) => `${Math.round(v)}s`, better: "lower" },
];
const METRIC = Object.fromEntries([...EVAL_METRICS,
  { key: "severity_mean_error", label: "Mean tier error", format: (v) => `${v.toFixed(2)} tiers` },
  { key: "f1", label: "F1", format: pct },
  { key: "false_positives_per_binder", label: "False positives per binder", format: (v) => v.toFixed(2) },
  { key: "top_blocker_first", label: "Top tier first", format: pct },
].map((m) => [m.key, m]));
const HARNESS_CLASS = { Oracle: "oracle", "Native Claude": "claude", "Native Codex": "codex" };
const SPLIT_VALUES = ["holdout", "dev"];
const harnessClass = (arm) => `h-${HARNESS_CLASS[arm.harness] ?? "other"}`;
const modelOf = (arm) => arm.label.split(" · ").pop();
const armSub = (arm) => (arm.version ? arm.label.split(" · ")[1] ?? "" : "");
const tickName = (arm) => (arm.version ? arm.version : modelOf(arm));
const pointLabel = (arm) => (arm.version && armSub(arm) === "Haiku 5.5" ? arm.version : arm.version ? `${arm.version} ${armSub(arm)}` : modelOf(arm));

const evalApi = {
  benchmark: (split) => fetchJson(`/api/evals?split=${split}`, true),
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
  return `${arm.label}\n${lines.join("\n")}${arm.runs.length > 1 ? `\nmean of ${arm.runs.length} runs` : ""}`;
}

function metricCard(metric, body, base) {
  return h("section", { class: "card card-pad ev-metric" },
    h("div", { class: "ev-metric-head" }, h("h3", {}, metric.label),
      h("span", { class: "muted small" }, metric.better === "higher" ? "higher is better" : "lower is better",
        base != null ? h("span", { class: "ev-base-chip" }, `baseline ${metric.format(base)}`) : null)),
    h("p", { class: "muted small ev-note" }, metric.note),
    body);
}

function metricChart(metric, arms, baseline) {
  const rows = arms.filter((arm) => arm.metrics[metric.key] != null);
  const base = baseline?.metrics[metric.key];
  if (!rows.length) return metricCard(metric, h("div", { class: "ev-empty" }, "No graded runs on this dataset yet."), base);
  const top = metric.max ?? (Math.max(...rows.map((arm) => arm.metrics[metric.key]), base ?? 0) * 1.15 || 1);
  const width = 420, height = 190, left = 8, bottom = 36, plot = height - bottom - 14;
  const slot = (width - left * 2) / rows.length;
  const bar = Math.min(34, slot * 0.6);
  const y = (v) => 14 + plot - (v / top) * plot;
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, class: "ev-chart", role: "img", "aria-label": `${metric.label} by agent` },
    svg("line", { x1: left, x2: width - left, y1: y(0), y2: y(0), class: "ev-axis" }),
    rows.map((arm, i) => {
      const value = arm.metrics[metric.key];
      const x = left + slot * i + (slot - bar) / 2;
      return svg("g", { class: `ev-bar ${harnessClass(arm)}` },
        svg("title", {}, tooltip(arm, metric.key === "severity_accuracy" ? [metric.key, "severity_mean_error"] : [metric.key]) + (metric.key === "severity_accuracy" && arm.severity_matched ? `\nover ${arm.severity_matched} found issues` : "")),
        svg("rect", { x, y: y(value), width: bar, height: Math.max(1, y(0) - y(value)), rx: 4 }),
        svg("text", { x: x + bar / 2, y: y(value) - 5, class: "ev-value" }, metric.format(value)),
        svg("text", { x: x + bar / 2, y: height - 20, class: "ev-tick" }, tickName(arm)),
        svg("text", { x: x + bar / 2, y: height - 7, class: "ev-tick ev-sub" }, arm.version && armSub(arm) === "Haiku 5.5" ? "" : armSub(arm)));
    }),
    base != null ? svg("g", { class: "ev-baseline" },
      svg("title", {}, `Haiku 5.5 baseline: ${metric.format(base)}`),
      svg("line", { x1: left, x2: width - left, y1: y(base), y2: y(base) })) : null);
  return metricCard(metric, chart, base);
}

function frontier(points) {
  const best = [];
  for (const p of [...points].sort((a, b) => a.x - b.x || b.y - a.y)) if (!best.length || p.y > best.at(-1).y) best.push(p);
  return best;
}

function placeLabels(points, edge) {
  const boxes = points.map((p) => ({ x1: p.cx - 7, x2: p.cx + 7, y1: p.cy - 7, y2: p.cy + 7 }));
  const hits = (b) => boxes.some((o) => b.x1 < o.x2 && b.x2 > o.x1 && b.y1 < o.y2 && b.y2 > o.y1);
  return [...points].sort((a, b) => a.cy - b.cy).map((p) => {
    const w = p.text.length * 7, start = p.cx + 9 + w <= edge;
    const lx = start ? p.cx + 9 : p.cx - 9;
    const box = (ly) => ({ x1: start ? lx : lx - w, x2: start ? lx + w : lx, y1: ly - 10, y2: ly + 3 });
    let ly = p.cy + 4;
    for (let step = 1; hits(box(ly)) && step < 12; step++) ly = p.cy + 4 + (step % 2 ? 1 : -1) * Math.ceil(step / 2) * 13;
    boxes.push(box(ly));
    return { ...p, lx, ly, anchor: start ? "start" : "end" };
  });
}

function tradeoffChart(xKey, arms) {
  const xm = METRIC[xKey];
  const rows = arms.filter((arm) => arm.metrics.score != null && arm.metrics[xKey] != null);
  const title = `Score against ${xm.label.toLowerCase()}`;
  const card = (body) => h("section", { class: "card card-pad ev-metric" },
    h("div", { class: "ev-metric-head" }, h("h3", {}, title), h("span", { class: "muted small" }, "up and to the left is better")),
    h("p", { class: "muted small ev-note" }, `Each point is one agent or baseline. The dashed line joins the arms no other arm beats on both score and ${xm.label.toLowerCase()}.`),
    body);
  if (!rows.length) return card(h("div", { class: "ev-empty" }, "No graded runs on this dataset yet."));
  const width = 520, height = 260, left = 40, right = 16, top = 12, bottom = 34;
  const values = rows.map((arm) => Math.max(arm.metrics[xKey], 1e-3));
  const lo = Math.log10(Math.min(...values) / 1.6), hi = Math.log10(Math.max(...values) * 1.6);
  const x = (v) => left + ((Math.log10(Math.max(v, 1e-3)) - lo) / (hi - lo)) * (width - left - right);
  const y = (v) => top + (1 - v) * (height - top - bottom);
  const points = rows.map((arm) => ({ arm, x: arm.metrics[xKey], y: arm.metrics.score }));
  const edge = frontier(points);
  const steps = edge.flatMap((p, i) => (i ? [[x(p.x), y(edge[i - 1].y)], [x(p.x), y(p.y)]] : [[x(p.x), y(p.y)]]));
  const xTicks = [];
  for (let k = Math.floor(lo); k <= Math.ceil(hi); k++) for (const m of [1, 2, 5]) if (Math.log10(m * 10 ** k) >= lo && Math.log10(m * 10 ** k) <= hi) xTicks.push(m * 10 ** k);
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, class: "ev-chart", role: "img", "aria-label": title },
    [0, 0.25, 0.5, 0.75, 1].map((v) => svg("g", {},
      svg("line", { x1: left, x2: width - right, y1: y(v), y2: y(v), class: v ? "ev-grid-line" : "ev-axis" }),
      svg("text", { x: left - 6, y: y(v) + 3.5, class: "ev-axis-label", "text-anchor": "end" }, pct(v)))),
    xTicks.map((v) => svg("line", { x1: x(v), x2: x(v), y1: top, y2: y(0), class: "ev-grid-line" })),
    xTicks.map((v) => svg("text", { x: x(v), y: height - bottom + 16, class: "ev-axis-label", "text-anchor": "middle" }, xm.format(v))),
    svg("text", { x: width - right, y: height - 4, class: "ev-axis-label", "text-anchor": "end" }, `${xm.label} per binder (log scale)`),
    steps.length > 1 ? svg("path", { d: `M${steps.map((p) => p.join(",")).join("L")}`, class: "ev-frontier" }) : null,
    placeLabels(points.map((p) => ({ ...p, cx: x(p.x), cy: y(p.y), text: pointLabel(p.arm) })), width - right).map((p) =>
      svg("g", { class: `ev-point ${harnessClass(p.arm)}` },
        svg("title", {}, tooltip(p.arm, ["score", xKey, "precision"])),
        Math.abs(p.ly - p.cy) > 2 ? svg("line", { x1: p.cx, y1: p.cy, x2: p.lx + (p.anchor === "start" ? -3 : 3), y2: p.ly - 4, class: "ev-leader" }) : null,
        svg("circle", { cx: p.cx, cy: p.cy, r: 5.5 }),
        svg("text", { x: p.lx, y: p.ly, class: "ev-point-label", "text-anchor": p.anchor }, p.text))));
  return card(chart);
}

function versionLayout(versions) {
  const children = new Map(versions.map((v) => [v.name, []]));
  for (const v of versions) if (v.parent) children.get(v.parent)?.push(v);
  const place = new Map();
  let rows = 0;
  const walk = (v, col, row) => {
    place.set(v.name, { col, row });
    children.get(v.name).forEach((child, i) => walk(child, col + 1, i ? ++rows : row));
  };
  versions.filter((v) => !v.parent).forEach((root, i) => walk(root, 0, i ? ++rows : 0));
  return { place, rows: rows + 1, cols: Math.max(...[...place.values()].map((p) => p.col)) + 1 };
}

function delta(metric, value, parent) {
  if (value == null || parent == null) return null;
  const diff = value - parent;
  if (Math.abs(diff) < 1e-9) return h("span", { class: "ev-delta" }, "±0");
  const good = metric.better === "higher" ? diff > 0 : diff < 0;
  const text = metric.max ? `${diff > 0 ? "+" : "−"}${Math.round(Math.abs(diff) * 100)} pts` : `${diff > 0 ? "+" : "−"}${metric.format(Math.abs(diff))}`;
  return h("span", { class: `ev-delta ${good ? "good" : "bad"}` }, text);
}

function versionNode(v, parent) {
  return h("button", { type: "button", class: "card ev-node", onclick: () => openVersion(v.name) },
    h("div", { class: "ev-node-top" }, h("span", { class: "ev-version-name mono" }, v.name), v.production ? h("span", { class: "badge badge-good" }, "production") : null, h("span", { class: "ev-node-open small" }, "Details")),
    h("div", { class: "ev-node-title" }, v.title || v.name),
    h("div", { class: "ev-node-metrics" }, v.metrics
      ? ["score", "precision", "usd_per_binder"].map((key) => {
        const m = METRIC[key];
        return h("div", {}, h("span", { class: "stat-label" }, m.label),
          h("span", { class: "ev-version-value" }, v.metrics[key] == null ? "n/a" : m.format(v.metrics[key]), delta(m, v.metrics[key], parent?.metrics?.[key])));
      })
      : h("span", { class: "muted small ev-unrun" }, "Not run on this dataset yet.")));
}

function versionTree(versions) {
  const byName = new Map(versions.map((v) => [v.name, v]));
  const { place, rows, cols } = versionLayout(versions);
  const W = 236, H = 140, GX = 44, GY = 16;
  const pos = (name) => ({ x: place.get(name).col * (W + GX), y: place.get(name).row * (H + GY) });
  const width = cols * (W + GX) - GX, height = rows * (H + GY) - GY;
  const links = versions.filter((v) => v.parent && place.has(v.parent)).map((v) => {
    const a = pos(v.parent), b = pos(v.name);
    const x1 = a.x + W, y1 = a.y + H / 2, x2 = b.x, y2 = b.y + H / 2, mid = x1 + GX / 2;
    if (y1 === y2) return svg("path", { d: `M${x1},${y1}H${x2}`, class: "ev-link" });
    return svg("path", { d: `M${x1},${y1}H${mid - 8}Q${mid},${y1} ${mid},${y1 + 8}V${y2 - 8}Q${mid},${y2} ${mid + 8},${y2}H${x2}`, class: "ev-link" });
  });
  const scroller = h("div", { class: "ev-tree-scroll" },
    h("div", { class: "ev-tree", style: `width:${width}px;height:${height}px` },
      svg("svg", { class: "ev-tree-links", width, height, viewBox: `0 0 ${width} ${height}` }, links),
      versions.map((v) => {
        const { x, y } = pos(v.name);
        return h("div", { class: "ev-tree-slot", style: `left:${x}px;top:${y}px;width:${W}px;height:${H}px` }, versionNode(v, byName.get(v.parent)));
      })));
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

function datasetCard(bench, info) {
  const d = bench.dataset;
  const here = info?.versions.find((v) => v.name === info.current);
  const pct = (v) => (v == null ? "not run" : `${Math.round(v * 100)}%`);
  const tagBadge = (tag) => h("span", { class: `badge ${tag === "latest" ? "badge-good" : "badge-warn"}`,
    title: tag === "saturated" ? `The best agent scores ${Math.round(SATURATED * 100)}% or more on this version's holdout` : "The newest benchmark" }, tag === "latest" ? "Latest" : "Saturated");
  const picker = info && info.versions.length > 1
    ? h("select", { class: "ev-dataset-select", "aria-label": "Dataset version", onchange: (e) => chooseDataset(e.target.value) },
      info.versions.slice().reverse().map((v) => h("option", { value: v.name, selected: v.name === info.current },
        [`Dataset ${v.name}`, ...versionTags(v, info)].join(" · "))))
    : null;
  return h("div", { class: "card card-pad ev-dataset" },
    h("div", {}, h("span", { class: "stat-label" }, "Benchmark dataset"),
      h("div", { class: "ev-dataset-name" }, picker ?? (d ? `Dataset ${d.name}` : "Not frozen"),
        !picker && here ? versionTags(here, info).map(tagBadge) : null,
        d && !d.matches ? h("span", { class: "badge badge-bad" }, "files changed since the freeze") : null)),
    h("dl", { class: "meta" },
      here && bench.split === "holdout" ? meta("Best agent", here.best_agent ? `${here.best_agent.label} ${pct(here.best_agent.score)}` : "not run") : null,
      here && bench.split === "holdout" ? meta("Haiku baseline", pct(here.baseline)) : null,
      meta("Split", bench.split === "holdout" ? "Holdout (benchmark)" : "Dev (tuning)"),
      meta("Binders", bench.binders), meta("Expected issues", bench.expected),
      d ? meta("Frozen", d.frozen) : null, d ? meta("Fingerprint", h("span", { class: "mono" }, d.fingerprint)) : null));
}

function legend(bench) {
  const swatch = (cls, text) => h("span", {}, h("span", { class: `ev-swatch ${cls}` }), text);
  return h("div", { class: "ev-legend small muted" },
    swatch("h-oracle", "Oracle on Haiku"), swatch("h-claude", "Native Claude"), swatch("h-codex", "Native Codex"),
    swatch("baseline", bench.baseline ? "Baseline: Native Claude on Haiku 5.5" : "Haiku baseline not run yet"));
}

const SATURATED = 0.95;

function versionTags(v, info) {
  return [v.name === info.latest ? "latest" : null, v.best_agent && v.best_agent.score >= SATURATED ? "saturated" : null].filter(Boolean);
}

const DATASET_COLORS = ["#4f46e5", "#f47230", "#00b894", "#d946ef", "#0ea5e9", "#ca8a04"];

function progressChart(bench, info) {
  const names = bench.versions.map((v) => v.name);
  const datasets = info.versions.map((d, i) => ({ ...d, color: DATASET_COLORS[i % DATASET_COLORS.length] }));
  const here = datasets.find((d) => d.name === info.current);
  const width = Math.max(640, (document.querySelector("#content")?.clientWidth ?? 1500) - 110), height = 240, left = 44, right = 130, top = 14, bottom = 40;
  const slot = (width - left - right) / names.length;
  const values = [...datasets.flatMap((d) => d.progress.map((p) => p.score)), ...(here?.baselines ?? []).map((b) => b.score)].filter((v) => v != null);
  const low = Math.max(0, Math.floor((Math.min(1, ...values) - 0.05) * 10) / 10);
  const ticks = Array.from({ length: Math.round((1 - low) / 0.1) + 1 }, (_, i) => Math.round((low + i * 0.1) * 10) / 10)
    .filter((v, i, all) => all.length <= 6 || i % 2 === (all.length - 1) % 2);
  const x = (i) => left + slot * (i + 0.5);
  const y = (v) => top + ((1 - v) / (1 - low || 1)) * (height - top - bottom);
  const production = new Set(datasets.flatMap((d) => d.progress.filter((p) => p.production).map((p) => p.version)));
  const lines = datasets.map((d) => {
    const byVersion = new Map(d.progress.map((p) => [p.version, p]));
    const runs = [];
    names.forEach((name, i) => {
      if (!byVersion.has(name)) runs.push(null);
      else (runs.at(-1) ? runs.at(-1) : runs[runs.push([]) - 1]).push([x(i), y(byVersion.get(name).score)]);
    });
    const current = d.name === info.current;
    return svg("g", { class: "ev-progress-series", style: `--series:${d.color}`, "data-current": current ? "1" : null },
      runs.filter(Boolean).filter((r) => r.length > 1).map((r) => svg("path", { d: `M${r.map((p) => p.join(",")).join("L")}`, class: "ev-progress-line", "stroke-width": current ? 2.5 : 1.75 })),
      names.flatMap((name, i) => byVersion.has(name) ? [svg("g", {},
        svg("title", {}, `${name} on dataset ${d.name}\nScore: ${pct(byVersion.get(name).score)}\nWeighted recall: ${pct(byVersion.get(name).weighted_recall)}\nFalse positives per binder: ${byVersion.get(name).false_positives_per_binder?.toFixed(2) ?? "n/a"}\nCost per binder: ${byVersion.get(name).usd_per_binder != null ? `$${byVersion.get(name).usd_per_binder.toFixed(2)}` : "n/a"}`),
        production.has(name) ? svg("circle", { cx: x(i), cy: y(byVersion.get(name).score), r: 9, class: "ev-progress-ring" }) : null,
        svg("circle", { cx: x(i), cy: y(byVersion.get(name).score), r: current ? 5.5 : 4.5, class: "ev-progress-dot" }))] : []));
  });
  let lastLabel = -Infinity;
  const baselines = (here?.baselines ?? []).slice().sort((a, b) => b.score - a.score).map((b) => {
    const ly = Math.max(y(b.score) + 4, lastLabel + 13);
    lastLabel = ly;
    return svg("g", { class: "ev-baseline" },
      svg("title", {}, `${b.label}: ${pct(b.score)} on dataset ${info.current}`),
      svg("line", { x1: left, x2: width - right, y1: y(b.score), y2: y(b.score) }),
      svg("text", { x: width - right + 6, y: ly, class: "ev-progress-baseline-label" }, `${b.label.split(" · ").pop()} ${pct(b.score)}`));
  });
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, width, height, class: "ev-chart ev-progress-chart", role: "img", "aria-label": "Holdout score by agent version, one line per dataset" },
    ticks.map((v) => svg("g", {},
      svg("line", { x1: left, x2: width - right, y1: y(v), y2: y(v), class: v > low ? "ev-grid-line" : "ev-axis" }),
      svg("text", { x: left - 6, y: y(v) + 3.5, class: "ev-axis-label", "text-anchor": "end" }, pct(v)))),
    names.map((name, i) => svg("text", { x: x(i), y: height - bottom + 16, class: "ev-axis-label ev-progress-tick", "text-anchor": "middle" }, name)),
    names.map((name, i) => production.has(name) ? svg("text", { x: x(i), y: height - bottom + 29, class: "ev-axis-label", "text-anchor": "middle" }, "production") : null),
    baselines, lines);
  const swatch = (color, text) => h("span", {}, h("span", { class: "ev-swatch", style: `background:${color}` }), text);
  return h("section", { class: "card card-pad ev-metric ev-progress" },
    h("div", { class: "ev-metric-head" }, h("h3", {}, "Progress by agent version"), h("span", { class: "muted small" }, "holdout score, higher is better")),
    h("p", { class: "muted small ev-note" }, "Agent versions in release order, one line per dataset version, with a point only where that version was run on that dataset. Dashed lines are the native baselines on the selected dataset."),
    h("div", { class: "ev-legend small muted" }, datasets.map((d) => swatch(d.color, `Dataset ${d.name}${d.name === info.current ? " (selected)" : ""}`)),
      h("span", {}, h("span", { class: "ev-swatch baseline" }), "Native baseline")),
    chart);
}

const ARM_COLUMNS = ["Score", "Weighted recall", "Precision", "False positives", "Severity accuracy", "Cost / binder", "Latency / binder"];

function armStats(arm) {
  const m = arm.metrics;
  const fmt = (key) => (m[key] == null ? "n/a" : METRIC[key].format(m[key]));
  const fp = m.false_positives == null ? "n/a" : String(Math.round(m.false_positives * 10) / 10);
  const perBinder = m.false_positives_per_binder == null ? null : h("span", { class: "muted small" }, ` (${m.false_positives_per_binder.toFixed(1)}/binder)`);
  return [fmt("score"), fmt("weighted_recall"), fmt("precision"), [fp, perBinder], fmt("severity_accuracy"), fmt("usd_per_binder"), fmt("seconds_per_binder")]
    .map((value, i) => h("span", { class: `ev-cell${i === 0 ? " ev-cell-score" : ""}` }, value));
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

function triedSection(trace) {
  if (!trace) return h("p", { class: "muted small" }, "No saved session for this binder.");
  return h("details", { class: "ev-tried" },
    h("summary", {}, h("strong", {}, "What it tried"), h("span", { class: "muted small" }, ` ${trace.usage.calls.length || trace.usage.num_turns || 0} model calls, ${trace.steps.length} tool calls. Tool inputs and outputs, reasoning and the final answer.`)),
    h("div", { class: "ev-tried-body" }, factLine(trace), trajectory(trace), verificationCard(trace), answerCard(trace),
      h("details", { class: "ev-inputs" }, h("summary", {}, "Model inputs"), inputsCard(trace))));
}

async function caseDetail(run, binder) {
  const [result, trace] = await Promise.all([api.runCase(run.run, run.model, binder), agentApi.trace(run.run, run.model, binder).catch(() => null)]);
  return h("div", { class: "ev-case" }, caseVerdict(result), triedSection(trace),
    h("p", { class: "ev-case-links small" }, h("a", { href: binderHash(binder) }, "Open binder"), trace ? h("a", { href: traceHash(run.run, run.model, binder) }, "Full trace page") : null));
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
  const m = arm.metrics;
  const draw = () => {
    body.replaceChildren(
      h("p", { class: "muted small ev-arm-extra" }, [
        m.f1 != null ? `F1 ${pct(m.f1)}` : null, m.top_blocker_first != null ? `Top tier first ${pct(m.top_blocker_first)}` : null,
        m.severity_mean_error != null ? `Mean tier error ${m.severity_mean_error.toFixed(2)}` : null,
        arm.runs.length > 1 ? `Averaged over ${arm.runs.length} runs` : null].filter(Boolean).join(" · ")),
      h("div", { class: "ev-runs" }, h("span", { class: "stat-label" }, arm.runs.length > 1 ? "Runs" : "Run"),
        h("div", { class: "segmented seg-sm", role: "group", "aria-label": "Run" }, arm.runs.map((r) => h("button", {
          type: "button", class: r === current ? "active" : null, title: r.judge ? `judge ${r.judge}` : null,
          onclick: () => { current = r; open = null; setRoute(r.run, r.model); draw(); } }, r.run))),
        h("span", { class: "muted small" }, [`${current.binders} of ${bench.binders} binders`, current.complete ? null : "partial", `score ${pct(current.score)}`].filter(Boolean).join(" · "))),
      h("div", { class: "table-card ev-cases-wrap" }, casesTable(current, open)));
    open = null;
  };
  draw();
  return body;
}

function armCard(arm, bench, route, startOpen) {
  const card = h("section", { class: `ev-arm ${harnessClass(arm)}`, id: `arm-${arm.key}` });
  const caret = h("span", { class: "ev-caret", "aria-hidden": "true" });
  const head = h("button", { type: "button", class: "ev-arm-head", "aria-expanded": "false" },
    h("div", { class: "ev-arm-name" }, caret, h("span", { class: "ev-swatch" }), h("div", {}, h("strong", {}, arm.version ? arm.label : modelOf(arm)),
      h("div", { class: "muted small" }, `${arm.harness} · ${arm.runs.length} run${arm.runs.length === 1 ? "" : "s"}${arm.complete ? "" : " · partial"}`))),
    armStats(arm));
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
  return [
    h("h2", { class: "ev-section" }, "Agents and baselines"),
    h("p", { class: "muted small ev-section-note" }, "Open an arm for its runs and a per-binder table. Open a binder for what it got right and wrong, and what it tried."),
    route.run && !target ? h("p", { class: "notice notice-warn" }, `Run ${route.run} is not in this dataset's ${bench.split} results. Pick the other split or dataset.`) : null,
    bench.arms.length ? h("div", { class: "card ev-arms" },
      h("div", { class: "ev-arm-columns", role: "row" }, h("span", {}, "Agent or baseline"), ARM_COLUMNS.map((c) => h("span", { class: "ev-cell" }, c))),
      bench.arms.map((arm) => armCard(arm, bench, route, arm === target)))
      : h("p", { class: "muted" }, "No graded runs on this dataset yet."),
  ];
}

async function evalsIndex() {
  const route = { run: state.runId, model: state.runModel, binder: state.runBinder };
  if (route.run) {
    const run = (await api.runs()).find((row) => row.id === route.run);
    if (run?.split && SPLIT_VALUES.includes(run.split) && !state.evalRouted) state.evalSplit = run.split;
  }
  state.evalRouted = Boolean(route.run);
  const split = state.evalSplit ?? "holdout";
  const [bench, history] = await Promise.all([evalApi.benchmark(split), fetchJson("/api/datasets", true)]);
  const setSplit = (value) => { state.evalSplit = value; setRoute(); state.runId = state.runModel = state.runBinder = null; render(); };
  return h("div", { class: "page-inner ev-page" },
    h("header", { class: "page-head ev-head" },
      h("div", {}, h("h1", {}, "Evaluations"), h("p", { class: "muted" }, "Each agent version and native baseline on the frozen benchmark. Several runs of one arm average into one point.")),
      h("div", { class: "segmented", role: "group", "aria-label": "Split" },
        [["holdout", "Holdout"], ["dev", "Dev"]].map(([value, label]) => h("button", { type: "button", class: split === value ? "active" : null, onclick: () => setSplit(value) }, label)))),
    datasetCard(bench, history),
    progressChart(bench, history),
    armsSection(bench, route),
    h("h2", { class: "ev-section" }, "Compare arms"),
    legend(bench),
    h("div", { class: "ev-grid ev-grid-metrics" }, EVAL_METRICS.map((m) => metricChart(m, bench.arms, bench.baseline))),
    h("h2", { class: "ev-section" }, "Performance against cost"),
    h("div", { class: "ev-grid ev-grid-wide" }, tradeoffChart("usd_per_binder", bench.arms), tradeoffChart("seconds_per_binder", bench.arms)),
    h("h2", { class: "ev-section" }, "Agent versions"),
    h("p", { class: "muted small ev-section-note" }, "Each version branches from its parent: v3.1 and v3.2 both build on v3. Numbers use Haiku 5.5 on this split, with the change from the parent. Open a version for its prompt, context, tools and skills."),
    versionTree(bench.versions));
}

// The Evaluations landing page: dataset, metric charts per arm against the Haiku baseline, score against cost and
// latency, and the agent version tree with a details dialog.
// Data: /api/evals?split=, /api/agents/<name>, /api/runs.

const pct = (v) => `${Math.round(v * 100)}%`;
const EVAL_METRICS = [
  { key: "score", label: "Score", note: "F2 of precision and recall weighted by tier (P0 8, P1 4, P2 2, P3 1), with half credit for a severity one class off. A miss counts four times a false alarm.", format: pct, max: 1, better: "higher" },
  { key: "recall", label: "Recall", note: "Share of the answer key's issues found, each counted once. Misses are false negatives.", format: pct, max: 1, better: "higher" },
  { key: "precision", label: "Precision", note: "Share of reported issues that are real: in the key, or judged valid. The rest are false positives.", format: pct, max: 1, better: "higher" },
  { key: "severity_accuracy", label: "Severity accuracy", note: "Share of found issues reported at the key's tier, pooled over every found issue. An arm that found nothing has no bar.", format: pct, max: 1, better: "higher" },
  { key: "usd_per_binder", label: "Cost", note: "Dollars per binder, extraction included. Terra is priced at the API list price.", format: (v) => `$${v.toFixed(2)}`, better: "lower" },
  { key: "seconds_per_binder", label: "Latency", note: "Wall-clock seconds per binder.", format: (v) => `${Math.round(v)}s`, better: "lower" },
];
const METRIC = Object.fromEntries([...EVAL_METRICS,
  { key: "severity_mean_error", label: "Mean tier error", format: (v) => `${v.toFixed(2)} tiers` },
  { key: "top_blocker_first", label: "Top tier first", format: pct },
].map((m) => [m.key, m]));
const HARNESS_SHORT = { "claude -p": "claude -p", "Codex CLI": "Codex" };
const HARNESS_CLASS = { Oracle: "oracle", "claude -p": "claude", "Codex CLI": "codex" };
const harnessClass = (arm) => `h-${HARNESS_CLASS[arm.harness] ?? "other"}`;
const armName = (arm) => (arm.version ? arm.version : arm.label.split(" (")[0]);
const family = (arm) => armName(arm).replace(/ [\d.]+$/, "");
const tickName = (arm, arms) => (arm.version || arms.filter((a) => !a.version && family(a) === family(arm)).length > 1 ? armName(arm) : family(arm));
const armSub = (arm) => (arm.version ? arm.label.split(" · ")[1] ?? "" : HARNESS_SHORT[arm.harness] ?? arm.harness);

const pointLabel = (arm) => (arm.version && armSub(arm) === "Haiku 5.5" ? arm.version : `${armName(arm)} ${armSub(arm)}`);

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
        svg("text", { x: x + bar / 2, y: height - 20, class: "ev-tick" }, tickName(arm, rows)),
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

function datasetCard(bench) {
  const d = bench.dataset;
  return h("div", { class: "card card-pad ev-dataset" },
    h("div", {}, h("span", { class: "stat-label" }, "Benchmark dataset"),
      h("div", { class: "ev-dataset-name" }, d ? `Dataset ${d.name}` : "Not frozen",
        d && !d.matches ? h("span", { class: "badge badge-bad" }, "files changed since the freeze") : null)),
    h("dl", { class: "meta" },
      meta("Split", bench.split === "holdout" ? "Holdout (benchmark)" : "Dev (tuning)"),
      meta("Binders", bench.binders), meta("Expected issues", bench.expected),
      d ? meta("Frozen", d.frozen) : null, d ? meta("Fingerprint", h("span", { class: "mono" }, d.fingerprint)) : null));
}

const RUN_STATUS = {
  complete: ["badge-good", "Complete", "Every arm graded every binder it asked for."],
  running: ["badge-warn", "Running", "Files changed in the last 15 minutes."],
  incomplete: ["badge-bad", "Incomplete", "Failed or stopped: some binders were never audited or graded."],
  live: ["badge-outline", "Live chat", "Chat turns, not graded."],
};

function runStatus(status) {
  const [cls, label, note] = RUN_STATUS[status] ?? ["badge-outline", status ?? "unknown", ""];
  return h("span", { class: `badge ${cls}`, title: note }, label);
}

function runRows(runs) {
  return h("table", { class: "table" },
    h("thead", {}, h("tr", {}, ["Run", "Status", "Split", "Arms", "Graded"].map((c) => h("th", {}, c)))),
    h("tbody", {}, runs.map((run) => h("tr", { class: `clickable${run.status === "incomplete" ? " ev-run-failed" : ""}`, onclick: () => (location.hash = runHash(run.id)) },
      h("td", { class: "mono" }, run.id), h("td", {}, runStatus(run.status)), h("td", {}, run.split ?? "n/a"),
      h("td", {}, run.models.map((m) => m.name).join(", ")),
      h("td", {}, run.models.map((m) => `${m.graded}/${m.requested}`).join(", "))))));
}

function legend(bench) {
  const swatch = (cls, text) => h("span", {}, h("span", { class: `ev-swatch ${cls}` }), text);
  return h("div", { class: "ev-legend small muted" },
    swatch("h-oracle", "Oracle agent (Haiku 5.5 unless labelled)"), swatch("h-claude", "Native claude -p"), swatch("h-codex", "Native Codex CLI"),
    swatch("baseline", bench.baseline ? "Haiku 5.5 baseline (claude -p)" : "Haiku baseline not run yet"));
}

const SATURATED = 0.95;

function benchmarkHistory(info) {
  if (!info || info.versions.length < 2) return null;
  const pct = (v) => (v == null ? "not run" : `${Math.round(v * 100)}%`);
  return h("section", { class: "card card-pad ev-history" },
    h("div", { class: "ev-history-head" }, h("h2", {}, "Benchmark versions"),
      h("p", { class: "muted small" }, `When the best agent passes ${Math.round(SATURATED * 100)}% on a version's holdout, the next version adds harder binders. Pick one to see its runs.`)),
    h("ol", { class: "ev-history-list" }, info.versions.map((v) => {
      const saturated = v.best_agent && v.best_agent.score >= SATURATED;
      return h("li", { class: `ev-history-item${v.name === info.current ? " current" : ""}` },
        h("button", { type: "button", onclick: () => chooseDataset(v.name), disabled: v.name === info.current },
          h("div", { class: "ev-history-name" }, `Dataset ${v.name}`,
            saturated ? h("span", { class: "badge badge-warn", title: "The best agent is at or above the saturation line" }, "Saturated")
              : v.name === info.latest ? h("span", { class: "badge badge-good" }, "Current benchmark") : null),
          h("div", { class: "small muted" }, `${v.binders} holdout binders, ${v.expected} issues${v.frozen ? `, frozen ${v.frozen}` : ""}`),
          h("dl", { class: "meta" },
            meta("Best agent", v.best_agent ? `${v.best_agent.label} ${pct(v.best_agent.score)}` : "not run"),
            meta("Haiku baseline", pct(v.baseline)))));
    })));
}

async function evalsIndex(runs) {
  const split = state.evalSplit ?? "holdout";
  const [bench, history] = await Promise.all([evalApi.benchmark(split), fetchJson("/api/datasets", true)]);
  const current = runs.filter((run) => !run.legacy);
  const archived = runs.filter((run) => run.legacy);
  const setSplit = (value) => { state.evalSplit = value; render(); };
  return h("div", { class: "page-inner ev-page" },
    h("header", { class: "page-head ev-head" },
      h("div", {}, h("h1", {}, "Evaluations"), h("p", { class: "muted" }, "Each agent version and native baseline on the frozen benchmark. Several runs of one arm average into one point.")),
      h("div", { class: "segmented", role: "group", "aria-label": "Split" },
        [["holdout", "Holdout"], ["dev", "Dev"]].map(([value, label]) => h("button", { type: "button", class: split === value ? "active" : null, onclick: () => setSplit(value) }, label)))),
    benchmarkHistory(history),
    datasetCard(bench),
    legend(bench),
    h("div", { class: "ev-grid ev-grid-metrics" }, EVAL_METRICS.map((m) => metricChart(m, bench.arms, bench.baseline))),
    h("h2", { class: "ev-section" }, "Performance against cost"),
    h("div", { class: "ev-grid ev-grid-wide" }, tradeoffChart("usd_per_binder", bench.arms), tradeoffChart("seconds_per_binder", bench.arms)),
    h("h2", { class: "ev-section" }, "Agent versions"),
    h("p", { class: "muted small ev-section-note" }, "Each version branches from its parent: v3.1 and v3.2 both build on v3. Numbers use Haiku 5.5 on this split, with the change from the parent. Open a version for its prompt, context, tools and skills."),
    versionTree(bench.versions),
    h("h2", { class: "ev-section" }, "Runs on this dataset"),
    current.length ? h("div", { class: "card table-card" }, runRows(current)) : h("p", { class: "muted" }, "No runs yet on the current binders."),
    archived.length ? h("details", { class: "ev-archive" }, h("summary", {}, `Archived runs on retired binders (${archived.length})`),
      h("div", { class: "card table-card" }, runRows(archived))) : null);
}

// The Evaluations landing page: dataset, headline metrics per arm against the Haiku baseline, and version cards.
// Data: /api/evals?split=, /api/runs.

const EVAL_METRICS = [
  { key: "score", label: "Score", note: "Share of the answer key found, weighted by tier: P0 8, P1 4, P2 2, P3 1.", format: (v) => `${Math.round(v * 100)}%`, max: 1, better: "higher" },
  { key: "top_blocker_first", label: "Top blocker first", note: "Binders where the first issue reported is one of the most urgent in the key.", format: (v) => `${Math.round(v * 100)}%`, max: 1, better: "higher" },
  { key: "false_positives_per_binder", label: "False positives", note: "Reported issues the judge found no basis for, per binder.", format: (v) => v.toFixed(1), better: "lower" },
  { key: "usd_per_binder", label: "Cost", note: "Dollars per binder, extraction included. Terra is priced at the API list price.", format: (v) => `$${v.toFixed(2)}`, better: "lower" },
  { key: "seconds_per_binder", label: "Latency", note: "Wall-clock seconds per binder.", format: (v) => `${Math.round(v)}s`, better: "lower" },
];

const evalApi = { benchmark: (split) => fetchJson(`/api/evals?split=${split}`, true) };

function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) if (value != null) el.setAttribute(key, value);
  el.append(...children.flat().filter(Boolean));
  return el;
}

function metricChart(metric, arms, baseline) {
  const rows = arms.filter((arm) => arm.metrics[metric.key] != null);
  const base = baseline?.metrics[metric.key];
  const top = metric.max ?? (Math.max(...rows.map((arm) => arm.metrics[metric.key]), base ?? 0) * 1.15 || 1);
  const width = 360, height = 170, left = 8, bottom = 36, plot = height - bottom - 14;
  const slot = (width - left * 2) / Math.max(rows.length, 1);
  const bar = Math.min(34, slot * 0.6);
  const y = (v) => 14 + plot - (v / top) * plot;
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, class: "ev-chart", role: "img", "aria-label": `${metric.label} by agent` },
    svg("line", { x1: left, x2: width - left, y1: y(0), y2: y(0), class: "ev-axis" }),
    rows.map((arm, i) => {
      const value = arm.metrics[metric.key];
      const x = left + slot * i + (slot - bar) / 2;
      return svg("g", { class: `ev-bar ${arm.kind === "agent" ? "agent" : "native"}` },
        svg("title", {}, `${arm.label}: ${metric.format(value)}${arm.runs.length > 1 ? ` (mean of ${arm.runs.length} runs)` : ""}`),
        svg("rect", { x, y: y(value), width: bar, height: Math.max(1, y(0) - y(value)), rx: 4 }),
        svg("text", { x: x + bar / 2, y: y(value) - 5, class: "ev-value" }, metric.format(value)),
        svg("text", { x: x + bar / 2, y: height - 20, class: "ev-tick" }, arm.version ?? arm.label.split(" (")[0]),
        arm.version ? svg("text", { x: x + bar / 2, y: height - 7, class: "ev-tick ev-sub" }, arm.label.split(" · ")[1] ?? "") : null);
    }),
    base != null ? svg("g", { class: "ev-baseline" },
      svg("title", {}, `Haiku 5.5 baseline: ${metric.format(base)}`),
      svg("line", { x1: left, x2: width - left, y1: y(base), y2: y(base) })) : null);
  return h("section", { class: "card card-pad ev-metric" },
    h("div", { class: "ev-metric-head" }, h("h3", {}, metric.label),
      h("span", { class: "muted small" }, metric.better === "higher" ? "higher is better" : "lower is better",
        base != null ? h("span", { class: "ev-base-chip" }, `baseline ${metric.format(base)}`) : null)),
    h("p", { class: "muted small ev-note" }, metric.note),
    rows.length ? chart : h("div", { class: "ev-empty" }, "No graded runs on this dataset yet."));
}

function delta(metric, value, parent) {
  if (value == null || parent == null) return null;
  const diff = value - parent;
  if (Math.abs(diff) < 1e-9) return h("span", { class: "ev-delta" }, "±0");
  const good = metric.better === "higher" ? diff > 0 : diff < 0;
  const text = metric.max ? `${diff > 0 ? "+" : "−"}${Math.round(Math.abs(diff) * 100)} pts` : `${diff > 0 ? "+" : "−"}${metric.format(Math.abs(diff))}`;
  return h("span", { class: `ev-delta ${good ? "good" : "bad"}` }, text);
}

function versionCards(versions) {
  const byName = new Map(versions.map((v) => [v.name, v]));
  return h("div", { class: "ev-versions" }, versions.map((v) => {
    const parent = v.parent ? byName.get(v.parent) : null;
    return h("article", { class: "card ev-version" },
      h("div", { class: "ev-version-top" }, h("span", { class: "ev-version-name mono" }, v.name), v.parent ? h("span", { class: "muted small" }, `from ${v.parent}`) : h("span", { class: "muted small" }, "first version")),
      h("h3", {}, v.title || v.name),
      h("p", { class: "ev-change" }, v.changes[0]),
      v.changes.length > 1 ? h("details", { class: "ev-more" }, h("summary", {}, `${v.changes.length - 1} more change${v.changes.length > 2 ? "s" : ""}`),
        h("ul", { class: "ev-changes" }, v.changes.slice(1).map((c) => h("li", {}, c)))) : null,
      h("div", { class: "ev-spacer" }),
      h("div", { class: "ev-features" },
        h("span", { class: "badge" }, `${v.tools} tools`),
        v.world_model ? h("span", { class: "badge" }, "world model") : null,
        v.skills.length ? h("span", { class: "badge" }, `${v.skills.length} skills`) : null,
        v.verify !== "none" ? h("span", { class: "badge" }, `verify: ${v.verify}`) : null,
        v.cite ? h("span", { class: "badge" }, "citations") : null),
      h("div", { class: "ev-version-metrics" }, v.metrics
        ? EVAL_METRICS.slice(0, 3).map((m) => h("div", { class: "stat" }, h("span", { class: "stat-label" }, m.label),
          h("span", { class: "ev-version-value" }, v.metrics[m.key] == null ? "n/a" : m.format(v.metrics[m.key]), delta(m, v.metrics[m.key], parent?.metrics?.[m.key]))))
        : h("span", { class: "muted small ev-unrun" }, "Not run on this dataset yet.")));
  }));
}

function datasetCard(bench) {
  const d = bench.dataset;
  return h("div", { class: "card card-pad ev-dataset" },
    h("div", {}, h("span", { class: "stat-label" }, "Benchmark dataset"),
      h("div", { class: "ev-dataset-name" }, d ? `Dataset ${d.name}` : "Not frozen",
        d ? h("span", { class: `badge ${d.matches ? "badge-good" : "badge-bad"}` }, d.matches ? "matches the freeze" : "files changed since the freeze") : null)),
    h("dl", { class: "meta" },
      meta("Split", bench.split === "holdout" ? "Holdout (benchmark)" : "Dev (tuning)"),
      meta("Binders", bench.binders), meta("Expected findings", bench.expected),
      d ? meta("Frozen", d.frozen) : null, d ? meta("Fingerprint", h("span", { class: "mono" }, d.fingerprint)) : null));
}

function runRows(runs) {
  return h("table", { class: "table" },
    h("thead", {}, h("tr", {}, ["Run", "Split", "Arms", "Graded"].map((c) => h("th", {}, c)))),
    h("tbody", {}, runs.map((run) => h("tr", { class: "clickable", onclick: () => (location.hash = runHash(run.id)) },
      h("td", { class: "mono" }, run.id), h("td", {}, run.split ?? "n/a"),
      h("td", {}, run.models.map((m) => m.name).join(", ")),
      h("td", {}, run.models.map((m) => `${m.graded}/${m.requested}`).join(", "))))));
}

async function evalsIndex(runs) {
  const split = state.evalSplit ?? "holdout";
  const bench = await evalApi.benchmark(split);
  const current = runs.filter((run) => !run.legacy);
  const archived = runs.filter((run) => run.legacy);
  const setSplit = (value) => { state.evalSplit = value; render(); };
  return h("div", { class: "page-inner" },
    h("header", { class: "page-head ev-head" },
      h("div", {}, h("h1", {}, "Evaluations"), h("p", { class: "muted" }, "Each agent version and native baseline on the frozen benchmark. Several runs of one arm average into one point.")),
      h("div", { class: "segmented", role: "group", "aria-label": "Split" },
        [["holdout", "Holdout"], ["dev", "Dev"]].map(([value, label]) => h("button", { type: "button", class: split === value ? "active" : null, onclick: () => setSplit(value) }, label)))),
    datasetCard(bench),
    h("div", { class: "ev-legend small muted" }, h("span", {}, h("span", { class: "ev-swatch agent" }), "Oracle agent"), h("span", {}, h("span", { class: "ev-swatch native" }), "Native CLI baseline"),
      h("span", {}, h("span", { class: "ev-swatch baseline" }), bench.baseline ? "Haiku 5.5 baseline (plain claude -p)" : "Haiku baseline not run yet")),
    h("div", { class: "ev-grid" }, EVAL_METRICS.map((m) => metricChart(m, bench.arms, bench.baseline))),
    h("h2", { class: "ev-section" }, "Agent versions"),
    h("p", { class: "muted small ev-section-note" }, "What each version changed, with its numbers on this split using Haiku 5.5 and the change from its parent."),
    versionCards(bench.versions),
    h("h2", { class: "ev-section" }, "Runs on this dataset"),
    current.length ? h("div", { class: "card table-card" }, runRows(current)) : h("p", { class: "muted" }, "No runs yet on the current binders."),
    archived.length ? h("details", { class: "ev-archive" }, h("summary", {}, `Archived runs on retired binders (${archived.length})`),
      h("div", { class: "card table-card" }, runRows(archived))) : null);
}

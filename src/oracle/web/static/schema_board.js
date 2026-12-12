const VERDICTS = {
  violated: ["Violated", "#b3261e"],
  satisfied: ["OK", "#2e7d4f"],
  not_applicable: ["N/A", "#8795a8"],
  planned: ["Not checked", "#8795a8"],
  checked: ["Checked", "#2e7d4f"],
};
const TIER_HINT = { P0: "#b3261e", P1: "#c2591b", P2: "#c98a00", P3: "#6b7a8c" };
const RULER_DAYS = { from: -36 * 30.4, to: 200 };

function statusBadge(key) {
  const [label, color] = VERDICTS[key];
  return h("span", { class: `sb-badge sb-${key}`, style: `--c:${color}` }, label);
}

function evidenceChips(entry) {
  return h("span", { class: "sb-evidence" }, entry.evidence.map((doc) => h("span", { class: "chip" }, doc)));
}

function requirementLine(entry, result, withEvidence = false) {
  const key = result ? result.verdict : entry.status;
  const tip = [entry.checks.join(", "), entry.fm.join(", "), `Evidence: ${entry.evidence.join(", ")}`, `Gate: ${entry.gate}`].filter(Boolean).join(" | ");
  return h("li", { class: `sb-line sb-line-${key}`, title: tip },
    h("div", { class: "sb-head" }, statusBadge(key), h("span", { class: "sb-statement" }, entry.statement),
      entry.ind_only ? flag("IND only", "ind") : null, h("span", { class: "sb-tier", style: `--c:${TIER_HINT[entry.tier]}` }, entry.tier)),
    h("div", { class: "sb-window small muted" }, entry.window_text, entry.condition ? ` · ${entry.condition}` : ""),
    result?.findings.length ? h("ul", { class: "sb-findings" }, result.findings.map((f) => h("li", {}, h("span", { class: "mono small" }, f.check), ` ${f.message}`))) : null,
    withEvidence ? h("div", { class: "small" }, evidenceChips(entry), entry.checks.length ? h("span", { class: "mono small muted" }, ` ${entry.checks.join(", ")}`) : null) : null);
}

function groupedLines(entries, groups) {
  return groups.map((group) => {
    const rows = entries.filter((e) => e.group === group);
    return rows.length ? h("div", { class: "sb-group" }, h("h5", {}, group), h("ul", { class: "sb-list" }, rows.map((e) => requirementLine(e)))) : null;
  });
}

function slotHeader(slot, extra) {
  return h("header", { class: "sb-card-head" },
    h("strong", {}, slot.label), h("span", { class: "chip" }, slot.cardinality),
    slot.generated ? null : h("span", { class: "chip sb-ungenerated", title: slot.note }, "not yet generated"),
    extra,
    h("div", { class: "small muted" }, `1572: ${slot.on_1572} · Tasks: ${slot.tasks}`),
    slot.note ? h("div", { class: "small muted" }, slot.note) : null);
}

function studyCards(entries, groups, resultOf) {
  return h("div", { class: "sb-cards" }, groups.map((group) => {
    const rows = entries.filter((e) => e.group === group);
    const tag = group === "FDA forms" ? flag("IND only", "ind") : null;
    return rows.length ? h("section", { class: "sb-card" }, h("header", { class: "sb-card-head" }, h("strong", {}, group), tag),
      h("ul", { class: "sb-list" }, rows.map((e) => requirementLine(e, resultOf?.(e), true)))) : null;
  }));
}

function ruler(entries) {
  const W = 1100, left = 330, right = 20, rowH = 24, top = 22;
  const rows = entries.filter((e) => e.applicable && ["recency", "valid_through"].includes(e.window?.kind) && e.applies_to);
  const order = entries.filter((e) => e.applicable && e.window?.kind === "order");
  const x = (day) => left + ((day - RULER_DAYS.from) / (RULER_DAYS.to - RULER_DAYS.from)) * (W - left - right);
  const height = top + rows.length * rowH + 28;
  const ticks = [];
  for (let m = -36; m <= 0; m += 6) ticks.push(m);
  const label = (e) => `${Array.isArray(e.applies_to) ? e.applies_to.length > 2 ? "Staff" : "Investigator" : e.group}: ${e.statement}${e.status === "planned" ? " (not checked)" : ""}`;
  const bars = rows.flatMap((e, i) => {
    const y = top + i * rowH, w = e.window, dash = e.status === "planned" ? "4 3" : null;
    const parts = [svg("text", { x: 6, y: y + 15, class: "tl-lane" }, label(e).slice(0, 56))];
    if (w.kind === "recency") {
      parts.push(svg("rect", { x: x(-w.months * 30.4), y: y + 4, width: x(0) - x(-w.months * 30.4), height: rowH - 10, fill: "#dbe8f5", stroke: "#2f6f9f", "stroke-dasharray": dash }),
        svg("text", { x: x(-w.months * 30.4) + 4, y: y + 15, class: "tl-axis", fill: "#1f4e79" }, `${w.months} months back from activation${w.unless ? ", unless the certificate prints an expiry" : ""}`));
    }
    if (w.warn_days) {
      parts.push(svg("rect", { x: x(0), y: y + 4, width: x(w.warn_days) - x(0), height: rowH - 10, fill: "#fff3d9", stroke: "#c98a00", "stroke-dasharray": dash }));
      if (w.kind === "valid_through") parts.push(svg("path", { d: `M${x(0)},${y + 3} l7,${(rowH - 6) / 2} l-7,${(rowH - 6) / 2} l-7,-${(rowH - 6) / 2} z`, fill: "#2e7d4f" }),
        svg("text", { x: x(0) - 12, y: y + 15, class: "tl-axis", "text-anchor": "end", fill: "#2e7d4f" }, "expiry on or after activation"),
        svg("text", { x: x(w.warn_days) + 4, y: y + 15, class: "tl-axis", fill: "#8a6100" }, `warning to +${w.warn_days}d`));
    }
    return parts;
  });
  const chart = svg("svg", { viewBox: `0 0 ${W} ${height}`, class: "tl-svg", role: "img", "aria-label": "Timeline of obligations relative to activation" },
    svg("rect", { x: left, y: top - 6, width: W - left - right, height: rows.length * rowH + 6, fill: "#f6f8fa" }),
    ticks.map((m) => [svg("line", { x1: x(m * 30.4), x2: x(m * 30.4), y1: top - 6, y2: top + rows.length * rowH, stroke: "#e3e7ec" }), svg("text", { x: x(m * 30.4), y: height - 6, class: "tl-axis", "text-anchor": "middle" }, m === 0 ? "" : `${m} mo`)]),
    svg("line", { x1: x(0), x2: x(0), y1: top - 10, y2: top + rows.length * rowH, stroke: "#1f4e79", "stroke-width": 1.8 }),
    svg("text", { x: x(0), y: height - 6, class: "tl-axis", "text-anchor": "middle", fill: "#1f4e79" }, "activation"),
    bars);
  const arrow = (side) => (side.includes("start") ? "delegation start" : side.includes("authorized") ? "PI authorization" : side.includes("approval") ? "IRB approval" : "training");
  return h("div", {}, h("div", { class: "tl-wrap" }, chart),
    h("ul", { class: "sb-order" }, order.map((e) => h("li", {}, statusBadge(e.status), h("span", {}, ` ${arrow(e.window.earlier)} `), h("strong", {}, "on or before"), h("span", {}, ` ${arrow(e.window.later)}`), h("span", { class: "small muted" }, ` · ${e.statement}`)))));
}

function schemaBoard(profile) {
  const catalog = profile.catalog;
  const live = catalog.requirements.filter((e) => e.applicable);
  const roleEntries = live.filter((e) => Array.isArray(e.applies_to));
  const studyEntries = live.filter((e) => typeof e.applies_to === "string");
  const diagram = h("div", {});
  let drawn = false;
  const details = h("details", { class: "sb-diagram" }, h("summary", { class: "small" }, "Relationship diagram of the typed classes"));
  details.addEventListener("toggle", () => { if (details.open && !drawn) { drawn = true; diagram.append(schemaView(profile)); } });
  details.append(diagram);
  return h("div", { class: "sb" },
    h("p", { class: "sb-counts" }, h("strong", {}, `${catalog.counts.checked} requirements checked`), `, ${catalog.counts.planned} planned (not checked yet). `,
      h("span", { class: "muted" }, `Covering ${catalog.counts.checks} verifier rules. Windows: warning ${catalog.defaults.warning_days} days, CV ${catalog.defaults.cv_max_age_months} months, GCP ${catalog.defaults.gcp_validity_months} months.`)),
    h("h3", {}, "Site roles"),
    h("div", { class: "sb-cards" }, catalog.slots.map((slot) => {
      const mine = roleEntries.filter((e) => e.applies_to.includes(slot.id));
      return h("section", { class: "sb-card" }, slotHeader(slot), mine.length ? groupedLines(mine, catalog.slot_groups) : h("p", { class: "small muted" }, "No requirements."));
    })),
    h("h3", {}, "Study-level requirements"), studyCards(studyEntries, catalog.study_groups),
    h("h3", {}, "Timeline of obligations relative to activation"), ruler(live), details);
}

function roleAssignmentPanel(assignment, binderState) {
  const byId = new Map(assignment.catalog.map((e) => [e.id, e]));
  const tally = (lines) => lines.filter((l) => l.verdict === "violated").length;
  const total = assignment.slots.flatMap((s) => s.people.flatMap((p) => p.lines)).concat(assignment.study);
  const bad = tally(total);
  const personCard = (person) => {
    const issues = tally(person.lines);
    const shown = person.lines.filter((l) => !["not_applicable", "planned"].includes(l.verdict) || binderState.showNa);
    return h("div", { class: `sb-person ${binderState.focus === person.id ? "selected" : ""}` },
      h("button", { type: "button", class: "sb-person-name", onclick: () => binderState.pick(person.id) }, person.name, issues ? h("span", { class: "sb-count" }, issues) : null),
      h("ul", { class: "sb-list" }, shown.map((l) => requirementLine(byId.get(l.id), l))));
  };
  const slotCard = (slot) => h("section", { class: `sb-card sb-slot-${slot.state}` },
    slotHeader(slot, slot.state === "empty" ? h("span", { class: "sb-badge sb-violated", style: "--c:#b3261e" }, "Required slot empty") : slot.state === "extra" ? h("span", { class: "sb-badge sb-violated", style: "--c:#b3261e" }, "More than one") : null),
    slot.people.length ? slot.people.map(personCard) : h("p", { class: "small muted" }, slot.generated ? "Nobody in this slot." : "Not generated in these binders."));
  const slots = assignment.slots.filter((s) => s.people.length || s.minimum || binderState.showNa);
  const hiddenSlots = assignment.slots.length - slots.length;
  const studyShown = assignment.study.filter((l) => !["not_applicable", "planned"].includes(l.verdict) || binderState.showNa);
  const studyEntries = studyShown.map((l) => byId.get(l.id));
  const resultOf = (e) => assignment.study.find((l) => l.id === e.id);
  return h("section", { class: "sb sb-binder" },
    h("h3", {}, "Role assignment", h("span", { class: "sb-sum" }, `${bad} violated · ${assignment.counts.checked} checked requirements, ${assignment.counts.planned} planned`)),
    h("div", { class: "sb-cards" }, slots.map(slotCard)),
    hiddenSlots ? h("p", { class: "small muted" }, `${hiddenSlots} optional slot${hiddenSlots > 1 ? "s" : ""} empty (lab director, regulatory coordinator): hidden.`) : null,
    h("h3", {}, "Study-level requirements"), studyCards(studyEntries, [...new Set(studyEntries.map((e) => e.group))], resultOf));
}

window.schemaBoard = schemaBoard;
window.roleAssignmentPanel = roleAssignmentPanel;

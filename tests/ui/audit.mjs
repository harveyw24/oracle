// Loads every dashboard view in headless Chrome at two widths and runs checks.js on it.
// Usage: node tests/ui/audit.mjs [base-url] [--shots <dir>]. Exits 1 when any check fails.
// CHROME names the browser binary; CHROME_LIBS is added to LD_LIBRARY_PATH for machines missing its libraries.
import { readFileSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { launchBrowser, sleep } from "./browser.mjs";

const args = process.argv.slice(2);
const shotsAt = args.indexOf("--shots");
const shots = shotsAt >= 0 ? args.splice(shotsAt, 2)[1] : null;
const base = (args[0] ?? "http://127.0.0.1:8000").replace(/\/$/, "");
const checks = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "checks.js"), "utf8");
const WIDTHS = [1700, 1280];

const clickTab = (label) => `[...document.querySelectorAll('button')].find((b) => b.textContent.trim().startsWith(${JSON.stringify(label)}))?.click()`;

async function views() {
  const get = async (path) => (await fetch(base + path)).json();
  const binders = await get("/api/binders");
  const runs = await get("/api/agent/runs");
  const dev = binders.find((b) => b.split === "dev") ?? binders[0];
  const trace = runs.flatMap((r) => r.arms.flatMap((a) => a.cases.map((c) => [r.id, a.name, c.binder])))[0];
  const traceHash = trace ? `#/trace/${trace.map(encodeURIComponent).join("/")}` : null;
  let graded = null;
  for (const { name } of (await get("/api/datasets")).versions.slice().reverse()) {
    for (const split of ["holdout", "dev"]) {
      const arm = (await get(`/api/evals?split=${split}&dataset=${name}`)).arms.find((a) => a.runs.length);
      if (arm && !graded) graded = { dataset: name, hash: `#/runs/${[arm.runs[0].run, arm.runs[0].model, arm.runs[0].cases[0].binder].map(encodeURIComponent).join("/")}` };
    }
  }
  return [
    ["binders", "#/binders"],
    ["binder", `#/binders/${dev.id}`],
    ["evaluations", "#/runs"],
    ["extraction", "#/extraction"],
    ["extraction-type", "#/extraction", "document.querySelector('tr.clickable')?.click()"],
    ["ontology-schema", "#/ontology"],
    ["ontology-rules", "#/ontology", clickTab("Rules as code")],
    ["ontology-binder", `#/ontology/binder/${dev.id}/truth/`],
    ["chat", "#/chat"],
    ...(traceHash ? [
      ["trace", traceHash],
      ["trace-tools", traceHash, `document.querySelector('.tr-inputs').open = true; ${clickTab("Tools")}`],
      ["trace-skills", traceHash, `document.querySelector('.tr-inputs').open = true; ${clickTab("Skills")}`],
    ] : []),
    ...(graded ? [
      ["pick-dataset", "#/runs", `document.cookie = "dataset=${graded.dataset}; path=/"`],
      ["evaluations-arm", "#/runs", "document.querySelector('.ev-arm-head')?.click()"],
      ["evaluations-binder", graded.hash],
    ] : []),
  ];
}

const { send, evaluate, errors, close } = await launchBrowser();

async function openView(name, hash, width) {
  const search = `?layout=${name}-${width}`;
  const expression = `location.search === ${JSON.stringify(search)} &&
    decodeURIComponent(location.hash) === ${JSON.stringify(decodeURIComponent(hash))} &&
    document.querySelector("main")?.childElementCount > 0`;
  await send("Page.navigate", { url: `${base}/${search}${hash}` });
  for (let attempt = 0; attempt < 100; attempt++) {
    try {
      if (await evaluate(expression)) return true;
    } catch (error) {
      if (!/context|navigat/i.test(error.message)) throw error;
    }
    await sleep(100);
  }
  return false;
}

let failed = 0;
try {
  for (const [name, hash, action] of await views()) {
    for (const width of WIDTHS) {
      errors.length = 0;
      await send("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false });
      if (!(await openView(name, hash, width))) errors.push(`View did not finish loading at ${hash}`);
      if (action) { await evaluate(action); await sleep(600); }
      const found = [...(await evaluate(checks)) ?? [], ...errors.map((detail) => ({ check: "js-error", where: "page", detail }))];
      const unique = [...new Map(found.map((f) => [`${f.check}|${f.where}|${f.detail}`, f])).values()];
      if (shots) {
        const { data } = await send("Page.captureScreenshot", { format: "png" });
        writeFileSync(join(shots, `${name}-${width}.png`), Buffer.from(data, "base64"));
      }
      console.log(`${unique.length ? "FAIL" : "ok  "} ${name} @${width}${unique.length ? ` (${unique.length})` : ""}`);
      for (const f of unique.slice(0, 25)) console.log(`     ${f.check.padEnd(17)} ${f.where}\n${" ".repeat(23)}${f.detail}`);
      if (unique.length > 25) console.log(`     … ${unique.length - 25} more`);
      failed += unique.length;
    }
  }
} finally {
  await close();
}
process.exit(failed ? 1 : 0);

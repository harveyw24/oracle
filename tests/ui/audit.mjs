// Loads every dashboard view in headless Chrome at two widths and runs checks.js on it.
// Usage: node tests/ui/audit.mjs [base-url] [--shots <dir>]. Exits 1 when any check fails.
// CHROME names the browser binary; CHROME_LIBS is added to LD_LIBRARY_PATH for machines missing its libraries.
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir, homedir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const args = process.argv.slice(2);
const shotsAt = args.indexOf("--shots");
const shots = shotsAt >= 0 ? args.splice(shotsAt, 2)[1] : null;
const base = (args[0] ?? "http://127.0.0.1:8000").replace(/\/$/, "");
const checks = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "checks.js"), "utf8");
const WIDTHS = [1700, 1280];

function chromePath() {
  if (process.env.CHROME) return process.env.CHROME;
  const cache = join(homedir(), ".cache/ms-playwright");
  const build = existsSync(cache) && readdirSync(cache).filter((d) => d.startsWith("chromium-")).sort().at(-1);
  if (!build) throw new Error("Set CHROME to a Chrome or Chromium binary");
  return join(cache, build, "chrome-linux64/chrome");
}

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
    ["traces", "#/trace"],
    ...(traceHash ? [
      ["trace", traceHash],
      ["trace-tools", traceHash, clickTab("Tools")],
      ["trace-skills", traceHash, clickTab("Skills")],
    ] : []),
    ...(graded ? [
      ["pick-dataset", "#/runs", `document.cookie = "dataset=${graded.dataset}; path=/"`],
      ["evaluations-arm", "#/runs", "document.querySelector('.ev-arm-head')?.click()"],
      ["evaluations-binder", graded.hash],
    ] : []),
  ];
}

const profile = mkdtempSync(join(tmpdir(), "ui-audit-"));
const env = { ...process.env, ...(process.env.CHROME_LIBS ? { LD_LIBRARY_PATH: process.env.CHROME_LIBS } : {}) };
const port = 9400 + Math.floor(Math.random() * 400);
const chrome = spawn(chromePath(), ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, "--no-first-run", "about:blank"], { stdio: "ignore", env });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let target;
for (let i = 0; i < 60 && !target; i++) {
  await sleep(200);
  try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page"); } catch {}
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 0;
const pending = new Map();
const errors = [];
ws.addEventListener("message", (e) => {
  const msg = JSON.parse(e.data);
  if (pending.has(msg.id)) pending.get(msg.id)(msg.result ?? msg.error);
  if (msg.method === "Runtime.exceptionThrown") errors.push(msg.params.exceptionDetails.exception?.description?.split("\n")[0] ?? "exception");
});
const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const evaluate = async (expression) => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;

await send("Runtime.enable");
let failed = 0;
try {
  for (const [name, hash, action] of await views()) {
    for (const width of WIDTHS) {
      errors.length = 0;
      await send("Emulation.setDeviceMetricsOverride", { width, height: 1000, deviceScaleFactor: 1, mobile: false });
      await send("Page.navigate", { url: `${base}/${hash}` });
      await sleep(400);
      await send("Page.reload", { ignoreCache: true });
      await sleep(2500);
      const landed = await evaluate("location.hash");
      if (decodeURIComponent(landed) !== decodeURIComponent(hash)) errors.push(`landed on ${landed}, not ${hash}`);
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
  ws.close();
  chrome.kill();
  await sleep(300);
  rmSync(profile, { recursive: true, force: true });
}
process.exit(failed ? 1 : 0);

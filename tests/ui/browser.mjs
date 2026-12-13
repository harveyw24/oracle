import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function chromePath() {
  if (process.env.CHROME) return process.env.CHROME;
  const cache = join(homedir(), ".cache/ms-playwright");
  const build = existsSync(cache) && readdirSync(cache).filter((name) => name.startsWith("chromium-")).sort().at(-1);
  if (!build) throw Error("Set CHROME to a Chrome or Chromium binary.");
  return join(cache, build, "chrome-linux64/chrome");
}

export async function launchBrowser() {
  const profile = mkdtempSync(join(tmpdir(), "oracle-ui-"));
  const env = { ...process.env, ...(process.env.CHROME_LIBS ? { LD_LIBRARY_PATH: process.env.CHROME_LIBS } : {}) };
  const chrome = spawn(chromePath(), [
    "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + profile, "--no-first-run", "about:blank",
  ], { stdio: "ignore", env });
  let startupError;
  chrome.once("error", (error) => { startupError = error; });
  let socket;
  const close = async () => {
    socket?.close();
    chrome.kill();
    await sleep(300);
    rmSync(profile, { recursive: true, force: true });
  };
  try {
    let target;
    for (let retry = 0; retry < 60 && !target; retry++) {
      if (startupError) throw startupError;
      if (chrome.exitCode != null) throw Error("Chromium exited before its debugging port was ready.");
      try {
        const port = readFileSync(join(profile, "DevToolsActivePort"), "utf8").split("\n")[0];
        target = (await (await fetch("http://127.0.0.1:" + port + "/json")).json()).find((page) => page.type === "page");
      } catch {
        await sleep(200);
      }
    }
    if (!target) throw Error("Chromium did not open a debugging port.");
    socket = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve, { once: true });
      socket.addEventListener("error", reject, { once: true });
    });
    let id = 0;
    const pending = new Map();
    const errors = [];
    socket.addEventListener("message", ({ data }) => {
      const message = JSON.parse(data);
      if (pending.has(message.id)) {
        pending.get(message.id)(message);
        pending.delete(message.id);
      }
      if (message.method === "Runtime.exceptionThrown") {
        errors.push(message.params.exceptionDetails.exception?.description?.split("\n")[0] ?? "Page exception");
      }
    });
    const send = (method, params = {}) => new Promise((resolve, reject) => {
      const request = ++id;
      const timeout = setTimeout(() => {
        pending.delete(request);
        reject(Error("Chromium did not respond to " + method));
      }, 15000);
      pending.set(request, (message) => {
        clearTimeout(timeout);
        if (message.error) reject(Error(message.error.message));
        else resolve(message.result);
      });
      socket.send(JSON.stringify({ id: request, method, params }));
    });
    const evaluate = async (expression) => {
      const result = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
      if (result.exceptionDetails) throw Error(result.exceptionDetails.exception?.description ?? result.exceptionDetails.text);
      return result.result?.value;
    };
    await send("Runtime.enable");
    return { send, evaluate, errors, close };
  } catch (error) {
    await close();
    throw error;
  }
}

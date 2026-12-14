import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launchBrowser, sleep } from "./browser.mjs";

const base = (process.argv[2] ?? "http://127.0.0.1:8769").replace(/\/$/, "");
const checks = readFileSync(new URL("./checks.js", import.meta.url), "utf8");
const { send, evaluate, errors, close } = await launchBrowser();

async function waitFor(expression, message) {
  for (let attempt = 0; attempt < 100; attempt++) {
    const value = await evaluate(expression);
    if (value) return value;
    await sleep(100);
  }
  const view = await evaluate("[location.hash, document.querySelector('main > .empty p')?.textContent].filter(Boolean).join(' — ')");
  throw Error(message + " at " + view);
}

async function visit(hash, ready) {
  await evaluate("location.hash = " + JSON.stringify(hash));
  await waitFor(ready, "View did not load");
}

function click(selector) {
  return evaluate("document.querySelector(" + JSON.stringify(selector) + ")?.click()");
}

function type(selector, value) {
  return evaluate("(() => { const input = document.querySelector(" + JSON.stringify(selector) +
    "); input.focus(); input.value = " + JSON.stringify(value) +
    "; input.dispatchEvent(new Event('input', {bubbles: true})); return document.activeElement === input; })()");
}

function checkViewport(name) {
  return evaluate(checks).then((findings) => {
    assert.deepEqual(findings ?? [], [], name + " has layout defects");
  });
}

async function checkNewChatPlacement() {
  assert.equal(await evaluate(`(() => {
    const button = document.querySelector('.chat-new');
    const { left, right, top, bottom } = button.getBoundingClientRect();
    const stage = document.querySelector('.chat-stage').getBoundingClientRect();
    const thread = document.querySelector('.chat-thread').getBoundingClientRect();
    return (left >= stage.right || bottom <= thread.top) &&
      button.contains(document.elementFromPoint((left + right) / 2, (top + bottom) / 2));
  })()`), true, "New chat is obscured or overlaps the conversation");
}

async function capture(name) {
  if (!process.env.ORACLE_UI_SHOTS) return;
  const { data } = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(process.env.ORACLE_UI_SHOTS, name + ".png"), Buffer.from(data, "base64"));
}

async function sendHosted() {
  await click(".chat-send");
}

async function checkBinderBadge(locked) {
  const badge = await evaluate(`(() => {
    const clear = document.querySelector('.chat-binder-clear');
    const chip = document.querySelector('.chat-binder-chip').getBoundingClientRect();
    const box = clear.getBoundingClientRect();
    return { hidden: clear.hidden || box.width === 0, width: box.width, height: box.height, title: document.querySelector('.chat-binder-chip').title,
      overlaps: box.left < chip.right && box.right > chip.right - 24 && box.top < chip.top + 12 && box.bottom > chip.top - 12 };
  })()`);
  if (locked) {
    assert.equal(badge.hidden, true, "Remove binder badge stays visible in a started chat");
    assert.match(badge.title, /Start a new chat to change binders/, "Chip does not explain how to change binders");
    return;
  }
  assert.equal(badge.hidden, false, "Remove binder badge is hidden");
  assert.ok(badge.width >= 24 && badge.height >= 24, "Remove binder badge is smaller than 24px");
  assert.equal(badge.overlaps, true, "Remove binder badge does not overlap the chip's top-right corner");
}

async function noModelJourney() {
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: base + "/#/chat" });
  await waitFor("document.querySelector('.chat-box textarea')", "Chat did not open without a model");
  assert.equal(await evaluate("document.querySelector('.chat-box textarea').disabled"), true, "Composer is enabled without a model");
  assert.equal(await evaluate("document.querySelector('.chat-send').disabled"), true, "Send is enabled without a model");
  assert.match(await evaluate("document.querySelector('.chat-unavailable:not([hidden])')?.textContent"), /Set ANTHROPIC_API_KEY and restart/);
  await click(".chat-menu-button[aria-label^=Model]");
  assert.equal(await evaluate("[...document.querySelectorAll('.chat-menu-list[aria-label=Models] .chat-menu-option')].every((item) => item.getAttribute('aria-disabled') === 'true')"),
    true, "A model is selectable without a key or CLI");
  await capture("chat-no-models-menu");
  await evaluate("document.querySelector('.chat-menu-button[aria-label^=Model]').click()");
  await click(".chat-actions .chat-icon-button[aria-label='Chat history']");
  await waitFor("document.querySelectorAll('.chat-menu-list[aria-label=\"Chat history\"] .chat-menu-option').length >= 2", "Example conversations missing from history");
  await evaluate("document.querySelector('.chat-menu-list[aria-label=\"Chat history\"] .chat-menu-option').click()");
  await waitFor("document.querySelector('.chat-markdown')", "Example conversation did not display");
  assert.equal(await evaluate("document.querySelector('.chat-box textarea').disabled"), true, "Example conversation accepts input without a model");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-error-box:not([hidden])'))"), false, "Example conversation showed an error");
  await capture("chat-no-models-example");
  await checkViewport("Chat without models");
  assert.deepEqual(errors, [], "Browser exceptions");
  console.log("Passed chat without a model: examples read-only, composer disabled with the enable line.");
}

try {
  if (process.argv[3] === "no-models") {
    await noModelJourney();
    await close();
    process.exit(0);
  }
  const binders = await (await fetch(base + "/api/binders")).json();
  const binder = binders.filter((row) => row.split === "dev")[2];
  assert.ok(binder, "Use the synthetic UI test server.");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: base + "/#/binders" });
  await waitFor("document.querySelector('.binder-table a[href=\"#/binders/" + binder.id + "\"]')", "Binder link missing");
  await evaluate("document.querySelector('.binder-table a[href=\"#/binders/" + binder.id + "\"]').focus()");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 });
  await waitFor("document.querySelector('.explorer-search')", "Binder search missing");
  assert.equal(await type(".explorer-search", "not-in-this-binder-zzzzz"), true);
  await waitFor("document.querySelector('.explorer-scroll')?.textContent.includes('No files')", "Search empty state missing");
  await type(".explorer-search", "PROTOCOL");
  await waitFor("document.querySelector('.search-results .file-row')", "Search results missing");
  await click(".search-results .file-row");
  await waitFor("document.querySelector('.viewer iframe')?.getAttribute('src')", "PDF did not open");
  assert.equal(await evaluate("document.querySelector('.explorer-search').value"), "PROTOCOL");
  await click(".explorer-bar button:last-child");
  await waitFor("document.querySelector('.explorer-bar button:last-child').getAttribute('aria-pressed') === 'true'", "As-filed mode did not open");
  await click(".binder-links .btn-primary");

  const binderChosen = "document.querySelector('.chat-binder-chip:not([hidden])')?.textContent.trim() === " + JSON.stringify(`Binder ${binder.id}`);
  await waitFor(binderChosen + " && location.hash === '#/chat'", "Chat selected the wrong binder");
  await waitFor("document.querySelector('.chat-context')?.textContent.includes(" + JSON.stringify(binder.activation_date) + ")", "Activation date missing");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-empty:not([hidden])'))"), true, "Handoff started a model call");
  assert.equal(await evaluate("document.querySelector('.chat-send[aria-label=Send]').disabled"), true, "Blank message can be sent");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-tools .chat-menu + .chat-menu + .chat-send-wrap'))"),
    true, "Agent and model pickers are missing beside Send");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-empty .chat-avatar'))"), true, "Oracle icon missing from the empty chat");
  await click(".chat-menu-button[aria-label^=Agent]");
  await waitFor("document.querySelector('.chat-menu-list[aria-label=\"Agent versions\"]:not([hidden])')", "Agent menu did not open");
  assert.match(await evaluate("document.querySelector('.chat-menu-option[aria-selected=true]').textContent"), /Production/,
    "Production agent is not the default");
  await capture("chat-agent-menu");
  await evaluate("[...document.querySelectorAll('.chat-menu-option')].find((item) => item.textContent.startsWith('v7')).click()");
  await waitFor("document.querySelector('.chat-menu-button[aria-label^=Agent]').textContent === 'Agent v7'", "Agent version was not chosen");
  await evaluate("document.querySelector('.chat-menu-button[aria-label^=Model]').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }))");
  await waitFor("document.activeElement.matches('.chat-menu-list[aria-label=Models]')", "Model menu did not open from the keyboard");
  await capture("chat-model-menu");
  await evaluate("document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))");
  await waitFor("document.activeElement.matches('.chat-menu-button[aria-label^=Model]') && document.querySelector('.chat-menu-list[aria-label=Models]').hidden",
    "Escape did not close the model menu");
  const modelLabel = await evaluate("document.querySelector('.chat-menu-button[aria-label^=Model]').getAttribute('aria-label')");
  await click(".chat-menu-button[aria-label^=Model]");
  await waitFor("document.querySelector('.chat-menu-list[aria-label=Models]:not([hidden])')", "Model menu did not open");
  await evaluate("[...document.querySelectorAll('.chat-menu-list[aria-label=Models] .chat-menu-option')].find((item) => item.getAttribute('aria-selected') === 'false' && item.getAttribute('aria-disabled') !== 'true')?.click()");
  await waitFor("document.querySelector('.chat-menu-button[aria-label^=Model]').getAttribute('aria-label') !== " + JSON.stringify(modelLabel),
    "A different model could not be chosen");
  const picked = await evaluate("fetch('/api/agent/chat/options').then((r) => r.json()).then((o) => o.models.find((m) => document.querySelector('.chat-menu-button[aria-label^=Model]').getAttribute('aria-label') === 'Model: ' + m.name))");
  assert.ok(picked, "Could not identify the chosen model");
  const toasted = await evaluate("document.querySelector('.toast')?.textContent ?? ''");
  if (picked.hosted) {
    assert.match(toasted, /hosted/, "Choosing a hosted model showed no toast");
    assert.equal(await evaluate("Math.min(...[...document.querySelectorAll('.toast-close')].map((b) => b.getBoundingClientRect().width))"), 24, "Toast close target is not 24px");
    await click(".toast-close");
    await waitFor("!document.querySelector('.toast')", "Toast did not dismiss");
  } else assert.equal(toasted, "", "A local model showed a hosted toast");
  await type(".chat-box textarea", "Which issue blocks activation?");
  await click(".chat-binder-chip");
  await waitFor("document.querySelector('.chat-binder-preview[open] .chat-binder-file')", "Binder documents did not open in Chat");
  await waitFor("document.querySelector('.chat-binder-preview .chat-binder-key h3')", "Answer key is not the binder preview's first view");
  assert.equal(await evaluate("document.querySelectorAll('.chat-binder-key-list > li').length"), binder.expected.length,
    "Binder preview answer key does not list every expected issue");
  await capture("chat-binder-key");
  if (await evaluate("Boolean(document.querySelector('.chat-binder-key-docs .doc-chip'))")) {
    await click(".chat-binder-key-docs .doc-chip");
    await waitFor("document.querySelector('.chat-binder-preview iframe') && document.querySelector('.chat-binder-file[aria-pressed=true]')",
      "An answer key document did not open in the preview");
    await click(".chat-binder-key-button");
    await waitFor("document.querySelector('.chat-binder-preview .chat-binder-key')", "Answer key did not come back");
  }
  await evaluate("(() => { const file = document.querySelector('.chat-binder-preview .chat-binder-file'); for (let parent = file.parentElement; parent; parent = parent.parentElement) { if (parent.matches('details')) parent.querySelector('summary').click(); } })()");
  await click(".chat-binder-preview .chat-binder-file");
  await waitFor("document.querySelector('.chat-binder-preview iframe')?.src.includes('/files/')", "PDF did not open in Chat");
  assert.match(await evaluate("fetch(document.querySelector('.chat-binder-preview iframe').src).then(response => response.headers.get('content-type'))"),
    /^application\/pdf/, "Binder preview received an invalid PDF response");
  await capture("chat-binder-preview");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await waitFor("!document.querySelector('.chat-binder-preview[open]') && document.activeElement.matches('.chat-binder-chip')", "Escape did not restore focus to the binder chip");
  assert.equal(await evaluate("location.hash"), "#/chat", "Binder preview navigated away from Chat");
  assert.equal(await evaluate("document.querySelector('.chat-box textarea').value"), "Which issue blocks activation?", "Binder preview lost the draft");
  await sendHosted();
  await waitFor("document.querySelector('.chat-thread')?.textContent.includes('Reading the protocol')", "Tool activity never appeared");
  await waitFor("/^Reading the protocol · [12]s$/.test(document.querySelector('.chat-state')?.textContent)",
    "Elapsed time stopped counting while a step was running");
  await capture("chat-activity");
  await checkBinderBadge(true);

  await visit("#/runs", "document.querySelector('.ev-page h1')");
  await click(".sections a[data-section=chat]");
  await waitFor("document.querySelector('.chat-thread')?.textContent.includes('Which issue blocks activation?')", "Pending turn was lost");
  await waitFor("document.querySelector('.chat-markdown h3')?.textContent.includes('Activation readiness')", "Answer was not restored");
  assert.equal(await evaluate("(() => { const agent = document.querySelector('.chat-menu-button[aria-label^=Agent]'); return !agent.disabled && agent.textContent; })()"),
    "Agent v7", "The conversation did not keep its agent version");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-markdown ol'))"), true, "Ordered list missing");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-markdown img, .chat-markdown a[href^=\"javascript:\"]'))"), false, "Unsafe markup was rendered");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-answer a[href^=\"#/trace/\"]'))"), true, "Trace link missing");
  assert.equal(await evaluate("document.querySelector('[aria-label=\"Assistant reply\"]').textContent.trim().startsWith('Oracle')"), false, "Assistant reply repeats the responder name");
  assert.equal(await evaluate("performance.getEntriesByType('resource').some(entry => new URL(entry.name).pathname.endsWith('/trace'))"),
    false, "Chat fetched a full trace to display the saved answer");
  await capture("chat-answer");
  await click(".chat-markdown a[href*='?page=2']");
  await waitFor("document.querySelector('.viewer iframe')?.getAttribute('src').includes('#page=2&')", "PDF citation did not open its page");

  await click(".sections a[data-section=chat]");
  await waitFor("document.querySelector('.chat-markdown h3')", "Answer lost after opening evidence");
  await send("Page.reload", { ignoreCache: true });
  await waitFor("document.querySelector('.chat-markdown h3')", "Answer lost after reload");
  await click("[aria-label='Suggested follow-up questions'] button");
  assert.ok(await evaluate("document.querySelector('.chat-box textarea').value"), "Follow-up suggestion did not fill the composer");
  await type(".chat-box textarea", "simulate failure");
  await sendHosted();
  await waitFor("document.querySelector('main')?.textContent.includes('Synthetic audit failure')", "Failed turn error missing");
  assert.equal(await evaluate("document.querySelector('.chat-box textarea').value"), "simulate failure");
  await evaluate("window.realFetch = window.fetch; window.fetch = (url, init) => init?.method === 'POST' ? Promise.reject(new TypeError('Failed to fetch')) : window.realFetch(url, init)");
  await type(".chat-box textarea", "Is the server up?");
  await sendHosted();
  await waitFor("document.querySelector('.chat-error-box:not([hidden])')?.textContent.includes('server could not be reached')", "Unreachable server error is not plain");
  assert.equal(await evaluate("document.querySelector('main').textContent.includes('Failed to fetch')"), false, "Raw fetch error shown");
  assert.equal(await evaluate("document.querySelector('.chat-box textarea').value"), "Is the server up?", "Unreachable server lost the draft");
  await evaluate("window.fetch = window.realFetch");
  await type(".chat-box textarea", "Why does this matter?");
  await sendHosted();
  await waitFor("document.querySelectorAll('.chat-markdown h3').length === 2", "Follow-up answer missing");
  assert.equal(await evaluate(`[...document.querySelectorAll('.chat-answer[aria-label="Assistant reply"]')].every((answer) => {
    const activity = answer.querySelector('.chat-activity');
    const reply = answer.querySelector('.chat-markdown');
    return !activity || !reply || Boolean(activity.compareDocumentPosition(reply) & Node.DOCUMENT_POSITION_FOLLOWING);
  })`), true, "Oracle's reply is above the activity dropdown");
  await evaluate("[...document.querySelectorAll(\".chat-answer a[href^='#/trace/']\")].at(-1).click()");
  await waitFor("document.querySelector('.tr-head h1')", "Saved trace did not open");
  await waitFor("document.querySelector('.tr-inputs')", "Trace inputs did not load");
  const sections = await evaluate("[...document.querySelectorAll('.tr-section h2')].map((h) => h.textContent.replace(/,? turn \\d+|turn \\d+ /i, '').trim())");
  const wanted = ["timeline", "Model inputs", "Trajectory", "Final answer"].filter((name) => sections.includes(name));
  assert.deepEqual(sections.filter((name) => wanted.includes(name)), wanted, "Trace sections are out of order: " + sections);
  assert.ok(sections.includes("Model inputs") && sections.at(-1) === "Final answer", "Final answer is not last: " + sections);
  assert.equal(await evaluate("document.querySelector('.tr-inputs-full').open"), false, "Model inputs start expanded");
  assert.match(await evaluate("document.querySelector('.tr-turn-input').textContent"), /Why does this matter\?/, "The turn's own message is not shown with inputs collapsed");
  assert.match(await evaluate("document.querySelector('.tr-head .tr-turn')?.textContent ?? ''"), /Turn 2/, "The trace does not name its turn");
  await click(".tr-inputs-full > summary");
  await click(".tr-inputs [role=tab]");
  assert.match(await evaluate("document.querySelector('.tr-tab-body').textContent"), /Which issue blocks activation\?|Activation/, "Earlier turns are missing from the full inputs");
  assert.ok(await evaluate("document.querySelector('.tr-tab-body').getBoundingClientRect().top - document.querySelector('.tr-inputs .segmented').getBoundingClientRect().bottom") >= 12, "Model inputs box sits tight under the selectors");
  await checkViewport("Trace with inputs open");
  await click(".sections a[data-section=chat]");
  await waitFor("document.querySelectorAll('.chat-markdown h3').length === 2", "Chat did not reopen after trace inspection");
  await checkNewChatPlacement();
  const current = await evaluate("location.hash");
  const historyRows = ".chat-menu-list[aria-label='Chat history']:not([hidden]) .chat-menu-option";
  await click(".chat-actions [aria-label='Chat history']");
  await waitFor(`document.querySelector("${historyRows}")`, "Chat history did not open");
  assert.match(await evaluate(`document.querySelector("${historyRows}[aria-selected=true]")?.textContent ?? ""`), /Which issue blocks activation\?/,
    "Chat history does not mark the open conversation");
  await capture("chat-history");
  await click(".chat-new");
  await waitFor("document.querySelector('.chat-empty:not([hidden])')", "New chat did not start a fresh thread");
  await click(".chat-actions [aria-label='Chat history']");
  await waitFor(`document.querySelector("${historyRows}")`, "Chat history did not open on a new chat");
  await evaluate(`[...document.querySelectorAll("${historyRows}")].find((row) => row.textContent.includes("Which issue blocks activation?")).click()`);
  await waitFor("document.querySelectorAll('.chat-markdown h3').length === 2", "Chat history did not reopen the conversation");
  assert.equal(await evaluate("location.hash"), current, "Chat history opened the wrong conversation");
  const savedModel = await evaluate("document.querySelector('.chat-menu-button[aria-label^=Model]').getAttribute('aria-label')");
  await click(".chat-menu-button[aria-label^=Model]");
  await waitFor("document.querySelector('.chat-menu-list[aria-label=Models]:not([hidden])')", "Model menu is locked in a saved conversation");
  await evaluate("[...document.querySelectorAll('.chat-menu-list[aria-label=Models] .chat-menu-option')].find((item) => item.getAttribute('aria-selected') === 'false' && item.getAttribute('aria-disabled') !== 'true')?.click()");
  await waitFor("document.querySelector('.chat-empty:not([hidden])') && document.querySelector('.chat-menu-button[aria-label^=Model]').getAttribute('aria-label') !== " + JSON.stringify(savedModel),
    "Choosing another model in a saved conversation did not start a new chat with it");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-binder-chip:not([hidden])'))"), true, "Changing model dropped the binder");
  await click(".chat-new");
  await waitFor("document.querySelector('.chat-empty:not([hidden])') && !document.querySelector('.chat-binder-chip:not([hidden])')", "New chat did not start a fresh thread");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-binder-chip:not([hidden])'))"), false, "New chat inherited the previous binder");
  await type(".chat-box textarea", "Ready to audit?");
  assert.equal(await evaluate("document.querySelector('.chat-send').disabled"), true, "Message without a binder can be sent");
  assert.match(await evaluate("document.querySelector('.chat-hint:not([hidden])')?.textContent ?? ''"), /Choose a binder to start the audit/,
    "No binder hint beside the composer");
  const required = await evaluate(`(() => {
    const pick = document.querySelector('.chat-binder-required');
    const box = pick.getBoundingClientRect();
    return { text: pick.textContent, shown: box.width > 0 && !pick.hidden, color: getComputedStyle(pick).color, border: getComputedStyle(pick).borderColor,
      chip: Boolean(document.querySelector('.chat-binder-chip:not([hidden])')) };
  })()`);
  assert.match(required.text, /Choose a binder/, "Binder control is not labelled");
  assert.doesNotMatch(required.text, /Required/i, "Required text is back on the binder control");
  assert.equal(required.shown && !required.chip, true, "Required binder control is not shown before selection");
  assert.equal(required.border, "rgb(220, 38, 38)", "Required binder control has no red outline: " + required.border);
  assert.equal(await evaluate("getComputedStyle(document.querySelector('.chat-hint')).color !== getComputedStyle(document.querySelector('.chat-binder-required')).borderColor"), true, "The foot hint is red as well");
  assert.match(await evaluate("document.querySelector('.chat-send-wrap').title"), /Choose a binder to start/, "Disabled Send does not explain itself on hover");
  assert.match(await evaluate("document.getElementById(document.querySelector('.chat-send').getAttribute('aria-describedby')).textContent"), /Choose a binder to start/,
    "Disabled Send has no accessible reason");
  assert.equal(await evaluate("getComputedStyle(document.querySelector('.chat-send')).pointerEvents"), "none", "Hover on disabled Send would not reach its wrapper");
  await capture("chat-no-binder");
  await click(".chat-binder-required");
  await waitFor("document.activeElement.matches('.chat-binder-picker input[type=search]')", "Binder picker did not focus its search input");
  await waitFor("document.querySelector('.chat-binder-picker .chat-binder-option-key strong, .chat-binder-picker .chat-binder-option-key .badge-good')", "Binder picker rows carry no issue counts");
  const picker = await evaluate(`(() => { const row = document.querySelector('.chat-binder-picker .chat-binder-option');
    return { type: /IND/.test(row.textContent), tiers: row.querySelectorAll('.chat-binder-tier .dot').length, weight: getComputedStyle(row.querySelector('.chat-binder-option-name')).fontWeight, rows: document.querySelectorAll('.chat-binder-picker .chat-binder-option').length }; })()`);
  assert.ok(picker.type && picker.rows > 1 && Number(picker.weight) <= 500, "Picker row details: " + JSON.stringify(picker));
  await type(".chat-binder-picker input[type=search]", binder.id);
  await click(`.chat-binder-picker [data-binder="${binder.id}"]`);
  await waitFor(binderChosen + " && !document.querySelector('.chat-binder-picker[open]')", "Binder selection did not attach to Chat");
  assert.equal(await evaluate("Boolean(document.querySelector('.chat-hint:not([hidden])'))"), false, "Hint stays after choosing a binder");
  assert.equal(await evaluate("(() => { const pick = document.querySelector('.chat-binder-required'); const chip = document.querySelector('.chat-binder-chip'); return pick.hidden && pick.getBoundingClientRect().width === 0 && chip.getBoundingClientRect().width > 0 && chip.closest('.chat-tools') !== null; })()"),
    true, "The binder chip does not replace the required control");
  assert.match(await evaluate("document.querySelector('.chat-send-wrap').title"), /Type a message|Send/, "Send reason did not update after choosing a binder");
  await capture("chat-binder-selected");
  await checkBinderBadge(false);
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
  await evaluate("document.querySelector('.chat-binder-clear').focus()");
  const ring = await evaluate("[document.activeElement.className, document.activeElement.matches(':focus-visible'), getComputedStyle(document.querySelector('.chat-binder-clear span')).outlineStyle].join()");
  assert.match(ring, /,true,solid$/, "Remove binder badge has no focus ring: " + ring);
  await click(".chat-binder-clear");
  await waitFor("!document.querySelector('.chat-binder-chip:not([hidden])') && document.querySelector('.chat-hint:not([hidden])')", "Remove binder did not clear the selection");
  assert.equal(await evaluate("document.querySelector('.chat-send').disabled"), true, "Send is enabled after removing the binder");
  await click(".chat-binder-required");
  await waitFor("document.activeElement.matches('.chat-binder-picker input[type=search]')", "Binder picker did not reopen");
  await type(".chat-binder-picker input[type=search]", binder.id);
  await click(`.chat-binder-picker [data-binder="${binder.id}"]`);
  await waitFor(binderChosen + " && !document.querySelector('.chat-binder-picker[open]')", "Binder could not be chosen again");
  assert.equal(await evaluate("Boolean(document.querySelector('#chat-hosted'))"), false, "The per-turn hosted checkbox is back");
  assert.equal(await evaluate("document.querySelector('.chat-send').disabled"), false, "A binder and message did not enable Send");
  await visit("#/chat/new/unavailable-fixture", "document.querySelector('.chat-error-box:not([hidden])')?.textContent.includes('unavailable')");
  assert.equal(await evaluate("document.querySelector('.chat-send').disabled"), true, "An unknown binder can be sent to the runner");

  await visit("#/chat", "document.querySelector('.chat-actions [aria-label=\\'Chat history\\']')");
  const rows = ".chat-menu-list[aria-label='Chat history']:not([hidden]) .chat-menu-option";
  const deletable = "[...document.querySelectorAll(\"" + rows + "\")].find((row) => row.querySelector('.chat-menu-delete'))";
  await click(".chat-actions [aria-label='Chat history']");
  await waitFor(deletable, "No saved chat offers a delete control");
  const before = await evaluate("fetch('/api/agent/chat/conversations').then((r) => r.json()).then((rows) => rows.length)");
  assert.equal(await evaluate("Boolean([...document.querySelectorAll(\"" + rows + "\")].find((row) => row.querySelector('.badge, .chat-menu-badge')?.textContent === 'Example')?.querySelector('.chat-menu-delete'))"),
    false, "An example chat offers delete");
  assert.ok(await evaluate(deletable + ".querySelector('.chat-menu-delete').getBoundingClientRect().width") >= 24, "Delete target is under 24px");
  await evaluate(deletable + ".querySelector('.chat-menu-delete').click()");
  await waitFor("document.querySelector('.chat-menu-confirm')", "Delete did not ask for confirmation");
  await evaluate("[...document.querySelectorAll('.chat-menu-confirm button')].find((b) => b.textContent === 'Cancel').click()");
  assert.equal(await evaluate("fetch('/api/agent/chat/conversations').then((r) => r.json()).then((rows) => rows.length)"), before, "Cancel deleted the chat");
  await evaluate(deletable + ".querySelector('.chat-menu-delete').click()");
  await waitFor("document.querySelector('.chat-menu-confirm')", "Delete did not ask for confirmation again");
  await checkViewport("Chat history with delete confirmation");
  await evaluate("document.querySelector('.chat-menu-confirm-yes').click()");
  await waitFor("fetch('/api/agent/chat/conversations').then((r) => r.json()).then((rows) => rows.length === " + (before - 1) + ")", "The chat was not deleted");
  await send("Page.reload", { ignoreCache: true });
  await waitFor("document.querySelector('.chat-box textarea')", "Chat did not reload");

  await send("Emulation.setDeviceMetricsOverride", { width: 430, height: 900, deviceScaleFactor: 1, mobile: false });
  await visit("#/binders", "document.querySelector('.binder-table')");
  await checkViewport("Mobile binder list");
  await visit("#/chat/new/" + binder.id, binderChosen);
  await checkViewport("Mobile Chat");
  await checkNewChatPlacement();
  await capture("chat-mobile");
  await click(".chat-binder-chip");
  await waitFor("document.querySelector('.chat-binder-preview .chat-binder-file')", "Mobile binder preview did not load");
  await checkViewport("Mobile binder preview");
  await click(".chat-binder-preview header button");
  await visit("#/ontology/binder/" + binder.id + "/truth/", "document.querySelector('.ontology h1')");
  await waitFor("document.querySelector('.cg-truth-note:not([hidden])')", "Truth view has no held-out note");
  assert.match(await evaluate("document.querySelector('.cg-truth-note').textContent"), /held-out types have no typed facts/, "Truth note wording");
  const facts = await evaluate(`({ label: document.querySelector('.cg-facts-from .cg-field-label')?.textContent, selects: document.querySelectorAll('.cg-toolbar .select-menu').length,
    groups: document.querySelectorAll('.cg-issue-group').length, open: document.querySelectorAll('.cg-issue-group[open]').length, pills: document.querySelectorAll('.cg-issues > .cg-issue').length,
    summary: document.querySelector('.cg-issues-summary')?.textContent ?? '' })`);
  assert.equal(facts.label, "Facts from:", "Facts-from control is unlabelled");
  assert.equal(facts.selects, 1, "Ontology Binder has selectors besides the binder menu: " + JSON.stringify(facts));
  assert.ok(facts.open === 0 && facts.pills === 0 && (binder.expected.length === 0 || (facts.groups > 0 && /P\d/.test(facts.summary))), "Answer key preview is not grouped: " + JSON.stringify(facts));
  await visit("#/ontology/binder/" + binder.id, "document.querySelector('.cg-binder .cg-source, .cg-binder .cg-binder-select')");
  const source = await evaluate("document.querySelector('.cg-binder-select ~ .cg-source, .cg-source')?.textContent ?? 'none'");
  assert.ok(/Generator truth|extracted/.test(source) || source === "none", "Default source label: " + source);
  await evaluate("window.slowFetch = window.fetch; window.fetch = (url, init) => String(url).includes('/api/evals') ? new Promise((resolve) => setTimeout(() => resolve(window.slowFetch(url, init)), 1500)) : window.slowFetch(url, init)");
  await visit("#/runs", "document.querySelector('.ev-page h1')");
  assert.ok(await evaluate("document.querySelectorAll('.ev-page .skel').length") > 0, "Evaluations showed no placeholders while loading");
  await checkViewport("Evaluations placeholders");
  await waitFor("document.querySelector('.ev-dataset .segmented') && !document.querySelector('.ev-page .skel')", "Evaluations did not replace its placeholders");
  await evaluate("window.fetch = window.slowFetch");
  await visit("#/runs", "document.querySelector('.ev-dataset .segmented')");
  await evaluate("[...document.querySelectorAll('button')].find(el => el.textContent.trim() === 'Dev')?.click()");
  await waitFor("document.querySelector('.ev-dataset')?.textContent.includes('tuned on')", "Evaluations dev split did not load");
  await checkViewport("Mobile Evaluations");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  await waitFor("document.querySelector('.ev-arm-head')", "Evaluation arms did not load");
  assert.equal(await evaluate("document.querySelectorAll('.skel').length"), 0, "Skeletons remain after the evaluation data loaded");
  await click(".ev-arm-head");
  await waitFor("document.querySelector('.ev-case-row')", "Evaluation arm did not open");
  await click(".ev-case-row");
  await waitFor("document.querySelector('.ev-case .case')", "Evaluation verdict did not load");
  const caseLink = await evaluate("location.hash");
  await send("Page.reload", { ignoreCache: true });
  await waitFor("document.querySelector('.ev-case .case')", "Evaluation case deep link did not restore");
  assert.equal(await evaluate("location.hash"), caseLink);
  for (const width of [1280, 1700]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false });
    await visit("#/runs", "document.querySelector('.ev-grid-metrics .ev-metric')");
    await waitFor("document.querySelector('.ev-grid-wide .ev-metric')", "Efficiency charts did not render");
    const layout = await evaluate(`(() => {
      const columns = (query) => new Set([...document.querySelectorAll(query + ' > .ev-metric')].map((card) => Math.round(card.getBoundingClientRect().left))).size;
      const rows = (query) => new Set([...document.querySelectorAll(query + ' > .ev-metric')].map((card) => Math.round(card.getBoundingClientRect().top))).size;
      const scale = (query) => { const chart = document.querySelector(query + ' .ev-chart'); return chart.getBoundingClientRect().width / chart.viewBox.baseVal.width; };
      const px = (query, selector) => parseFloat(getComputedStyle(document.querySelector(query + ' ' + selector)).fontSize) * scale(query);
      return { metricCount: document.querySelectorAll('.ev-grid-metrics > .ev-metric').length, metricColumns: columns('.ev-grid-metrics'), metricRows: rows('.ev-grid-metrics'), effColumns: columns('.ev-grid-wide'), effCount: document.querySelectorAll('.ev-grid-wide > .ev-metric').length,
        heading: [...document.querySelectorAll('h2.ev-section')].map((n) => n.textContent),
        scales: [scale('.ev-grid-metrics'), scale('.ev-grid-wide')], tick: [px('.ev-grid-metrics', '.ev-axis-label'), px('.ev-grid-wide', '.ev-axis-label')],
        label: [px('.ev-grid-metrics', '.ev-baseline-label, .ev-value'), px('.ev-grid-wide', '.ev-point-label')] };
    })()`);
    assert.equal(layout.metricColumns, Math.min(3, layout.metricCount), `Metric charts are not three across at ${width}: ` + JSON.stringify(layout));
    assert.equal(layout.metricRows, Math.ceil(layout.metricCount / 3), `Metric charts are not two rows at ${width}: ` + JSON.stringify(layout));
    assert.ok(layout.heading.includes("Efficiency") && !layout.heading.includes("Cost and latency"), "Efficiency section is not labelled: " + layout.heading);
    assert.equal(layout.effColumns, layout.effCount, `Efficiency charts are not one row at ${width}: ` + JSON.stringify(layout));
    assert.ok(Math.abs(layout.scales[0] - layout.scales[1]) < 0.01, "Efficiency charts are scaled differently from the metric charts: " + JSON.stringify(layout.scales));
    assert.ok(Math.abs(layout.tick[0] - layout.tick[1]) < 0.1 && layout.tick[1] >= 10, "Efficiency tick font differs or is too small: " + JSON.stringify(layout.tick));
    assert.equal(await evaluate("document.querySelectorAll('.ev-point.earlier, .ev-trend-point.earlier').length === 0 || (document.querySelectorAll('.ev-footnote').length >= 1 && /earlier build/.test(document.querySelector('.ev-footnote').textContent))"), true, "Earlier-build marks have no footnote");
    assert.equal(await evaluate("[...document.querySelectorAll('.ev-grid-wide h3')].some((n) => n.textContent.includes('tokens')) || document.querySelectorAll('.ev-grid-wide .ev-metric').length < 3"), true, "No tokens chart");
  }
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  const heights = await evaluate("['.ev-dataset .select-menu .chat-menu-button', '.ev-dataset .segmented'].map((q) => document.querySelector(q).getBoundingClientRect().height)");
  assert.equal(heights[0], heights[1], "Dataset menu matches the split toggle height");
  await evaluate("document.querySelector('.ev-dataset .select-menu .chat-menu-button').focus()");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowDown", code: "ArrowDown", windowsVirtualKeyCode: 40 });
  await waitFor("document.querySelector('.ev-dataset .chat-menu-list:not([hidden])') && document.activeElement.classList.contains('chat-menu-list')", "Dataset menu did not open from the keyboard");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await waitFor("document.querySelector('.ev-dataset .chat-menu-list').hidden", "Escape did not close the dataset menu");
  await click(".ev-dataset .select-menu .chat-menu-button");
  await waitFor("document.querySelector('.ev-dataset .chat-menu-list:not([hidden])')", "Dataset menu did not open");
  await evaluate("[...document.querySelectorAll('.ev-dataset .chat-menu-option')].find((o) => o.textContent.startsWith('Dataset v2')).click()");
  await waitFor("document.querySelector('.ev-dataset .select-menu .chat-menu-current')?.textContent === 'Dataset v2' && document.querySelector('.ev-page .notice')?.textContent.includes('No graded runs')", "Dataset switch did not show the new empty split");
  await visit("#/ontology", "document.querySelector('.ontology .onto-profile .chat-menu-current') && document.querySelector('.ontology .cg-board')");
  assert.equal(await evaluate("document.body.textContent.includes('How to read this graph') || Boolean(document.querySelector('.cg-howto'))"), false, "Ontology still has a How to read section");
  assert.match(await evaluate("document.querySelector('.onto-head p').textContent"), /requirements a clinical trial site must meet/, "Ontology blurb is not the new one");
  await click(".onto-profile .chat-menu-button");
  await waitFor("document.querySelector('.onto-profile .chat-menu-list:not([hidden])')", "Profile menu did not open");
  assert.deepEqual(await evaluate("[...document.querySelectorAll('.onto-profile .chat-menu-option-name')].map((n) => n.textContent)"),
    ["US drug study under an FDA IND", "US drug study without an IND"], "Profile option labels");
  const types = await evaluate(`(() => {
    const cards = [...document.querySelectorAll('.ref-card')];
    const docCards = cards.filter((card) => card.querySelector('summary')?.textContent.startsWith('Requirements that read') || card.querySelectorAll('summary').length === 3);
    return { total: cards.length, mono: cards.filter((card) => card.querySelector('.ref-sub')).length,
      noDesc: cards.filter((card) => !card.querySelector('.ref-desc')?.textContent.trim()).map((card) => card.querySelector('strong').textContent),
      slug: cards.filter((card) => /\\b[a-z]+_[a-z_0-9]+\\b/.test(card.querySelector('.ref-title').textContent)).length,
      docKinds: document.querySelectorAll('.ref-more summary').length && [...document.querySelectorAll('.ref-card')].filter((card) => [...card.querySelectorAll('summary')].some((summary) => /extracted fields/.test(summary.textContent) )).every((card) => [...card.querySelectorAll('summary')].some((summary) => /record kinds/.test(summary.textContent))) };
  })()`);
  assert.equal(types.mono, 0, "Document types still show their ids");
  assert.equal(types.slug, 0, "A type title shows a slug");
  assert.deepEqual(types.noDesc, [], "Types with no description: " + types.noDesc.join(", "));
  assert.equal(types.docKinds, true, "Document cards lack the record kinds section");
  for (const width of [1280, 1700]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false });
    for (const hash of ["#/ontology", "#/ontology/binder/" + binder.id + "/truth/"]) {
      await visit(hash, "document.querySelector('.cg-zoom') && document.querySelector('.cg-zoombar')");
      await new Promise((resolve) => setTimeout(resolve, 600));
      await waitFor("document.querySelector('.cg-zoom') && document.querySelector('.cg-zoombar') && document.querySelector('.cg-filters')", "Graph did not render at " + hash);
      const zoom = await evaluate(`(() => {
        const rect = (query) => { const el = document.querySelector(query); return el && el.getBoundingClientRect(); };
        const canvas = rect('.cg-zoom'), bar = rect('.cg-zoombar'), filters = rect('.cg-filters'), legend = rect('.cg-legends');
        const hit = (a, b) => a && b && a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
        const search = rect('.cg-filters .cg-search'), field = rect('.cg-filters .cg-zoombtn');
        const lanes = [...document.querySelectorAll('.cg-lane-title')].map((node) => node.textContent);
        const boxes = [...document.querySelectorAll('.cg-lane')].map((node) => node.getBoundingClientRect()).sort((a, b) => a.left - b.left);
        return { corner: Math.abs(canvas.right - bar.right - 10) <= 1 && Math.abs(bar.top - canvas.top - 10) <= 2, filters: hit(bar, filters), legend: hit(bar, legend),
          toolbar: filters.bottom <= canvas.top && search.height === 32 && field.height === 32 && Math.abs(search.top - field.top) <= 1 && filters.left - canvas.left < 2,
          howTo: document.body.textContent.includes('How to read this graph'), lanes: lanes.join('|'), staffWide: boxes[1] ? boxes[1].width >= 250 : false };
      })()`);
      assert.deepEqual(zoom, { corner: true, filters: false, legend: false, toolbar: true, howTo: false, lanes: zoom.lanes, staffWide: true }, `Graph controls at ${width} on ${hash}: ` + JSON.stringify(zoom));
      assert.match(zoom.lanes, /Staff records/, "Staff records lane is missing");
      assert.doesNotMatch(zoom.lanes, /Person documents/, "Old lane name remains");
    }
  }
  assert.deepEqual(errors, [], "Browser exceptions");
  console.log("Passed binder keyboard navigation, search, PDF, live activity, chat persistence, citations, follow-up, retry, trace, new chat, evaluation drill-down, dataset switching, and narrow layouts.");
} finally {
  await close();
}

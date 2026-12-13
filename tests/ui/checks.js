// Layout checks run inside the page. Each returns findings of { check, where, detail }.
// Text clipped with an ellipsis passes when it or a near ancestor has a title, so the full text is a hover away.
// An element opts out of one check with data-ui-allow="<check> ...".
(() => {
  const findings = [];
  const SLACK = 2;
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return false;
    const style = getComputedStyle(el);
    return style.visibility !== "hidden" && style.display !== "none" && el.closest("[hidden], .hidden") === null;
  };
  const allowed = (el, check) => el.closest(`[data-ui-allow~="${check}"]`) !== null;
  const titled = (el) => [el, el.parentElement, el.parentElement?.parentElement].some((n) => n?.hasAttribute?.("title"));
  const where = (el) => {
    const parts = [];
    for (let node = el; node && node !== document.body && parts.length < 4; node = node.parentElement) {
      const cls = typeof node.className === "string" ? node.className.trim().split(/\s+/).filter(Boolean).slice(0, 2) : [...(node.classList ?? [])].slice(0, 2);
      parts.unshift(node.tagName.toLowerCase() + cls.map((c) => `.${c}`).join(""));
    }
    return parts.join(" > ");
  };
  const text = (el) => (el.textContent ?? "").replace(/\s+/g, " ").trim().slice(0, 70);
  const report = (check, el, detail) => { if (!allowed(el, check)) findings.push({ check, where: where(el), detail }); };

  const main = document.querySelector("main, .content") ?? document.body;
  if ((main.innerText ?? "").trim().length < 40) findings.push({ check: "empty-view", where: "main", detail: "the view rendered almost no text" });

  const canvas = document.createElement("canvas").getContext("2d");
  for (const input of document.querySelectorAll("input[placeholder], textarea[placeholder]")) {
    if (!visible(input) || input.value) continue;
    const style = getComputedStyle(input);
    canvas.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    const room = input.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) - (input.type === "search" ? 18 : 0);
    const need = canvas.measureText(input.placeholder).width;
    if (need > room + SLACK) report("placeholder-cut", input, `"${input.placeholder}" needs ${Math.round(need)}px, has ${Math.round(room)}px`);
  }

  for (const el of document.querySelectorAll("body *:not(svg *)")) {
    if (!visible(el) || !el.firstChild || el.children.length > 3) continue;
    const style = getComputedStyle(el);
    const clips = ["hidden", "clip"].includes(style.overflowX) || style.textOverflow === "ellipsis";
    if (clips && !titled(el) && el.scrollWidth > el.clientWidth + SLACK && [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) {
      report("text-clipped", el, `"${text(el)}" is ${el.scrollWidth}px in ${el.clientWidth}px`);
    }
  }

  const CONTROL = "button, input:not([type=checkbox]):not([type=radio]), select, .segmented, a.btn, .btn";
  for (const row of document.querySelectorAll("body *:not(svg *)")) {
    if (!visible(row)) continue;
    const style = getComputedStyle(row);
    if (!style.display.includes("flex") || style.flexDirection.startsWith("column") || style.alignItems === "baseline") continue;
    const controls = [...row.children].filter((c) => c.matches(CONTROL) && visible(c) && !c.closest(".segmented")?.isSameNode(row));
    if (controls.length < 2) continue;
    const heights = controls.map((c) => c.getBoundingClientRect().height);
    if (Math.max(...heights) - Math.min(...heights) > SLACK) {
      report("control-heights", row, controls.map((c, i) => `${c.tagName.toLowerCase()}${c.textContent.trim() ? ` "${text(c).slice(0, 18)}"` : ""} ${Math.round(heights[i])}px`).join(", "));
    }
  }

  const page = document.querySelector(".page") ?? document.scrollingElement;
  if (page.scrollWidth > page.clientWidth + SLACK) {
    const limit = page.getBoundingClientRect().right;
    const culprit = [...page.querySelectorAll("*")].filter((el) => visible(el) && el.getBoundingClientRect().right > limit + SLACK)
      .find((el) => !el.parentElement || el.parentElement.getBoundingClientRect().right <= limit + SLACK);
    report("page-overflow", culprit ?? page, `page is ${page.scrollWidth}px wide in ${page.clientWidth}px`);
  }

  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const value = node.textContent.trim();
    const el = node.parentElement;
    if (/^(null|undefined|NaN|\[object Object\])$/.test(value) || /\b(undefined|NaN)\b|\[object Object\]/.test(value)) {
      if (el && visible(el) && !el.closest("pre, code, textarea")) report("raw-value", el, `shows "${value.slice(0, 60)}"`);
    }
  }

  for (const svg of document.querySelectorAll("svg")) {
    if (!visible(svg)) continue;
    const rects = [...svg.querySelectorAll("rect")].filter(visible).map((el) => ({ el, box: el.getBoundingClientRect() }));
    const siblings = (label) => rects.filter(({ el }) => el.parentNode === label.parentNode);
    for (const label of svg.querySelectorAll("text")) {
      if (!visible(label) || !label.textContent.trim()) continue;
      const box = label.getBoundingClientRect();
      const start = { x: box.left + 2, y: box.top + box.height / 2 };
      const holders = siblings(label).filter(({ box: r }) => start.x >= r.left && start.x <= r.right && start.y >= r.top && start.y <= r.bottom)
        .sort((a, b) => a.box.width * a.box.height - b.box.width * b.box.height);
      const holder = holders[0];
      if (holder && box.right > holder.box.right + SLACK) {
        report("svg-text-overflow", label, `"${text(label)}" runs ${Math.round(box.right - holder.box.right)}px past its box`);
      }
    }
  }
  return findings;
})()

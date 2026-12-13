function documentCitation(target) {
  const [encodedPath, fragment = ""] = target.trim().split("#", 2);
  const path = decodeHashPart(encodedPath).replace(/^\.\//, "");
  if (!/\.pdf$/i.test(path) || /[:\\\x00-\x1f]/.test(path) ||
      path.split("/").some((part) => !part || part === "." || part === "..")) return null;
  const page = /^page=([1-9]\d*)$/i.exec(fragment)?.[1];
  return { path, page };
}

function markdownLink(label, target, binder) {
  const citation = binder && documentCitation(target);
  if (citation) {
    return h("a", { href: binderHash(binder, citation.path, citation.page), title: citation.path }, label);
  }
  try {
    const url = new URL(target);
    if (["https:", "http:"].includes(url.protocol)) {
      return h("a", { href: url.href, target: "_blank", rel: "noopener noreferrer" }, label);
    }
  } catch {
    return label;
  }
  return label;
}

function chatInline(text, binder) {
  const tokens = /(\x60[^\x60\n]+\x60|\[[^\]\n]+\]\((?:<[^>\n]+>|[^)\n]+)\)|\*\*[^*\n]+\*\*|\*[^*\n]+\*)/g;
  return text.split(tokens).map((part, index) => {
    if (index % 2 === 0) return part;
    const link = /^\[([^\]]+)\]\(<?([^>]+?)>?\)$/.exec(part);
    if (link) return markdownLink(link[1], link[2], binder);
    if (part[0] === "\x60") {
      const value = part.slice(1, -1);
      return binder && documentCitation(value) ? markdownLink(value, value, binder) : h("code", {}, value);
    }
    return part.startsWith("**") ? h("strong", {}, part.slice(2, -2)) : h("em", {}, part.slice(1, -1));
  });
}

function markdownTableCells(line) {
  return line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());
}

function renderChatMarkdown(text, binder) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks = [];
  const itemPattern = /^(?:([-*+])|(\d+)[.)])\s+(.+)$/;
  const divider = /^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$/;
  const fence = /^\s*\x60{3,}/;
  const heading = /^#{1,6}\s+(.+)$/;
  const quote = /^>\s?/;
  const inline = (value) => chatInline(value, binder);
  for (let index = 0; index < lines.length;) {
    const line = lines[index++].trim();
    if (!line) continue;
    if (fence.test(line)) {
      const code = [];
      while (index < lines.length && !fence.test(lines[index])) code.push(lines[index++]);
      if (index < lines.length) index++;
      blocks.push(h("pre", {}, h("code", {}, code.join("\n"))));
    } else if (heading.test(line)) {
      blocks.push(h("h3", {}, inline(heading.exec(line)[1])));
    } else if (line.includes("|") && divider.test(lines[index] ?? "")) {
      const fields = markdownTableCells(line);
      index++;
      const rows = [];
      while (index < lines.length && lines[index].includes("|")) {
        const cells = markdownTableCells(lines[index++]);
        rows.push(h("tr", {}, fields.map((_, column) => h("td", {}, inline(cells[column] ?? "")))));
      }
      blocks.push(h("div", { class: "table-card" }, h("table", { class: "table" },
        h("thead", {}, h("tr", {}, fields.map((field) => h("th", { scope: "col" }, inline(field))))),
        h("tbody", {}, rows))));
    } else if (itemPattern.test(line)) {
      const first = itemPattern.exec(line);
      const ordered = first[2] !== undefined;
      const items = [h("li", {}, inline(first[3]))];
      while (index < lines.length) {
        const next = itemPattern.exec(lines[index].trim());
        if (!next || (next[2] !== undefined) !== ordered) break;
        items.push(h("li", {}, inline(next[3])));
        index++;
      }
      blocks.push(h(ordered ? "ol" : "ul", ordered ? { start: first[2] } : {}, items));
    } else if (quote.test(line)) {
      const quoted = [line.replace(quote, "")];
      while (index < lines.length && quote.test(lines[index].trim())) quoted.push(lines[index++].trim().replace(quote, ""));
      blocks.push(h("blockquote", {}, inline(quoted.join(" "))));
    } else {
      const paragraph = [line];
      while (index < lines.length) {
        const next = lines[index].trim();
        if (!next || itemPattern.test(next) || heading.test(next) || fence.test(next) || quote.test(next) ||
            (next.includes("|") && divider.test(lines[index + 1] ?? ""))) break;
        paragraph.push(next);
        index++;
      }
      blocks.push(h("p", {}, inline(paragraph.join(" "))));
    }
  }
  return h("div", { class: "prose chat-markdown" }, blocks);
}

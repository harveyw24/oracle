(() => {
  const manifestUrl = window.ORACLE_STATIC;
  if (!manifestUrl) return;

  const memory = () => {
    const rows = new Map();
    return {
      getItem: (key) => (rows.has(key) ? rows.get(key) : null),
      setItem: (key, value) => rows.set(key, String(value)),
      removeItem: (key) => rows.delete(key),
      clear: () => rows.clear(),
    };
  };
  for (const name of ["localStorage", "sessionStorage"]) {
    try {
      window[name].getItem("probe");
    } catch {
      Object.defineProperty(window, name, { value: memory(), configurable: true });
    }
  }
  const jar = new Map();
  Object.defineProperty(document, "cookie", {
    configurable: true,
    get: () => [...jar].map(([key, value]) => `${key}=${value}`).join("; "),
    set: (text) => {
      const [pair] = String(text).split(";");
      const at = pair.indexOf("=");
      jar.set(pair.slice(0, at).trim(), pair.slice(at + 1));
    },
  });

  const realFetch = window.fetch.bind(window);
  const NO_CHAT = "Chat needs the local server.";

  async function readGzip(url) {
    let bytes = new Uint8Array(await (await realFetch(url)).arrayBuffer());
    // Hosts that refuse .gz files get the gzip bytes as a base64 JSON string.
    if (bytes[0] === 0x22) bytes = Uint8Array.from(atob(JSON.parse(new TextDecoder().decode(bytes))), (c) => c.charCodeAt(0));
    if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return new TextDecoder().decode(bytes);
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    return new Response(stream).text();
  }

  const manifest = readGzip(manifestUrl).then(JSON.parse);
  const bundles = new Map();
  function bundle(name) {
    if (!bundles.has(name)) bundles.set(name, readGzip(`data/${name}`).then(JSON.parse));
    return bundles.get(name);
  }

  async function lookup(key) {
    const { index, bundles: names } = await manifest;
    const entry = index[key];
    if (entry === undefined) return undefined;
    const [at, stored] = Array.isArray(entry) ? entry : [entry, key];
    return (await bundle(names[at]))[stored];
  }

  const chosenDataset = (params, base) => {
    const cookie = document.cookie.split("; ").find((part) => part.startsWith("dataset="));
    return params.get("dataset") || (cookie && decodeURIComponent(cookie.slice(8))) || base.default;
  };

  function canonical(url) {
    const path = url.pathname.split("/").map(decodeURIComponent).join("/");
    const rest = [...url.searchParams].filter(([key]) => key !== "dataset").sort(([a], [b]) => (a < b ? -1 : 1));
    return rest.length ? `${path}?${rest.map(([key, value]) => `${key}=${value}`).join("&")}` : path;
  }

  async function resolve(url) {
    const base = await manifest;
    const path = canonical(url);
    const dataset = chosenDataset(url.searchParams, base);
    const own = await lookup(`${dataset}|${path}`);
    const shared = own === undefined || own.__overlay ? await lookup(`*|${path}`) : undefined;
    if (own === undefined) return shared;
    return own.__overlay ? { ...shared, ...own.__overlay } : own;
  }

  const json = (body, status = 200) =>
    new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

  window.fetch = async (input, init = {}) => {
    const url = new URL(typeof input === "string" || input instanceof URL ? input : input.url, location.href);
    if (!url.pathname.startsWith("/api/")) return realFetch(input, init);
    const method = (init.method ?? "GET").toUpperCase();
    if (method !== "GET") return json({ detail: NO_CHAT }, 503);
    const body = await resolve(url);
    if (body === undefined) return json({ detail: "Not included in the shared copy" }, 404);
    return json(body);
  };

  const FILE = /^\/api\/binders\/[^/]+\/files\/.+$/;
  const blobs = new Map();
  function pdfUrl(url) {
    if (!blobs.has(url.pathname)) {
      blobs.set(url.pathname, resolve(url).then((base64) => {
        if (typeof base64 !== "string") return null;
        const bytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0));
        return URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
      }));
    }
    return blobs.get(url.pathname);
  }

  const setAttribute = Element.prototype.setAttribute;
  Element.prototype.setAttribute = function (name, value) {
    const frame = this.tagName === "IFRAME" && name === "src";
    const link = this.tagName === "A" && name === "href";
    if (!(frame || link) || typeof value !== "string" || !value.startsWith("/api/binders/")) return setAttribute.call(this, name, value);
    const [path, fragment] = value.split("#");
    const url = new URL(path, location.origin);
    if (!FILE.test(url.pathname)) return setAttribute.call(this, name, value);
    setAttribute.call(this, name, frame ? "about:blank" : "#");
    pdfUrl(url).then((blob) => {
      if (blob) setAttribute.call(this, name, fragment ? `${blob}#${fragment}` : blob);
      else if (frame) this.replaceWith(missing());
    });
  };

  function missing() {
    const note = document.createElement("p");
    note.className = "muted";
    note.textContent = "This document is not included in the shared copy.";
    return note;
  }
})();

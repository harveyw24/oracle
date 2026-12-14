"""Static read-only export of the dashboard: the frontend plus every GET response the UI can request, in bundles."""

import base64
import gzip
import hashlib
import json
import re
import shutil
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient

from oracle.synth.dataset import SPLITS
from oracle.web.app import STATIC, create_app, datasets

MAX_FILES = 240
MAX_FILE_BYTES = 30 * 2**20
SHARED = "*"
TARGETS = {"core": 6_000_000, "run": 10_000_000, "trace": 10_000_000, "pdf": 4_000_000}
CASE_ROUTE = re.compile(r"^/api/runs/[^/]+/models/[^/]+/binders/[^/]+$")
UNREAD_CASE_FIELDS = ("trace", "steps", "prompt")
CHAT_NOTE = "Chat needs the local server."


def canonical(path: str, query: dict[str, str] | None = None) -> str:
    rest = "&".join(f"{key}={value}" for key, value in sorted((query or {}).items()) if key != "dataset")
    return f"{path}?{rest}" if rest else path


def route(*parts: str) -> str:
    return "/api/" + "/".join(parts)


class Collector:
    def __init__(self, data_root: Path, runs_root: Path | None) -> None:
        self.client = TestClient(create_app(data_root, runs_root))
        self.items: list[tuple[str, str, str, bytes]] = []
        self.missing: list[str] = []

    def get(self, group: str, dataset: str, path: str, query: dict[str, str] | None = None, shared: bool = False):
        parts = path.split("/")
        url = "/".join(quote(part, safe="") if i > 2 else part for i, part in enumerate(parts))
        response = self.client.get(url, params={**(query or {}), "dataset": dataset})
        key = f"{SHARED if shared else dataset}|{canonical(path, query)}"
        if response.status_code != 200:
            self.missing.append(f"{response.status_code} {key}")
            return None
        if path.endswith(".pdf"):
            self.items.append((group, key, path, response.content))
            return None
        data = response.json()
        trimmed = {k: v for k, v in data.items() if k not in UNREAD_CASE_FIELDS} if CASE_ROUTE.match(path) else data
        self.items.append((group, key, path, dump(trimmed)))
        return data


def collect(
    data_root: Path, runs_root: Path | None = None, only_binders: int | None = None, only_runs: int | None = None
) -> tuple[Collector, dict]:
    got = Collector(data_root, runs_root)
    versions = list(datasets(data_root))
    latest = versions[-1]
    seen_shared: set[str] = set()

    def shared(group: str, dataset: str, path: str, query: dict[str, str] | None = None):
        if f"{path}{query}" in seen_shared:
            return None
        seen_shared.add(f"{path}{query}")
        return got.get(group, dataset, path, query, shared=True)

    for dataset in versions:
        got.get("core", dataset, "/api/datasets")
        got.get("core", dataset, "/api/datasets", {"summary": "false"})
        got.get("core", dataset, "/api/ontology")
        binders = got.get("core", dataset, "/api/binders") or []
        for row in binders[:only_binders]:
            group = f"pdf:{dataset}:{row['id']}"
            detail = got.get(f"binder:{dataset}", dataset, route("binders", row["id"]))
            got.get(f"binder:{dataset}", dataset, route("binders", row["id"], "truth"))
            got.get(f"binder:{dataset}", dataset, route("data", row["split"], row["id"], "concepts"))
            for document in detail["documents"] if detail else []:
                got.get(group, dataset, route("binders", row["id"], "files", *document.split("/")))
        for split in SPLITS:
            bench = got.get("core", dataset, "/api/evals", {"split": split})
            for version in (bench or {}).get("versions", []):
                shared("core", dataset, route("agents", version["name"]))
        for run in (got.get("core", dataset, "/api/runs") or [])[:only_runs]:
            group = f"run:{run['id']}"
            got.get(group, dataset, route("runs", run["id"], "split"))
            for model in run["models"]:
                for case in model["cases"]:
                    base = route("runs", run["id"], "models", model["name"], "binders", case["id"])
                    got.get(f"{group}:{case['id']}", dataset, base)
                    if case.get("has_graph"):
                        got.get(group, dataset, f"{base}/graph")
                        got.get(group, dataset, f"{base}/concepts")
        for run in (got.get("core", dataset, "/api/agent/runs") or [])[:only_runs]:
            for arm in run["arms"]:
                for case in arm["cases"]:
                    path = route(
                        "agent", "runs", run["id"], "models", arm["name"], "binders", case["binder_id"], "trace"
                    )
                    shared(f"trace:{run['id']}", dataset, path)
        options = got.get("core", dataset, "/api/agent/chat/options")
        if options is not None:
            got.items.pop()
            options["models"] = [{**model, "available": False} for model in options["models"]]
            got.items.append(("core", f"{dataset}|/api/agent/chat/options", "", dump(options)))
        conversations = got.get("core", dataset, "/api/agent/chat/conversations") or []
        for row in conversations:
            got.get("core", dataset, route("agent", "chat", "conversations", row["id"]))
    return got, {"default": latest, "datasets": versions}


def split_by_dataset(items: list, versions: list[str]) -> list:
    """Store each JSON response once: fields equal in every dataset go under the shared key, the rest per dataset."""
    families: dict[str, dict[str, tuple]] = {}
    out = []
    for item in items:
        group, key, path, body = item
        dataset, _, url = key.partition("|")
        if path.endswith(".pdf") or dataset == SHARED:
            out.append(item)
        else:
            families.setdefault(url, {})[dataset] = item
    for url, found in families.items():
        parsed = {dataset: json.loads(item[3]) for dataset, item in found.items()}
        first = next(iter(found.values()))
        if len(found) == len(versions) and all(isinstance(body, dict) for body in parsed.values()):
            fields = {name for body in parsed.values() for name in body}
            common = {
                name for name in fields if len({json.dumps(body.get(name, "\0")) for body in parsed.values()}) == 1
            }
            out.append(
                (
                    first[0],
                    f"{SHARED}|{url}",
                    url,
                    dump({n: v for n, v in next(iter(parsed.values())).items() if n in common}),
                )
            )
            for dataset, body in parsed.items() if common != fields else []:
                rest = {name: value for name, value in body.items() if name not in common}
                out.append((found[dataset][0], f"{dataset}|{url}", url, dump({"__overlay": rest})))
        else:
            out.extend(found.values())
    return out


def dump(value) -> bytes:
    return json.dumps(value, separators=(",", ":")).encode()


def write_gz(path: Path, raw: bytes) -> None:
    path.write_bytes(gzip.compress(raw, 9, mtime=0))


def pack(items: Iterable[tuple[str, str, str, bytes]], out: Path) -> dict:
    """Write bundles by kind, never splitting a group across bundles unless it alone exceeds the target.

    Identical bodies are stored once and every other key is an alias to the stored one.
    """
    data = out / "data"
    data.mkdir(parents=True)
    names: list[str] = []
    index: dict[str, int | list] = {}
    first: dict[str, str] = {}
    aliases: list[tuple[str, str]] = []
    open_bundles: dict[str, tuple[dict, int, str]] = {}
    counters: dict[str, int] = {}

    def flush(kind: str) -> None:
        content, _, _ = open_bundles.pop(kind)
        name = f"{kind}-{counters.get(kind, 0):02d}.json.gz"
        counters[kind] = counters.get(kind, 0) + 1
        write_gz(data / name, dump(content))
        index.update(dict.fromkeys(content, len(names)))
        names.append(name)

    for group, key, path, body in items:
        kind = group.split(":")[0]
        kind = "run" if kind == "binder" else kind
        digest = hashlib.sha1(body).hexdigest()
        if digest in first:
            aliases.append((key, first[digest]))
            continue
        first[digest] = key
        pdf = path.endswith(".pdf")
        value = base64.b64encode(body).decode() if pdf else json.loads(body)
        content, size, last = open_bundles.get(kind, ({}, 0, group))
        if content and last != group and size + len(body) > TARGETS[kind]:
            flush(kind)
            content, size = {}, 0
        content[key] = value
        open_bundles[kind] = (content, size + len(body) * (4 if pdf else 3) // 3, group)
    for kind in list(open_bundles):
        flush(kind)
    compact: dict[str, int | list] = dict(index)
    for key, original in aliases:
        compact[key] = [index[original], original]
    return {"bundles": names, "index": compact}


def export_static(
    data_root: Path,
    out: Path,
    runs_root: Path | None = None,
    only_binders: int | None = None,
    only_runs: int | None = None,
) -> dict:
    if out.exists():
        shutil.rmtree(out)
    got, meta = collect(data_root, runs_root, only_binders, only_runs)
    out.mkdir(parents=True)
    manifest = {**meta, **pack(split_by_dataset(got.items, meta["datasets"]), out)}
    write_gz(out / "data" / "manifest.json.gz", dump(manifest))
    shutil.copytree(STATIC, out / "static", ignore=shutil.ignore_patterns("index.html"))
    page = (STATIC / "index.html").read_text().replace('"/static/', '"static/')
    page = page.replace(
        '<script src="static/graph_view.js" defer>',
        '<script>window.ORACLE_STATIC = "data/manifest.json.gz";</script>\n'
        '  <script src="static/static_mode.js" defer></script>\n  <script src="static/graph_view.js" defer>',
        1,
    )
    (out / "index.html").write_text(page)
    files = [path for path in out.rglob("*") if path.is_file()]
    return {
        "files": len(files),
        "bytes": sum(path.stat().st_size for path in files),
        "largest": max((path.stat().st_size for path in files), default=0),
        "missing": got.missing,
    }

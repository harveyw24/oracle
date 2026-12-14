"""Freeze manifest: a sha256 for every holdout file and every answer key, so a frozen benchmark cannot drift.

PYTHONPATH=src python -m oracle.synth.freeze write [data] [name]   record data/freeze.json as dataset `name` (v1)
PYTHONPATH=src python -m oracle.synth.freeze check [data]   exit 1 if any file was added, removed or changed
"""

import json
import sys
from datetime import date
from functools import cache
from hashlib import sha256
from pathlib import Path

from oracle.synth.dataset import KEYS

MANIFEST = "freeze.json"
FROZEN = ("holdout", KEYS)


@cache
def file_digest(path: Path, mtime_ns: int, size: int) -> str:
    return sha256(path.read_bytes()).hexdigest()


def digests(data: Path) -> dict[str, str]:
    """Files are hashed once per (mtime, size), so the dashboard can re-check the freeze on every request."""
    return {
        path.relative_to(data).as_posix(): file_digest(path, (info := path.stat()).st_mtime_ns, info.st_size)
        for folder in FROZEN
        for path in sorted((data / folder).rglob("*"))
        if path.is_file()
    }


def write(data: Path, name: str = "v1") -> Path:
    path = data / MANIFEST
    files = digests(data)
    manifest = {"dataset": name, "frozen": date.today().isoformat(), "algorithm": "sha256", "files": files}
    path.write_text(json.dumps(manifest, indent=1) + "\n")
    return path


def fingerprint(files: dict[str, str]) -> str:
    return sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:12]


def dataset(data: Path) -> dict | None:
    """The frozen dataset's name and whether the files on disk still match it, for run manifests and the dashboard."""
    if not (data / MANIFEST).exists():
        return None
    manifest = json.loads((data / MANIFEST).read_text())
    return {
        "name": manifest.get("dataset"),
        "frozen": manifest.get("frozen"),
        "fingerprint": fingerprint(manifest["files"]),
        "matches": not drift(data),
    }


def drift(data: Path) -> list[str]:
    """Files added, removed or changed since the manifest was written."""
    recorded = json.loads((data / MANIFEST).read_text())["files"]
    current = digests(data)
    return sorted(
        [f"added {p}" for p in current.keys() - recorded.keys()]
        + [f"removed {p}" for p in recorded.keys() - current.keys()]
        + [f"changed {p}" for p in current.keys() & recorded.keys() if current[p] != recorded[p]]
    )


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "check"
    data = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("data")
    if command == "write":
        name = sys.argv[3] if len(sys.argv) > 3 else "v1"
        print(f"wrote {write(data, name)} as dataset {name} ({len(digests(data))} files)")
        return
    if command != "check":
        raise SystemExit("usage: python -m oracle.synth.freeze write|check [data]")
    problems = drift(data)
    print("\n".join(problems) or f"{len(digests(data))} files match {data / MANIFEST}")
    raise SystemExit(1 if problems else 0)


if __name__ == "__main__":
    main()

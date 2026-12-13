"""Extraction quality monitor: compare each extracted document with its truth document, field by field.
Reads the extraction cache without calling a model unless --fresh. Not a benchmark; it finds extraction gaps."""

import argparse
import contextlib
import json
import re
import shutil
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel

import oracle.documents as documents_module
from oracle import ocr
from oracle.binder import person_key, protocol_key, same_site_name
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.extract import VARIANTS, Cached, extract_binder, extract_document, read_pdf, rejoin_wrapped_dates
from oracle.graph.profiles import ProfileId
from oracle.graph.workflow import verify_binder
from oracle.harness import NoCalls
from oracle.llm import Metered, connect
from oracle.synth.dataset import SPLITS, binder_dirs, load_truth

CACHE = Path(".cache/extract")
OUT = Path("runs/extraction-quality")
EXAMPLES = 3
PERSON_FIELDS = {
    "name",
    "person_name",
    "investigator_name",
    "principal_investigator",
    "signer",
    "monitor",
    "received_by",
    "sub_investigators",
    "attendees",
}
SITE_FIELDS = {"irb_name", "site_name", "laboratory_name", "sponsor"}
ENTRY_KEYS = ("name", "code", "asset_id", "lot", "shipment_id", "item")


def scalar(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, date):
        return value.isoformat()
    return value


def text_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


def same_value(field: str, truth: Any, extracted: Any) -> bool:
    """Dates and booleans compare exactly, people ignoring titles and degrees, sites by shared words, text by case."""
    if truth == extracted:
        return True
    if not isinstance(truth, str) or not isinstance(extracted, str):
        return False
    if field in PERSON_FIELDS:
        return bool(person_key(truth)) and person_key(truth) == person_key(extracted)
    if field in SITE_FIELDS or field == "name":
        return text_key(truth) == text_key(extracted) or same_site_name(truth, extracted)
    if field == "protocol_number":
        return protocol_key(truth) == protocol_key(extracted)
    return text_key(truth) == text_key(extracted)


def present(value: Any) -> bool:
    return value is not None and value != [] and value != ""


def entry_key(item: Any, index: int) -> str:
    if isinstance(item, BaseModel):
        data = item.model_dump()
        if "entry_date" in data:
            return f"{scalar(data['entry_date'])}|{data.get('transaction')}|{data.get('reference')}"
        for key in ENTRY_KEYS:
            if data.get(key):
                return person_key(data[key]) if key == "name" else text_key(str(data[key]))
    return f"#{index}"


def keyed(items: list) -> dict[str, Any]:
    seen: Counter = Counter()
    out = {}
    for index, item in enumerate(items):
        base = entry_key(item, index)
        out[f"{base}~{seen[base]}"] = item
        seen[base] += 1
    return out


def leaves(model: BaseModel | None, prefix: str = "") -> dict[str, tuple[str, str, Any]]:
    """Flatten a fact model to {path: (owner class, field name, value)}. A list of models is one path per sub-field
    holding {entry key: value}, plus an `entries[]`-style path holding the entry keys."""
    out: dict[str, tuple[str, str, Any]] = {}
    if model is None:
        return out
    owner = type(model).__name__
    for name in type(model).model_fields:
        if name == "doc_type" or (owner == "Other" and name == "description"):
            continue
        value = getattr(model, name)
        path = f"{prefix}{name}"
        if isinstance(value, BaseModel):
            out.update(leaves(value, f"{path}."))
        elif isinstance(value, list) and value and isinstance(value[0], BaseModel):
            rows = keyed(value)
            out[f"{path}[]"] = (owner, name, frozenset(rows))
            for key, row in rows.items():
                for sub, (sub_owner, sub_name, sub_value) in leaves(row).items():
                    existing = out.get(f"{path}[].{sub}", (sub_owner, sub_name, {}))
                    out[f"{path}[].{sub}"] = (sub_owner, sub_name, {**existing[2], key: sub_value})
        elif isinstance(value, list):
            out[path] = (owner, name, frozenset(scalar(v) for v in value))
        else:
            out[path] = (owner, name, scalar(value))
    return out


def compare_leaf(name: str, truth: Any, extracted: Any) -> list[tuple[str, Any, Any]]:
    """Outcomes ('match', 'wrong', 'missing', 'spurious') for one path, with the values behind each."""
    if isinstance(truth, dict) or isinstance(extracted, dict):
        truth, extracted = truth or {}, extracted or {}
        out = []
        for key in truth:
            out += compare_leaf(name, truth[key], extracted.get(key))
        return out + [("spurious", None, v) for k, v in extracted.items() if k not in truth and present(v)]
    if isinstance(truth, frozenset) or isinstance(extracted, frozenset):
        truth, extracted = truth or frozenset(), extracted or frozenset()
        if not truth:
            return [("spurious", None, sorted(extracted, key=str))] if extracted else []
        if not extracted:
            return [("missing", sorted(truth, key=str), None)]
        if len(truth) == len(extracted) and all(any(same_value(name, t, e) for e in extracted) for t in truth):
            return [("match", None, None)]
        return [("wrong", sorted(truth, key=str), sorted(extracted, key=str))]
    if not present(truth):
        return [("spurious", None, extracted)] if present(extracted) else []
    if not present(extracted):
        return [("missing", truth, None)]
    return [("match", None, None) if same_value(name, truth, extracted) else ("wrong", truth, extracted)]


def compare_documents(truth: Document, extracted: Document) -> dict[str, list[tuple[str, Any, Any]]]:
    """{path: outcomes} over every field of the truth document. Both documents must have the same type."""
    expected, got = leaves(truth.facts), leaves(extracted.facts)
    empty = (None, None, None)
    return {
        path: compare_leaf((got.get(path) or expected[path])[1], expected.get(path, empty)[2], got.get(path, empty)[2])
        for path in {**expected, **got}
    }


class Reads:
    """Fields the requirement rules read, found by running them on truth documents with attribute access recorded."""

    def __init__(self) -> None:
        self.seen: set[tuple[str, str]] = set()

    @contextlib.contextmanager
    def recording(self):
        classes = [
            c
            for c in vars(documents_module).values()
            if isinstance(c, type) and issubclass(c, BaseModel) and c is not BaseModel
        ]
        original = {c: c.__dict__.get("__getattribute__") for c in classes}
        seen = self.seen

        def make(cls):
            fields = cls.model_fields

            def watch(instance, name):
                if name in fields:
                    seen.add((type(instance).__name__, name))
                return object.__getattribute__(instance, name)

            return watch

        for cls in classes:
            cls.__getattribute__ = make(cls)
        try:
            yield
        finally:
            for cls, previous in original.items():
                if previous is None:
                    del cls.__getattribute__
                else:
                    cls.__getattribute__ = previous

    def run(self, binder: Path) -> None:
        truth = load_truth(binder)
        context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
        profile = ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND
        with self.recording():
            verify_binder(truth.documents, context, profile)


def prepare_copy(binder: Path, target: Path, cache: Path) -> Path:
    """The PDFs as the harness gives them to extraction: image-only pages carry their OCR text layer."""
    root = target / binder.name
    shutil.copytree(binder / "binder", root)
    ocr.add_text_layers(root, cache / "scan-text")
    return root


def extract_paths(
    llm, root: Path, variant: str, workers: int
) -> tuple[dict[str, Document], dict[str, str], list[str], dict]:
    """The harness's own extraction path. A cache-only run that meets an uncached call reads document by document so
    the misses can be listed."""
    try:
        extraction = extract_binder(llm, root, workers=workers, variant=variant)
    except RuntimeError as error:
        if "not cached" not in str(error):
            raise
        return (*extract_each(llm, root, variant, workers), {})
    documents = {d.path: d for d in extraction.documents}
    return documents, dict(extraction.errors), [], dict(extraction.notes)


def extract_each(llm, root: Path, variant: str, workers: int) -> tuple[dict[str, Document], dict[str, str], list[str]]:
    chosen = VARIANTS[variant]
    documents: dict[str, Document] = {}
    errors: dict[str, str] = {}
    misses: list[str] = []

    def one(rel: str) -> tuple[Document | None, str | None, bool]:
        try:
            text = read_pdf(root / rel)
            if not text:
                return None, "no extractable text", False
            text = rejoin_wrapped_dates(text) if chosen.rejoin_dates else text
            document, error = extract_document(llm, rel, text, chosen)
            return document, error, False
        except RuntimeError as error:
            if "not cached" in str(error):
                return None, None, True
            return None, str(error).splitlines()[0], False
        except (OSError, ValueError) as error:
            return None, str(error).splitlines()[0], False

    rels = sorted(p.relative_to(root).as_posix() for p in root.rglob("*.pdf") if p.is_file())
    with ThreadPoolExecutor(workers) as pool:
        for rel, (document, error, missed) in zip(rels, pool.map(one, rels), strict=True):
            if missed:
                misses.append(rel)
            elif document is not None:
                documents[rel] = document
            if error:
                errors[rel] = error
    return documents, errors, misses


def note_path(field_path: str) -> str:
    return re.sub(r"\.\d+(?=\.|$)", "[]", field_path)


def overlaps(a: str, b: str) -> bool:
    return a == b or a.startswith(f"{b}.") or b.startswith(f"{a}.") or a.startswith(f"{b}[]") or b.startswith(f"{a}[]")


class NoteTally:
    """Whether the extractor's notes point at the values it actually got wrong or missed."""

    def __init__(self) -> None:
        self.counts: Counter = Counter()
        self.kinds: Counter = Counter()

    def add(self, notes: list, errors: set[str], documents_read: int = 1) -> None:
        paths = [note_path(n.field) for n in notes]
        self.counts["documents"] += documents_read
        self.counts["documents_with_notes"] += bool(notes)
        self.counts["notes"] += len(notes)
        self.counts["notes_on_errors"] += sum(any(overlaps(p, e) for e in errors) for p in paths)
        self.counts["errors"] += len(errors)
        self.counts["errors_noted"] += sum(any(overlaps(p, e) for p in paths) for e in errors)
        self.kinds.update(n.kind for n in notes)

    def summary(self) -> dict:
        c = self.counts
        return {
            **dict(c),
            "by_kind": dict(self.kinds),
            "precision": ratio(c["notes_on_errors"], c["notes"]),
            "error_recall": ratio(c["errors_noted"], c["errors"]),
        }


class Tally:
    def __init__(self) -> None:
        self.counts: Counter = Counter()
        self.examples: dict[str, list[dict]] = defaultdict(list)

    def add(self, outcome: str, binder: str, path: str, truth: Any, extracted: Any) -> None:
        self.counts[outcome] += 1
        if outcome in ("wrong", "missing", "spurious") and len(self.examples[outcome]) < EXAMPLES:
            self.examples[outcome].append(
                {"binder": binder, "path": path, "truth": shorten(truth), "extracted": shorten(extracted)}
            )

    def row(self) -> dict:
        present_count = self.counts["match"] + self.counts["wrong"] + self.counts["missing"]
        return {
            "truth_present": present_count,
            "match": self.counts["match"],
            "wrong": self.counts["wrong"],
            "missing": self.counts["missing"],
            "spurious": self.counts["spurious"],
            "accuracy": round(self.counts["match"] / present_count, 4) if present_count else None,
            "examples": dict(self.examples),
        }


def shorten(value: Any) -> Any:
    if isinstance(value, list):
        return [shorten(v) for v in value]
    if isinstance(value, str):
        return re.sub(r"~\d+$", "", value)[:80]
    return value if value is None or isinstance(value, (bool, int)) else str(value)[:80]


def type_coverage(data: Path) -> dict[str, dict[str, int]]:
    """Truth document counts per type in each split. Counts only; no extraction result is read."""
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {split: 0 for split in SPLITS})
    for split in SPLITS:
        for binder in binder_dirs(data, split):
            for document in load_truth(binder).documents:
                counts[document.facts.doc_type.value][split] += 1
    return counts


def split_tag(counts: dict[str, int]) -> str:
    present_in = [split for split, n in counts.items() if n]
    return "both" if len(present_in) == len(SPLITS) else f"{present_in[0]}-only" if present_in else "none"


def measure(
    data: Path, split: str, binders: list[str] | None, variant: str, model: str, fresh: bool, cache: Path, workers: int
) -> dict:
    chosen = VARIANTS[variant]
    selected = [b for b in binder_dirs(data, split) if not binders or b.name in binders]
    reads = Reads()
    for binder in binder_dirs(data, split):
        reads.run(binder)
    coverage = type_coverage(data)
    meter = Metered(connect(model)) if fresh else None
    scratch = tempfile.TemporaryDirectory()
    cache_dir = Path(scratch.name) / "cache" if fresh else cache / chosen.cache_namespace
    llm = Cached(meter, cache_dir) if meter else Cached(NoCalls(model), cache_dir)
    started = time.monotonic()

    fields: dict[tuple[str, str], Tally] = defaultdict(Tally)
    required: dict[tuple[str, str], bool] = {}
    confusion: dict[str, Counter] = defaultdict(Counter)
    per_type: dict[str, Counter] = defaultdict(Counter)
    per_binder: dict[str, dict] = {}
    misses: dict[str, list[str]] = {}
    errors: dict[str, dict[str, str]] = {}
    impacts: dict[str, dict] = {}
    notes = NoteTally()
    for binder in selected:
        truth = load_truth(binder)
        with tempfile.TemporaryDirectory() as work:
            root = prepare_copy(binder, Path(work), cache)
            extracted, binder_errors, binder_misses, binder_notes = extract_paths(llm, root, variant, workers)
        misses[binder.name], errors[binder.name] = binder_misses, binder_errors
        impacts[binder.name] = findings_impact(truth, extracted, binder_misses)
        row: Counter = Counter()
        for doc in truth.documents:
            kind = doc.facts.doc_type.value
            if doc.path in binder_misses:
                per_type[kind]["missed"] += 1
                row["missed"] += 1
                continue
            got = extracted.get(doc.path)
            per_type[kind]["docs"] += 1
            row["docs"] += 1
            if got is None:
                per_type[kind]["errors"] += 1
                row["errors"] += 1
                confusion[kind]["(error)"] += 1
                continue
            confusion[kind][got.facts.doc_type.value] += 1
            same_type = got.facts.doc_type == doc.facts.doc_type
            per_type[kind]["classified"] += same_type
            row["classified"] += same_type
            if not same_type:
                continue
            owners = {**leaves(got.facts), **leaves(doc.facts)}
            compared = compare_documents(doc, got)
            if chosen.notes:
                wrong = {p for p, outs in compared.items() if any(o in ("wrong", "missing") for o, _, _ in outs)}
                notes.add(binder_notes.get(doc.path, []), wrong)
            for path, outcomes in compared.items():
                owner, name, _ = owners[path]
                key = (kind, path)
                required[key] = (owner, name) in reads.seen
                for outcome, expected, actual in outcomes:
                    fields[key].add(outcome, binder.name, doc.path, expected, actual)
                    if outcome == "missing" and required[key]:
                        per_type[kind]["null_on_required"] += 1
                        row["null_on_required"] += 1
        per_binder[binder.name] = dict(row)
    seconds = round(time.monotonic() - started, 1)
    result = summarize(fields, required, confusion, per_type, per_binder, coverage)
    result.update(
        {
            "data": str(data),
            "split": split,
            "variant": variant,
            "extraction_model": model,
            "binders": [b.name for b in selected],
            "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "fresh": fresh,
            "findings_impact": impact_summary(impacts),
            "notes": notes.summary() if chosen.notes else None,
            "cache_misses": {k: v for k, v in misses.items() if v},
            "extraction_errors": {k: v for k, v in errors.items() if v},
            "cost": {"usd": round(meter.cost_usd, 4), "calls": meter.calls, "seconds": seconds} if meter else None,
        }
    )
    scratch.cleanup()
    return result


def finding_keys(documents: list[Document], truth) -> set[tuple[str, str]]:
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    profile = ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND
    return {(f.check, f.subject) for f in verify_binder(documents, context, profile)[0]}


def findings_impact(truth, extracted: dict[str, Document], misses: list[str]) -> dict:
    """Findings each extraction error changes when swapped alone into the truth binder, and all errors together."""
    baseline = finding_keys(truth.documents, truth)
    changed = []
    for index, doc in enumerate(truth.documents):
        if doc.path in misses:
            continue
        got = extracted.get(doc.path)
        if got is not None and got.facts == doc.facts:
            continue
        swapped = [*truth.documents[:index], *([got] if got else []), *truth.documents[index + 1 :]]
        keys = finding_keys(swapped, truth)
        added, removed = sorted(keys - baseline), sorted(baseline - keys)
        if added or removed:
            changed.append(
                {
                    "path": doc.path,
                    "truth_type": doc.facts.doc_type.value,
                    "extracted_type": got.facts.doc_type.value if got else "(error)",
                    "cause": "classification" if got and got.facts.doc_type != doc.facts.doc_type else "fields",
                    "added": [list(k) for k in added],
                    "removed": [list(k) for k in removed],
                }
            )
    whole = [d if d.path in misses else extracted.get(d.path) for d in truth.documents]
    keys = finding_keys([d for d in whole if d], truth)
    return {
        "documents": changed,
        "binder_added": [list(k) for k in sorted(keys - baseline)],
        "binder_removed": [list(k) for k in sorted(baseline - keys)],
    }


def impact_summary(impacts: dict[str, dict]) -> dict:
    rows = [row for impact in impacts.values() for row in impact["documents"]]
    by_cause: dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        by_cause[row["cause"]]["documents"] += 1
        by_cause[row["cause"]]["added"] += len(row["added"])
        by_cause[row["cause"]]["removed"] += len(row["removed"])
    return {
        "documents_changing_findings": len(rows),
        "by_cause": {k: dict(v) for k, v in sorted(by_cause.items())},
        "binder_added": sum(len(i["binder_added"]) for i in impacts.values()),
        "binder_removed": sum(len(i["binder_removed"]) for i in impacts.values()),
        "per_binder": impacts,
    }


def ratio(top: int, bottom: int) -> float | None:
    return round(top / bottom, 4) if bottom else None


def summarize(fields, required, confusion, per_type, per_binder, coverage) -> dict:
    types = {}
    for kind, counts in sorted(per_type.items()):
        rows = {path: tally.row() for (k, path), tally in fields.items() if k == kind}
        for path, row in rows.items():
            row["required"] = required[(kind, path)]
        matched = sum(r["match"] for r in rows.values())
        truth_present = sum(r["truth_present"] for r in rows.values())
        types[kind] = {
            "docs": counts["docs"],
            "missed": counts["missed"],
            "split": split_tag(coverage[kind]),
            "truth_docs": coverage[kind],
            "classification_accuracy": ratio(counts["classified"], counts["docs"]),
            "field_accuracy": ratio(matched, truth_present),
            "null_on_required": counts["null_on_required"],
            "fields": rows,
        }
    worst = sorted(
        (
            {
                "type": kind,
                "field": path,
                **{k: v for k, v in row.items() if k != "accuracy"},
                "accuracy": row["accuracy"],
            }
            for kind, info in types.items()
            for path, row in info["fields"].items()
            if row["truth_present"] and row["accuracy"] is not None and row["accuracy"] < 1
        ),
        key=lambda r: (r["accuracy"], -r["truth_present"]),
    )
    docs = sum(t["docs"] for t in types.values())
    classified = sum(c["classified"] for c in per_type.values())
    matched = sum(r["match"] for t in types.values() for r in t["fields"].values())
    truth_present = sum(r["truth_present"] for t in types.values() for r in t["fields"].values())
    return {
        "overall": {
            "docs": docs,
            "classification_accuracy": ratio(classified, docs),
            "field_accuracy": ratio(matched, truth_present),
            "null_on_required": sum(t["null_on_required"] for t in types.values()),
        },
        "classification": {
            "confusion": {k: dict(v) for k, v in sorted(confusion.items())},
            "off_diagonal": sorted(
                (
                    {"truth": t, "extracted": e, "count": n}
                    for t, row in confusion.items()
                    for e, n in row.items()
                    if e != t
                ),
                key=lambda r: -r["count"],
            ),
        },
        "types": types,
        "worst_fields": worst[:40],
        "per_binder": {
            b: {
                **row,
                "classification_accuracy": ratio(row.get("classified", 0), row.get("docs", 0)),
            }
            for b, row in per_binder.items()
        },
    }


def default_label(data: Path, split: str, variant: str, model: str) -> str:
    return f"{data.name}-{split}-{variant}-{model.rpartition(':')[2]}"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m oracle.diagnose quality", description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--split", default="dev", choices=SPLITS)
    parser.add_argument("--binders", nargs="*", help="binder ids to keep; default all in the split")
    parser.add_argument("--variant", default="v4", choices=sorted(VARIANTS))
    parser.add_argument("--extraction-model", required=True, help="the model whose cached extraction to read")
    parser.add_argument("--fresh", action="store_true", help="extract with an empty cache and record cost and seconds")
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--label")
    args = parser.parse_args(argv)
    if args.split == "holdout":
        print("holdout split: results are for a milestone, do not tune on them")
    result = measure(
        args.data, args.split, args.binders, args.variant, args.extraction_model, args.fresh, args.cache, args.workers
    )
    label = args.label or default_label(args.data, args.split, args.variant, args.extraction_model)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{label}.json").write_text(json.dumps(result, indent=1, default=str))
    overall = result["overall"]
    print(
        f"{label}: {overall['docs']} docs, classification {overall['classification_accuracy']}, "
        f"fields {overall['field_accuracy']}, null on required {overall['null_on_required']}"
    )
    for binder, paths in result["cache_misses"].items():
        print(f"  cache misses {binder}: {len(paths)} documents")
    print(f"wrote {OUT / f'{label}.json'}")


if __name__ == "__main__":
    main()

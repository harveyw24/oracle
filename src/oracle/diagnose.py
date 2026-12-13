"""Stage diagnosis. With `quality` as the first argument, run the extraction quality monitor instead.
Without --extract, run the graph verifier on truth documents and attribute each miss and extra.
With --extract, also extract the binder with that model and attribute each difference to ingestion."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from oracle import extraction_quality
from oracle.context import AuditContext
from oracle.extract import Cached, extract_binder
from oracle.graph.profiles import PROFILES, ProfileId
from oracle.graph.trace import build_trace, diff_traces
from oracle.llm import Metered, connect
from oracle.synth.dataset import SPLITS, binder_dirs, load_truth


def diagnose(binder: Path) -> dict:
    truth = load_truth(binder)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    profile = ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND
    trace = build_trace(truth.documents, context, profile)
    selected = build_trace(truth.documents, context)["selection"]["profile"]
    checks = {rule.check for rule in PROFILES[profile].rules}
    evaluated = set(trace["coverage"]["evaluated_checks"])
    expected = Counter((e.check, e.subject) for e in truth.expected)
    found = Counter((f["check"], f["subject"]) for f in trace["findings"])

    def why(check: str) -> str:
        if check not in checks:
            return "no rule in profile"
        if check not in evaluated:
            return "rule deferred"
        return "rule did not fire"

    return {
        "binder": binder.name,
        "profile": profile.value,
        "auto_profile": selected,
        "expected": len(expected),
        "found": sum((expected & found).values()),
        "missed": [{"check": c, "subject": s, "why": why(c)} for c, s in expected - found],
        "extra": [{"check": c, "subject": s} for c, s in found - expected],
    }


def ingestion(binder: Path, model: str, cache: Path, workers: int, variant: str = "v1") -> dict:
    truth = load_truth(binder)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    profile = ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND
    meter = Metered(connect(model))
    extracted = extract_binder(Cached(meter, cache), binder / "binder", workers=workers, variant=variant)
    diff = diff_traces(
        build_trace(truth.documents, context, profile),
        build_trace(extracted.documents, context, profile, complete=not extracted.errors),
        [e.model_dump() for e in truth.expected],
    )
    records = {kind: row for kind, row in diff["records"].items() if row["missing"] or row["changed"] or row["extra"]}
    return {
        "binder": binder.name,
        "model": model,
        "calls": meter.calls,
        "cost_usd": round(meter.cost_usd, 4),
        "errors": extracted.errors,
        "retyped": diff["documents"]["retyped"],
        "changed_documents": diff["documents"]["changed"],
        "records": {
            kind: {
                "truth": row["truth"],
                "missing": len(row["missing"]),
                "changed": [change["fields"] for change in row["changed"]],
                "extra": len(row["extra"]),
            }
            for kind, row in records.items()
        },
        "expected": [
            {key: item[key] for key in ("check", "subject", "cause", "extracted_subjects")} for item in diff["expected"]
        ],
        "false_findings": [
            {key: row[key] for key in ("check", "subject", "tier")}
            for row in diff["rules"]
            if row["on_extracted"] and not row["on_truth"]
        ],
    }


def main() -> None:
    if sys.argv[1:2] == ["quality"]:
        extraction_quality.main(sys.argv[2:])
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", default="dev", choices=SPLITS)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--extract", metavar="MODEL", help="also diagnose ingestion with this extraction model")
    parser.add_argument("--binders", help="comma-separated binder ids to keep")
    parser.add_argument("--cache", type=Path, default=Path(".cache/extract"))
    parser.add_argument("--variant", default="v1", help="extraction variant")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, help="write ingestion results to this JSON file")
    args = parser.parse_args()
    splits = [args.split]
    if args.extract:
        keep = set(args.binders.split(",")) if args.binders else None
        binders = [b for split in splits for b in binder_dirs(args.data, split) if keep is None or b.name in keep]
        results = [ingestion(b, args.extract, args.cache, args.workers, args.variant) for b in binders]
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(results, indent=1, default=str))
        for row in results:
            print(f"{row['binder']:8} {row['calls']} calls ${row['cost_usd']} errors {len(row['errors'])}")
            for item in row["expected"]:
                print(f"    {item['cause']:10} {item['check']} {item['subject']}")
            for item in row["false_findings"]:
                print(f"    false     {item['check']} {item['subject']}")
            for kind, counts in row["records"].items():
                print(
                    f"    records   {kind}: missing {counts['missing']}, changed {len(counts['changed'])}, "
                    f"extra {counts['extra']} of {counts['truth']}"
                )
        return
    rows = [diagnose(binder) for split in splits for binder in binder_dirs(args.data, split)]
    if args.json:
        print(json.dumps(rows, indent=1))
        return
    for row in rows:
        auto = "" if row["auto_profile"] == row["profile"] else f" (auto-select gave {row['auto_profile']})"
        print(f"{row['binder']:8} {row['profile']:11} found {row['found']}/{row['expected']}{auto}")
        for miss in row["missed"]:
            print(f"    miss  {miss['check']} {miss['subject']} ({miss['why']})")
        for extra in row["extra"]:
            print(f"    extra {extra['check']} {extra['subject']}")
    total = sum(r["expected"] for r in rows)
    print(f"total found {sum(r['found'] for r in rows)}/{total}, extras {sum(len(r['extra']) for r in rows)}")


if __name__ == "__main__":
    main()

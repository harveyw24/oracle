import argparse
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from oracle.context import AuditContext
from oracle.synth.dataset import load_truth
from prototypes.graph_bakeoff.contract import Assertion, in_scope
from prototypes.graph_bakeoff.projection import project
from prototypes.graph_bakeoff.property_graph import graph as property_graph
from prototypes.graph_bakeoff.rdf_shacl import graph as rdf_shacl
from prototypes.graph_bakeoff.requirements import INVENTORY_RULE, RULES


def run(root: Path) -> dict:
    report = {"data": str(root), "cases": {}}
    for folder in sorted(root.glob("dev-*")):
        truth = load_truth(folder)
        ctx = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
        records = project(truth.documents, ctx)
        expected = {(row.check, row.subject) for row in truth.expected if in_scope(row.check)}
        case = {"expected": sorted(expected)}
        for name, engine in (("property_graph", property_graph), ("rdf_shacl", rdf_shacl)):
            findings = engine.verify(records, RULES)
            found = {(row.check, row.subject) for row in findings}
            case[name] = {
                "missing": sorted(expected - found),
                "extra": sorted(found - expected),
                "findings": [asdict(row) for row in findings],
            }
            extension = engine.verify(records, [INVENTORY_RULE])
            case[name]["inventory_extension"] = [asdict(row) for row in extension]
        report["cases"][folder.name] = case
    claims = [
        Assertion("study", "pi", "Alice", "old.pdf", valid_to=date(2026, 6, 1)),
        Assertion("study", "pi", "Bob", "new.pdf", valid_from=date(2026, 6, 1)),
    ]
    report["temporal_conflict"] = {
        name: {
            day.isoformat(): engine.assertions_on(claims, "study", "pi", day)
            for day in (date(2026, 5, 31), date(2026, 6, 1), date(2026, 6, 2))
        }
        for name, engine in (("property_graph", property_graph), ("rdf_shacl", rdf_shacl))
    }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dev", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(run(args.dev), indent=2)
    if args.output:
        args.output.write_text(result + "\n")
    print(result)

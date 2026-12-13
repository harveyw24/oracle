"""A JSON record of how a binder's documents became graph records and which rules fired on them."""

from collections import defaultdict
from datetime import date
from enum import Enum
from typing import Any

from oracle.context import AuditContext
from oracle.documents import Document
from oracle.findings import CHECKS
from oracle.graph.contract import Record, Rule
from oracle.graph.engine import PropertyGraph, evidence_paths, resolve, rule_message, verify
from oracle.graph.profiles import ProfileId
from oracle.graph.projection import project
from oracle.graph.workflow import plan_rules
from oracle.sponsor import apply_sponsor


def jsonable(value: Any) -> Any:
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(item) for item in value]
    return value


def record_row(index: int, record: Record) -> dict:
    return {"id": index, "kind": record.kind, "fields": jsonable(record.fields)}


def document_row(document: Document) -> dict:
    return {
        "path": document.path,
        "doc_type": document.facts.doc_type.value,
        "facts": document.facts.model_dump(mode="json"),
    }


def rule_firings(graph: PropertyGraph, rule: Rule) -> list[dict]:
    by_subject: dict[str, dict] = {}
    for bound in graph.bindings(rule.clauses, {}):
        subject = str(resolve(rule.subject, bound))
        evidence = set(evidence_paths(rule, bound))
        if subject in by_subject:
            by_subject[subject]["evidence"] = sorted({*by_subject[subject]["evidence"], *evidence})
        else:
            by_subject[subject] = {
                "subject": subject,
                "evidence": sorted(evidence),
                "message": rule_message(rule, bound),
            }
    return list(by_subject.values())


def build_trace(
    documents: list[Document], context: AuditContext, choice: ProfileId = ProfileId.AUTO, *, complete: bool = True
) -> dict:
    context = apply_sponsor(documents, context)
    coverage, evaluated = plan_rules(documents, choice, extraction_complete=complete)
    profile = coverage.selection.profile
    records = project(documents, context) if documents else []
    graph = PropertyGraph(records)
    ran = {id(rule) for rule in evaluated}
    rules = []
    for rule in profile.rules if profile else ():
        firings = rule_firings(graph, rule) if id(rule) in ran else []
        rules.append(
            {
                "check": rule.check,
                "tier": CHECKS[rule.check].tier.name,
                "title": CHECKS[rule.check].title,
                "requires_ind": rule.requires_ind,
                "evaluated": id(rule) in ran,
                "fired": bool(firings),
                "firings": firings,
            }
        )
    findings = verify(records, evaluated) if evaluated else []
    return {
        "context": context.model_dump(mode="json"),
        "documents": [document_row(document) for document in documents],
        "selection": {
            "profile": profile.id.value if profile else None,
            "version": profile.version if profile else None,
            "evidence": coverage.selection.evidence,
            "issue": coverage.selection.issue,
        },
        "coverage": {
            "evaluated_checks": coverage.evaluated_checks,
            "deferred_checks": coverage.deferred_checks,
            "issue": coverage.issue,
        },
        "records": [record_row(index, record) for index, record in enumerate(records)],
        "rules": rules,
        "findings": [
            {
                "check": finding.check,
                "tier": finding.tier.name,
                "subject": finding.subject,
                "message": finding.message,
                "evidence": finding.evidence,
                "blocks_on": jsonable(finding.blocks_on),
            }
            for finding in findings
        ],
    }


def subject_links(records: list[dict]) -> dict[str, list[int]]:
    links: dict[str, list[int]] = defaultdict(list)
    for record in records:
        subject = record["fields"].get("subject")
        if isinstance(subject, str):
            links[subject].append(record["id"])
    return {subject: ids for subject, ids in sorted(links.items()) if len(ids) > 1}


def field_changes(truth: dict, extracted: dict) -> list[dict]:
    return [
        {"field": name, "truth": truth.get(name), "extracted": extracted.get(name)}
        for name in sorted({*truth, *extracted})
        if truth.get(name) != extracted.get(name)
    ]


def pair_records(truth: list[dict], extracted: list[dict]) -> tuple[list[tuple[dict, dict]], list[dict], list[dict]]:
    """Greedy pairing by shared field values, so a record with one wrong field pairs with its counterpart."""
    scored = sorted(
        (
            (sum(extracted_row["fields"].get(name) == value for name, value in row["fields"].items()), i, j)
            for i, row in enumerate(truth)
            for j, extracted_row in enumerate(extracted)
        ),
        key=lambda item: (-item[0], item[1], item[2]),
    )
    used_truth, used_extracted, pairs = set(), set(), []
    for score, i, j in scored:
        if score and i not in used_truth and j not in used_extracted:
            used_truth.add(i)
            used_extracted.add(j)
            pairs.append((truth[i], extracted[j]))
    missing = [row for i, row in enumerate(truth) if i not in used_truth]
    extra = [row for j, row in enumerate(extracted) if j not in used_extracted]
    return pairs, missing, extra


def diff_records(truth: list[dict], extracted: list[dict]) -> dict[str, dict]:
    kinds = sorted({row["kind"] for row in (*truth, *extracted)})
    result = {}
    for kind in kinds:
        truth_rows = [row for row in truth if row["kind"] == kind]
        extracted_rows = [row for row in extracted if row["kind"] == kind]
        pairs, missing, extra = pair_records(truth_rows, extracted_rows)
        changed = [
            {"truth": want, "extracted": got, "fields": changes}
            for want, got in pairs
            if (changes := field_changes(want["fields"], got["fields"]))
        ]
        result[kind] = {
            "truth": len(truth_rows),
            "extracted": len(extracted_rows),
            "matched": len(pairs) - len(changed),
            "missing": missing,
            "changed": changed,
            "extra": extra,
        }
    return result


def comparable(document: dict) -> dict:
    """Free-text notes on unclassified documents are paraphrased by the model, never checked."""
    facts = document["facts"]
    return {
        key: value for key, value in facts.items() if not (document["doc_type"] == "other" and key == "description")
    }


def diff_documents(truth: list[dict], extracted: list[dict]) -> dict:
    wanted = {row["path"]: row for row in truth}
    got = {row["path"]: row for row in extracted}
    return {
        "missing": sorted(wanted.keys() - got.keys()),
        "extra": sorted(got.keys() - wanted.keys()),
        "retyped": [
            {"path": path, "truth": wanted[path]["doc_type"], "extracted": got[path]["doc_type"]}
            for path in sorted(wanted.keys() & got.keys())
            if wanted[path]["doc_type"] != got[path]["doc_type"]
        ],
        "changed": [
            {"path": path, "doc_type": wanted[path]["doc_type"], "fields": changes}
            for path in sorted(wanted.keys() & got.keys())
            if wanted[path]["doc_type"] == got[path]["doc_type"]
            if (changes := field_changes(comparable(wanted[path]), comparable(got[path])))
        ],
    }


def fired(trace: dict) -> dict[tuple[str, str], dict]:
    return {
        (rule["check"], firing["subject"]): {"tier": rule["tier"], **firing}
        for rule in trace["rules"]
        for firing in rule["firings"]
    }


def diff_rules(truth: dict, extracted: dict) -> list[dict]:
    on_truth, on_extracted = fired(truth), fired(extracted)
    rows = []
    for check, subject in sorted(on_truth.keys() | on_extracted.keys()):
        row = on_truth.get((check, subject)) or on_extracted[(check, subject)]
        rows.append(
            {
                "check": check,
                "subject": subject,
                "tier": row["tier"],
                "on_truth": (check, subject) in on_truth,
                "on_extracted": (check, subject) in on_extracted,
            }
        )
    return rows


def diagnose(expected: list[dict], truth: dict, extracted: dict) -> list[dict]:
    """Expected findings are the generator's declared defects. A rule gap is an expected finding the rules do not
    produce even from truth documents. An extraction loss is one they produce from truth but not from extracted."""
    on_truth, on_extracted = fired(truth), fired(extracted)
    return [
        {
            **item,
            "on_truth": (item["check"], item["subject"]) in on_truth,
            "on_extracted": (item["check"], item["subject"]) in on_extracted,
            "extracted_subjects": sorted(subject for check, subject in on_extracted if check == item["check"]),
            "cause": "ok"
            if (item["check"], item["subject"]) in on_extracted
            else "extraction"
            if (item["check"], item["subject"]) in on_truth
            else "rule_gap",
        }
        for item in expected
    ]


def diff_traces(truth: dict, extracted: dict, expected: list[dict] | None = None) -> dict:
    return {
        "documents": diff_documents(truth["documents"], extracted["documents"]),
        "records": diff_records(truth["records"], extracted["records"]),
        "rules": diff_rules(truth, extracted),
        "expected": diagnose(expected or [], truth, extracted),
    }

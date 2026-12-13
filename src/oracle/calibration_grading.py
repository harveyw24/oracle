import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

from oracle.checks import audit
from oracle.context import AuditContext
from oracle.extract import read_pdf
from oracle.synth.dataset import Truth
from oracle.synth.truth.verify import check_tier, check_title, held_out_findings

SEVERITIES = ("blocker", "critical", "important", "warning")
SEVERITY_CLASS = {name: i + 1 for i, name in enumerate(SEVERITIES)}
EXTRA_LABELS = ("valid_unlabeled", "duplicate", "false_positive")

MATCH_SYSTEM = """Match the expected findings to the auditor's numbered predictions. Use only the actual words in
each prediction. A match must report the same defect for the same subject. Judge issue detection independently
of the predicted severity. A reversed date relationship, a different subject or record, or a generic mention
does not identify the defect. For a match, quote the shortest verbatim passage from the prediction that supports
the match. For a miss, return null for both prediction and quote. Give a short reason for each decision. One
prediction can cover multiple expected findings if it explicitly states each issue. Return one decision keyed by
each expected finding's index field, and copy that finding's title into finding so each decision names the
finding it is about. The expected list is ordered by index; its priority field gives the rank."""

EXTRA_SYSTEM = """Review the specified unmatched audit predictions against the binder documents and the answer key.
For each target prediction, use valid_unlabeled for a supported material issue outside the answer key, duplicate
for a problem already reported in another prediction, and false_positive for a misread fact, inapplicable
requirement, benign variation, or unsupported claim. The answer key lists the expected defects and does not cover
every possible issue. Give a brief reason grounded in the actual prediction and documents. Use one decision keyed
by each target prediction index."""

GRADING_CONTRACT = [MATCH_SYSTEM, EXTRA_SYSTEM, EXTRA_LABELS]


def expected_rows(truth: Truth) -> list[dict]:
    return [
        {
            "index": i,
            "check": label.check,
            "subject": label.subject,
            "title": label.title or check_title(label.check),
            "class": (label.tier if label.tier is not None else check_tier(label.check)) + 1,
        }
        for i, label in enumerate(truth.expected)
    ]


def reference_findings(truth: Truth, context: AuditContext, world=None) -> list:
    """The auditor's rules on truth documents plus the held-out verifiers on the manifest, when the key has one."""
    findings = audit(truth.documents, context)
    if world is not None:
        findings += held_out_findings(world, truth.documents)
    return findings


def answer_key(truth: Truth, world=None) -> dict:
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    reference = {(f.check, f.subject): f for f in reference_findings(truth, context, world)}
    rows = []
    for row in expected_rows(truth):
        finding = reference.get((row["check"], row["subject"]))
        rows.append(
            {
                **row,
                "severity": SEVERITIES[row["class"] - 1],
                "issue": finding.message if finding else row["title"],
                "reference_paths": finding.evidence if finding else [],
                "blocks_on": finding.blocks_on.isoformat() if finding and finding.blocks_on else None,
            }
        )
    rows.sort(key=lambda r: (r["class"], r["blocks_on"] or date.min.isoformat(), r["check"], r["subject"]))
    for priority, row in enumerate(rows, start=1):
        row["priority"] = priority
    return {
        "binder": truth.spec.id,
        "audit_date": truth.as_of.isoformat(),
        "activation_date": truth.activation_date.isoformat(),
        "priority_policy": "Sort by severity class, then by the date the issue blocks or its relevance begins.",
        "expected_findings": rows,
    }


def closed_object(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def check_matches(rows: dict, expected: dict[int, str], predictions: list[dict]) -> list[dict]:
    """expected maps each index to its title. A decision must echo its title: a judge once shifted every decision
    one slot, crediting each expected finding with its neighbour's match, and the quotes still checked out."""
    if set(rows) != {str(i) for i in expected}:
        raise ValueError("match decisions must cover exactly the expected indices")
    checked = []
    for index in sorted(expected):
        row = rows[str(index)]
        if " ".join(str(row.get("finding", "")).split()).lower() != " ".join(expected[index].split()).lower():
            raise ValueError(f"decision {index} must copy the title of expected finding {index}: {expected[index]!r}")
        prediction, quote = row["prediction"], row["quote"]
        if prediction is None:
            if quote is not None:
                raise ValueError(f"expected index {index} is a miss and must have a null quote")
        else:
            if type(prediction) is not int or not 0 <= prediction < len(predictions):
                raise ValueError(f"expected index {index} refers to an unavailable prediction")
            text = predictions[prediction]
            if (
                not isinstance(quote, str)
                or not quote.strip()
                or not any(quote in text.get(field, "") for field in ("title", "description"))
            ):
                raise ValueError(f"expected index {index} needs a verbatim quote from prediction {prediction}")
        checked.append({"index": index, **row})
    return checked


def check_extras(rows: dict, targets: set[int]) -> list[dict]:
    if set(rows) != {str(i) for i in targets} or any(row["label"] not in EXTRA_LABELS for row in rows.values()):
        raise ValueError("extra decisions must use a supported label for each unmatched prediction")
    return [{"prediction": index, **rows[str(index)]} for index in sorted(targets)]


def grade(
    binder: Path,
    key: dict,
    predictions: list[dict],
    generate: Callable[[str, str, dict], dict],
    attempts: int,
    review_extras: bool = True,
) -> dict:
    numbered = [{"index": i, **row} for i, row in enumerate(predictions)]
    # The key is stored in priority order; judges key decisions by list position, so list it by index.
    by_index = {**key, "expected_findings": sorted(key["expected_findings"], key=lambda row: row["index"])}
    context = f"ANSWER KEY\n{json.dumps(by_index, indent=2)}\n\nPREDICTIONS\n{json.dumps(numbered, indent=2)}"
    expected_indices = {row["index"]: row["title"] for row in key["expected_findings"]}
    matches = []
    if expected_indices and predictions:
        decision = closed_object(
            {
                "finding": {"type": "string"},
                "prediction": {"type": ["integer", "null"], "enum": [None, *range(len(predictions))]},
                "quote": {"type": ["string", "null"]},
                "reason": {"type": "string"},
            }
        )
        schema = closed_object({"matches": closed_object({str(i): decision for i in sorted(expected_indices)})})
        feedback = ""
        for attempt in range(attempts):
            try:
                response = generate(MATCH_SYSTEM, context + feedback, schema)
                matches = check_matches(response["matches"], expected_indices, predictions)
                break
            except (KeyError, ValueError, RuntimeError) as error:
                if attempt == attempts - 1:
                    raise
                feedback = f"\n\nPrevious validation error: {error}. Correct the match decisions."
    elif expected_indices:
        matches = [
            {"index": i, "prediction": None, "quote": None, "reason": "The auditor returned no findings."}
            for i in sorted(expected_indices)
        ]

    targets = set(range(len(predictions))) - {row["prediction"] for row in matches}
    if not targets:
        return {"expected": matches, "unmatched": []}
    if not review_extras:
        unreviewed = {"label": "false_positive", "reason": "Not reviewed: no answer-key match."}
        return {"expected": matches, "unmatched": [{"prediction": i, **unreviewed} for i in sorted(targets)]}

    documents = [{"path": p.relative_to(binder).as_posix(), "text": read_pdf(p)} for p in sorted(binder.rglob("*.pdf"))]
    extra_prompt = (
        f"{context}\n\nMATCHED FINDINGS\n{json.dumps(matches)}\n\n"
        f"UNMATCHED PREDICTION INDICES\n{json.dumps(sorted(targets))}\n\nDOCUMENTS\n{json.dumps(documents)}"
    )
    decision = closed_object({"label": {"type": "string", "enum": list(EXTRA_LABELS)}, "reason": {"type": "string"}})
    schema = closed_object({"extras": closed_object({str(i): decision for i in sorted(targets)})})
    feedback = ""
    for attempt in range(attempts):
        try:
            response = generate(EXTRA_SYSTEM, extra_prompt + feedback, schema)
            return {"expected": matches, "unmatched": check_extras(response["extras"], targets)}
        except (KeyError, ValueError, RuntimeError) as error:
            if attempt == attempts - 1:
                raise
            feedback = f"\n\nPrevious validation error: {error}. Correct the decisions for the target indices."

"""Score predicted findings against a binder's declared defects."""

import math
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, Field

from oracle.binder import lab_key, person_key, same_lab_name
from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.findings import Finding, Tier
from oracle.graph.profiles import ProfileId
from oracle.graph.workflow import GraphCoverage, verify_binder
from oracle.synth.dataset import Truth, load_truth, load_world
from oracle.synth.defects import Expected
from oracle.synth.truth.verify import check_tier, held_out_findings

TIER_WEIGHT = {Tier.P0: 4.0, Tier.P1: 2.5, Tier.P2: 1.5, Tier.P3: 1.0}


class Prediction(BaseModel):
    check: str
    subject: str
    tier: int | None = None
    message: str = ""
    evidence: list[str] = []


class BinderScore(BaseModel):
    binder: str
    expected: list[str]
    true_positives: list[str]
    false_positives: list[str]
    false_negatives: list[str]
    ndcg: float | None
    tier_agreement: float | None
    doc_type_accuracy: float | None = None
    document_exact_match: float | None = None


class TruthReplay(BaseModel):
    binder: str
    context: AuditContext
    expected: list[Expected]
    findings: list[Finding]
    missing: list[Expected]
    unexpected: list[Expected]
    graph: GraphCoverage | None = Field(default=None, exclude_if=lambda value: value is None)


def replay_truth(binder_dir: Path, *, graph: bool = False) -> TruthReplay:
    truth = load_truth(binder_dir)
    context = AuditContext(as_of=truth.as_of, activation_date=truth.activation_date)
    coverage = None
    if graph:
        profile = ProfileId.US_IND if truth.spec.under_ind else ProfileId.US_NON_IND
        findings, coverage = verify_binder(truth.documents, context, profile)
        if issue := coverage.selection.issue or coverage.issue:
            raise ValueError(issue)
    else:
        findings = audit(truth.documents, context)
    findings = [*findings, *held_out_findings(load_world(binder_dir), truth.documents)]
    expected = Counter((item.check, item.subject) for item in truth.expected)
    found = Counter((item.check, item.subject) for item in findings)
    return TruthReplay(
        binder=binder_dir.name,
        context=context,
        expected=truth.expected,
        findings=findings,
        missing=[Expected(check=check, subject=subject) for check, subject in (expected - found).elements()],
        unexpected=[Expected(check=check, subject=subject) for check, subject in (found - expected).elements()],
        graph=coverage,
    )


def normalize_subject(subject: str) -> str:
    kind, _, rest = subject.partition(":")
    kind, rest = kind.strip().lower(), rest.strip()
    if kind == "person":
        return f"person:{person_key(rest)}"
    if kind == "lab":
        return f"lab:{lab_key(rest)}"
    if kind == "equipment":
        return f"equipment:{rest.upper() if any(c.isdigit() for c in rest) else rest.lower()}"
    return "study"


def _same(expected: tuple[str, str], predicted: tuple[str, str]) -> bool:
    (check_e, subj_e), (check_p, subj_p) = expected, predicted
    if check_e != check_p:
        return False
    if subj_e.startswith("lab:") and subj_p.startswith("lab:"):
        return same_lab_name(subj_e[4:].replace("-", " "), subj_p[4:].replace("-", " "))
    return subj_e == subj_p


def _key(check: str, subject: str) -> str:
    return f"{check} @ {subject}"


def score(truth: Truth, predictions: list[Prediction], documents: list[Document] | None = None) -> BinderScore:
    expected = [(e.check, e.subject) for e in truth.expected]
    ranked = list(dict.fromkeys((p.check, normalize_subject(p.subject)) for p in predictions))
    tiers = {(p.check, normalize_subject(p.subject)): p.tier for p in predictions}
    unmatched = list(expected)
    hits: list[tuple[tuple[str, str], tuple[str, str]]] = []
    false_positives = []
    for predicted in ranked:
        match = next((e for e in unmatched if _same(e, predicted)), None)
        if match:
            unmatched.remove(match)
            hits.append((match, predicted))
        else:
            false_positives.append(predicted)

    gain = {p: TIER_WEIGHT[check_tier(e[0])] for e, p in hits}
    dcg = sum(gain.get(p, 0) / math.log2(i + 2) for i, p in enumerate(ranked))
    ideal = sorted((TIER_WEIGHT[check_tier(c)] for c, _ in expected), reverse=True)
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal))
    tiered = [(e, p) for e, p in hits if tiers.get(p) is not None]
    return BinderScore(
        binder=truth.spec.id,
        expected=[_key(*e) for e in expected],
        true_positives=[_key(*e) for e, _ in hits],
        false_positives=[_key(*p) for p in false_positives],
        false_negatives=[_key(*e) for e in unmatched],
        ndcg=dcg / idcg if idcg else None,
        tier_agreement=(sum(tiers[p] == check_tier(e[0]) for e, p in tiered) / len(tiered)) if tiered else None,
        **(_extraction_accuracy(truth, documents) if documents is not None else {}),
    )


def _extraction_accuracy(truth: Truth, documents: list[Document]) -> dict:
    predicted = {d.path: d.facts for d in documents}
    pairs = [(d.facts, predicted.get(d.path)) for d in truth.documents]
    return {
        "doc_type_accuracy": sum(p is not None and t.doc_type == p.doc_type for t, p in pairs) / len(pairs),
        "document_exact_match": sum(t == p for t, p in pairs) / len(pairs),
    }


class Summary(BaseModel):
    binders: int
    expected: int
    precision: float
    recall: float
    f1: float
    weighted_recall: float
    recall_by_tier: dict[str, float]
    clean_binder_false_positives: int
    mean_ndcg: float | None
    tier_agreement: float | None
    doc_type_accuracy: float | None
    document_exact_match: float | None
    missed_checks: dict[str, int]
    false_positive_checks: dict[str, int]


def summarize(scores: list[BinderScore]) -> Summary:
    tp = sum(len(s.true_positives) for s in scores)
    fp = sum(len(s.false_positives) for s in scores)
    fn = sum(len(s.false_negatives) for s in scores)
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    tier_of = lambda key: check_tier(key.split(" @ ")[0])
    by_tier = {}
    for tier in Tier:
        want = [k for s in scores for k in s.expected if tier_of(k) == tier]
        got = [k for s in scores for k in s.true_positives if tier_of(k) == tier]
        if want:
            by_tier[tier.name] = len(got) / len(want)
    weight = lambda keys: sum(TIER_WEIGHT[tier_of(k)] for k in keys)
    mean = lambda values: sum(values) / len(values) if values else None
    return Summary(
        binders=len(scores),
        expected=tp + fn,
        precision=precision,
        recall=recall,
        f1=2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        weighted_recall=weight([k for s in scores for k in s.true_positives])
        / max(1e-9, weight([k for s in scores for k in s.expected])),
        recall_by_tier=by_tier,
        clean_binder_false_positives=sum(len(s.false_positives) for s in scores if not s.expected),
        mean_ndcg=mean([s.ndcg for s in scores if s.ndcg is not None]),
        tier_agreement=mean([s.tier_agreement for s in scores if s.tier_agreement is not None]),
        doc_type_accuracy=mean([s.doc_type_accuracy for s in scores if s.doc_type_accuracy is not None]),
        document_exact_match=mean([s.document_exact_match for s in scores if s.document_exact_match is not None]),
        missed_checks=dict(Counter(k.split(" @ ")[0] for s in scores for k in s.false_negatives).most_common()),
        false_positive_checks=dict(Counter(k.split(" @ ")[0] for s in scores for k in s.false_positives).most_common()),
    )

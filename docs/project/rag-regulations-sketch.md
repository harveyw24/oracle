# RAG over regulations: design sketch and cost estimate

Status: sketch only, not built. Stretch item from the agent v3 plan.

## Why

The agent cites a requirement's source from the catalog (`requirement_for` in `oracle/review.py`). That works for check-backed issues. For model-only issues, and for questions a user asks in chat ("does a sub-investigator need a medical license?"), the agent answers from memory. A `search_regulations` tool would let it quote the governing text, and would let the verifier test "does this requirement apply?" against the source rather than the proposer's belief.

## Corpus

| Source | Scope | Approx. size |
|---|---|---|
| ICH E6(R3) Step 4 final guideline (Jan 2025), principles, Annex 1, Appendix C essential records | GCP, essential records, delegation | 80 pages |
| 21 CFR 312 subpart D (312.50 to 312.70), 312.53 investigator selection, 312.60 to 312.69 | IND investigator obligations, 1572 | 15 pages |
| 21 CFR 50 (informed consent) | consent content and documentation | 15 pages |
| 21 CFR 56 (IRBs) | approval, continuing review, records | 15 pages |
| 21 CFR 11 (electronic records and signatures) and the Part 11 scope guidance | e-signatures | 20 pages |
| 21 CFR 54 (financial disclosure) | who discloses, when | 8 pages |
| FDA guidance: 1572 FAQ (2010, R17), Investigator Responsibilities (2009), IRB continuing review (2012), Electronic Systems in Clinical Investigations Q&A (2024) | interpretation | 120 pages |
| CMS CLIA quick start (R26), NIH GCP policy (R24) | labs, training | 15 pages |

Total about 290 pages, roughly 150k words or 200k tokens. Every document is public and already referenced in `docs/research/verified/`.

## Chunking

- Split on the source's own structure: CFR section and paragraph (`312.62(b)`), ICH section number (`3.6.4`), FAQ question number. Keep each chunk 150 to 400 words, and prefix it with its citation path (`21 CFR 312.62(b), Investigator recordkeeping`).
- Keep definitions as separate chunks and link them from chunks that use the term.
- Store the source URL, effective date and section id with each chunk so the answer can cite it exactly. Expect about 900 chunks.

## Retrieval

- Hybrid: BM25 over chunk text plus a small local embedding model (for example `nomic-embed-text` through Ollama, already installed), with reciprocal-rank fusion and the top 5 returned.
- Filters: `jurisdiction=US`, `study_type in {IND, non-IND, IDE}`, and source kind (regulation versus guidance). This makes the conditional nature of requirements visible: a 1572 chunk is tagged IND-only.
- Index in SQLite (FTS5 for BM25, a vector column or numpy file for embeddings). There is no service to run.

## Tool

```python
def search_regulations(ctx, query: str, study_type: str | None = None, source: str | None = None) -> list[dict]:
    """Search US clinical-trial regulations and FDA/ICH guidance. Returns up to 5 passages with their citation
    (e.g. 21 CFR 312.62(b)), source URL, and whether it is binding regulation or guidance. Use it to confirm that a
    requirement exists and applies before reporting an issue no check raised. It does not know sponsor or
    institution policy."""
```

The agent and the separate verifier would both get it. The verifier prompt would ask it to drop an issue whose requirement it cannot find in the corpus, unless a check backs it.

## How we would test that it helps

1. **Retrieval set:** 40 questions with known answers drawn from the catalog's `cites` and `docs/research/verified/failure-modes.md` (the FP-xx benign variations make good negatives). Target recall@5 of 0.9 or better.
2. **Agent A/B:** v3 against v3 plus `search_regulations` on the same dev cohort, Sonnet judge. Hypothesis: fewer model-only false positives in the "requirements are conditional" family, with no recall loss. Success means false positives per binder fall by 25% or more across at least 3 binders.
3. **Attribution:** count model-only issues the verifier dropped after a search returned nothing, and check them by hand.

## Cost estimate

| Item | One-time | Per run |
|---|---|---|
| Collecting and cleaning PDFs into chunks (scripted, plus review) | about 1 day of work | — |
| Local embeddings (900 chunks, Ollama) | about 2 minutes, $0 | — |
| Extra tokens per agent session (2 to 3 searches, 5 passages of 300 words each) | — | about 6k input tokens, about $0.005 on Haiku |
| Retrieval set grading | — | $0 (deterministic) |
| A/B on 10 dev binders, 2 arms, Sonnet judge | — | about $0.60 |

The main cost is curation time, not tokens. Build it after the verifier design is settled, because it mostly strengthens the verifier.

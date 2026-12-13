---
name: ontology-building
description: Use when adding or changing a class, relation, requirement, check, chip or document type in Oracle's ontology, or when the site board shows a check in the wrong place, a missing edge or a label that reads wrong.
---

# Building the ontology

The ontology lives in two files. Change them together.

| File | Holds |
| --- | --- |
| `src/oracle/graph/concepts.py` | Classes, relations (`RELATIONS`), parties, duties, sponsor overrides and temporal constraints; `ontology/render.py` generates the agent's world model from it |
| `src/oracle/definitions.py` | Requirements: who they apply to, window, sources, chip, checks |

A new check touches three places: its definition, its logic (a rule in `graph/requirements.py`), and the defect in `synth/defects.py` that produces it. A new document field also follows the one-fact-model path in `AGENTS.md`.

## Steps

1. **Name the relation before the check.** For each check, write down what it reads: one thing (a document's own state or date) or two things (a comparison between them). If it compares two things, the relation between them must exist in `RELATIONS` and on the board. The rule's `Match` kinds show what it reads. A pre-joined record kind (for example `lab_ranges_gap`) hides a comparison, so read the projection too.
2. **Edges come from relations, not from a hand list.** When you add a relation, draw it on the board in both the schema (`site_schema`) and binders (`site_view.spine`). An edge that no relation explains is a guess. A relation the board drops is a missing edge (this happened with `signs` and `requires`).
3. **Pick the chip scope from step 1.**
   - `record`: a person's document.
   - `entity`: a study document or facility.
   - `person`: the person across documents.
   - `relation`: two things. Its `home` is the edge type, for example `f1572>pv`, and `RELATION_HOME` names the end that makes the claim.
   Time is not a scope. A window on one document (expiry against activation) stays on that node. An ordering between two dated things (training before delegation start) is a relation.
4. **Write the label from the home's point of view.** It must read as a sentence after the node or edge name: "Form FDA 1572 · lists each sub-I (§6)", not "listed on 1572".
5. **Cite real sources.** Use regulations, guidance or published practice in `graph/citations.py`, never our own research notes. Check CFR section numbers against the text.
6. **Prove it.**
   - `uv run pytest -q`. `tests/test_site_view.py` fails if a relation check has no schema edge.
   - `uv run oracle eval` and `uv run oracle eval --system graph` must both be exact on truth documents. If they disagree, one rule path is missing context (sponsor overrides once reached only one).
   - Snapshot the board's violated and satisfied requirements per binder before and after a placement change. Any change should be explainable. Moving a chip can expose a violation that the wrong subject used to hide.

## Gotchas

- A chip's status comes from matching finding subjects (`person:…`, `lab:…`, `study`) to its anchor. A chip moved to a node whose subject differs silently shows "satisfied".
- Checks on a missing document should not show as satisfied. Relation chips only appear when both ends exist.
- Every requirement needs at least one check (`tests/test_definitions.py`). A requirement you cannot check yet goes in the Candidate requirements list in `docs/project/plan.md`, not in `definitions.py`.
- Generate the documents and defects alongside the rule. A check with no binder that exercises it is untested.

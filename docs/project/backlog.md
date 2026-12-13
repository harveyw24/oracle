# Backlog

Work we intend to do in the two weeks after the Monday milestone. Not in scope before then.

## Models and cost

- Route each LLM task to its own model: a cheap model for extraction, a stronger one for verification and reasoning. Today one model does both so the eval arms stay comparable.
- Prompt caching of the instructions and tool schemas in the agent loop.

## Data

- More binder cases, with SME review of synthetic binder quality and of issues the generator does not model yet.
- Generator realism: protocol procedures should imply the equipment they need (the BP monitor gap in hard-03 and hard-05).
- A second study type (IDE device studies) as a requirement module, with a study classification step that picks the modules.

## Agent

- Tool hill climbing: graph traversal, graph edits (correct an extracted fact and re-run the checks), memory across binders.
- Severity policy for issues the model finds that no check covers.
- Presentation skills: cite the requirement source and show a preview of the exact page and field in error.
- Actions on behalf of the user: draft the email to the sponsor or IRB, prefill the missing form.
- Ambiguity (stretch): prompt guidance to recognize when to ask the user instead of deciding (name variants such as Bob and Robert, sponsor and institution rules that conflict, partial dates, possibly superseded documents), and ambiguous binders in the eval that score asking, stating an assumption or deciding. Scenarios come from `docs/research/sponsor-and-practice-v1.md`.
- Live chat follow-ups in the Agent tab, and web search and drafting tools.

## Ontology

- Move the declarative rules onto the typed concept model so the schema view and the rule engine share one definition.
- Automatic profile selection fails for non-IND binders; the true profile is supplied in diagnose and evals.
- Automated ontology updates: watch new regulations and guidance (FDA, OHRP, ICH), propose ontology and requirement changes with citations, and route them through human review and the eval gate before they take effect.

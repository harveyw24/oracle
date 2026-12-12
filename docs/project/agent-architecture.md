# Agent architecture

Status: accepted direction, 2026-12-12. Harness, hosting and v1 scope decided (section 10). Builds on [D12](decisions.md#d12-oracle-is-the-chat-agent-and-binder-audit-is-its-first-workflow) (chat agent with the binder audit as its first workflow) and the [v2 verification design](v2-design.md). Items marked **spike** need a measured prototype before adoption.

## 1. Principle

The agent is a conversational shell around a deterministic audit. LLMs do three jobs only: read documents, make narrow semantic judgments the registry asks for, and talk to the coordinator. Code owns applicability, dates, versions, identity joins, severity, priority and the findings list. The chat model never produces or re-types the ranked list. It cites findings by ID, and the UI renders them from the report.

This keeps the property we measure in eval (the audit's scorecard) identical to what the coordinator sees.

## 2. Runtime layers

```
Coordinator
   │  chat + findings panel + document viewer
   ▼
Chat agent (Sonnet)  ── tools ──►  Audit service  ──►  Run store (immutable runs)
                                     │
                                     ├─ 1. Inventory      files, hashes, page text, scan detection
                                     ├─ 2. Read           classify + extract facts with page/quote provenance
                                     ├─ 3. Verify reads   quotes exist on the page, schema valid, confidence
                                     ├─ 4. Graph          assertions with provenance and validity intervals
                                     ├─ 5. Evaluate       requirement registry over the graph (+ narrow LLM judges)
                                     ├─ 6. Prioritize     class, then slack = days until blocking − lead time
                                     └─ 7. Open review    optional LLM pass for issues outside the registry
```

**Inventory** is pure code. It hashes every file, extracts page text with PyMuPDF, and flags pages with no text layer for OCR or vision. A run's identity is the hash of (file hashes, audit context, code version, model settings), so a repeated request returns the saved run.

**Read** is per document and parallel. Classification and extraction keep today's shape (`extract.py`), with one change. Every extracted field carries `(page, quote)`, so a finding can link to the exact line. Hard documents use an **extraction agent**: multi-document PDFs, scans, long protocols, handwritten signatures. It gets page-level tools (`read_page`, `render_page_image`, `ocr_page`) and returns the same typed facts. This is where agentic flexibility pays off, because document variety is the open-ended part of the problem.

**Verify reads** is code. It checks that each quote is on its cited page and that the facts parse. It also checks that dates are plausible. A failed or low-confidence field escalates once to a stronger model. If it still fails, the field becomes `unknown`.

**Graph and Evaluate** follow the v2 design. The representation is decided by the bakeoff. Failure modes marked `detection: llm` call a **judge**: a single-purpose, schema-bound prompt such as "is this letter an approval or a submission receipt". The judge returns a label plus a quote, and code decides what the label means. Judges are registry entries, not chat behavior.

**Unknown is a first-class outcome.** A requirement whose inputs are unreadable produces a `needs_review` finding with the class the violation would have. Such a finding never becomes "missing" or "satisfied". A blocker hidden by an OCR failure is the worst outcome this product can have, so the report states coverage before findings.

**Open review** is an optional, separately labelled pass. A strong model reads the inventory and the findings, then lists possible issues the registry does not cover. Its output is "observations, unverified". These are never merged into the ranked list. They feed the registry backlog after a person reviews them. This is where the uninformed-model calibration result becomes a product feature, not just a dataset difficulty check.

### The ontology-backed audit workflow

- **Shared taxonomy.** Use stable identifiers, definitions, and aliases for documents, study entities, and relationships. Map site documents to the provisional CDISC Investigator Site File Reference Model and its TMF equivalents where they fit. Use CDISC USDM and ICH M11 to guide mappings for structured study and protocol concepts. Record the source version for each mapping. [CDISC site and trial master file models](https://www.cdisc.org/tmf) · [CDISC USDM](https://www.cdisc.org/ddf) · [ICH M11](https://ich.org/guidelines/m11/)
- **Requirement profile.** A versioned set of applicability conditions, graph patterns, policy sources, and finding metadata for a scope such as US single-site IND activation. Build profiles offline from reviewed sources. Models can propose mappings or rules during authoring. The registry holds the reviewed rules used in each run.
- **Study graph.** Claims extracted from the binder about this study, its protocol versions, and site records. Include study-specific obligations, such as equipment required by the current protocol, with their source page and quote. Preserve conflicting and superseded claims so the verifier can distinguish them.

Ingest the binder and identify the study context from its documents and coordinator input. Load the applicable profile and taxonomy, then project the typed facts into the study graph. Evaluate the applicable rules and save the profile version, coverage, findings, and evidence in the audit run. Track which protocol obligations were checked, which have inconclusive evidence, and which the verifier does not yet support. Surface an unclear profile as a coverage issue.

The agent invokes the audit and receives structured findings. It can look up requirements, follow evidence to source pages, and request targeted extraction or a recheck when evidence is unclear. It explains why issues matter in activation order and what evidence would resolve them. The verifier owns the recorded findings and their order. A skill can help the agent explain a remediation process when the registry and evidence support it.

For example, a protocol can require a refrigerated centrifuge. The verifier follows that obligation to the site's equipment inventory and checks whether a calibration record covers the matching asset through planned activation. The agent can show which protocol passage creates the obligation and what record the site needs to supply or confirm.

### Measure what the ontology adds to the agent

Start with one protocol-dependent requirement on qualified development cases. Run the same base model with the same question, binder, saved audit, and evidence tools. Add taxonomy and requirement lookups to one condition. Compare whether the agent identifies the obligation, follows the right evidence, handles unreadable inputs, and explains an action consistent with the saved finding. Record tool calls, grounding errors, and cost. Evaluate graph verification separately against independently reviewed labels.

## 3. Data shapes

```python
class Evidence(BaseModel):
    document: str            # binder-relative path
    page: int
    quote: str               # verified against page text

class Finding(BaseModel):
    id: str                  # stable within a run: f"{requirement}:{subject}"
    requirement: str         # registry ID, e.g. "F1.irb_covers_protocol"
    subject: str
    status: Literal["violated", "needs_review"]
    severity_class: int      # 1 blocker … 4 warning
    blocks_on: date | None
    lead_time_days: int
    slack_days: int | None   # blocks_on − today − lead_time
    owner: Literal["site", "sponsor", "irb", "external"]
    message: str
    action: str
    source: str              # citation from the registry
    evidence: list[Evidence]

class AuditRun(BaseModel):
    id: str                  # content hash of inputs
    binder: str
    context: AuditContext
    coverage: Coverage       # docs read, unreadable pages, unknown fields
    findings: list[Finding]  # already ranked
    observations: list[Observation]  # open review, unranked

class Session(BaseModel):
    binder: str | None
    context: AuditContext | None
    runs: list[str]          # run IDs, latest last
```

`Finding` replaces today's `Recommendation`. The `ACTIONS` table in `agent.py` moves into the requirement registry with source, owner and lead time.

## 4. Chat agent tools

The tools are narrow and typed. Each returns structured data plus finding IDs. None of them accepts free-form queries over the filesystem.

| Tool | Does | Notes |
|---|---|---|
| `list_binders()` | Binders the user can open | |
| `audit(binder, as_of, activation_date)` | Runs or reuses the audit, returns run summary | Asks for activation date if missing |
| `get_finding(run, id)` | Finding, requirement text, source, evidence | Grounds every "why" answer |
| `read_evidence(document, page)` | Page text and viewer link | For "show me" |
| `query_facts(subject?, predicate?, document?)` | Assertions with provenance | Structured filters, not free Cypher/SPARQL |
| `what_if(run, activation_date)` | Re-evaluates with new dates, returns finding diff | Reuses extraction, so it costs no LLM calls |
| `compare_runs(a, b)` | Resolved, new and changed findings | After the coordinator uploads fixes |

`what_if` and `compare_runs` are the features coordinators cannot get from a static checklist. "If activation slips to March, what changes?" and "did the new 1572 fix it?" are both answered by code in seconds.

**Skills.** Not yet. The registry already carries citations, so the agent does not need a separate regulatory reference skill. Add a skill when a measured failure calls for one. Two candidates are a regulatory profile pack (US IND single-site, non-IND, later multi-site) loaded per study, and a "respond to an IRB deficiency" playbook.

## 5. Presentation

The UI has three panes that share one run:

1. **Findings panel.** Rendered from `AuditRun`, not from chat text. A coverage banner comes first, for example "37 documents read, 2 pages unreadable, 1 requirement could not be checked". Findings are grouped by class. Each card shows subject, what is wrong, blocks-on date, slack, owner, action and evidence chips.
2. **Document viewer.** The existing binder viewer. An evidence chip opens the PDF at the page and highlights the quote.
3. **Chat.** The first message after an audit is a short brief, at most five sentences. It covers how many blockers there are, which one has the least slack, and what is unknown. Further detail lives in the panel. Finding IDs in chat text render as links to their cards. A post-check rejects any chat reply that names a finding ID not in the run, or that states a severity different from the run's.

The CLI keeps `oracle audit --json` as the canonical output. The panel and chat consume the same JSON.

## 6. Harness

Decided: Pydantic AI for the chat agent and the extraction agent. Local Ollama models run development and conversation tests. Bedrock is used for rigorous evals and deployment.

| Option | For | Against |
|---|---|---|
| **Pydantic AI** | Same type system as our facts. One interface over Ollama, Anthropic and Bedrock. Typed tools. Offline test model for deterministic conversation tests. | Another dependency to track. |
| **Claude Agent SDK** | Strong agent loop, skills, subagents, Bedrock via environment settings. | Built around filesystem and shell tools we do not want in a product handling site records. Claude only, so no local Ollama path. |
| **Hand-rolled loop** | Fewest moving parts. We already have `LLM` adapters. | We would rebuild tool-call parsing and streaming per provider. |
| **Strands / Bedrock Agents** | AWS native. | Weaker local development story. Ties the design to one cloud early. |

The audit pipeline does not need an agent framework. It is a fixed DAG run by our code. Only the chat agent and the extraction agent loop over tools.

## 7. Models

Initial assignments, each to be confirmed by the eval matrix in section 8.

| Role | Local dev | Hosted (Bedrock) | Why |
|---|---|---|---|
| Classify + extract, easy docs | qwen3.5:9b | Haiku 5.5 | Per-document, high volume, schema-bound |
| Extraction escalation and agent | gemma4:12b | Sonnet 5.5 | Scans, multi-doc PDFs, failed verification |
| Narrow judges | qwen3.5:9b | Haiku 5.5, escalate to Sonnet | Single question, label plus quote |
| Chat agent | qwen3.5:9b (plumbing only) | Sonnet 5.5 | Tool use and explanation, latency matters |
| Open review | none | Opus 5.5 | Rare, run once per audit, quality over cost |
| Grader (eval only) | none | Opus 5.5 or GPT | Never in the product path |

A binder is about 40 documents and 6k tokens of text. Hosted extraction is cheap per audit. Model choice should therefore be driven by recall on class 1 and 2 findings rather than cost.

## 8. Evaluation of the agent

Each layer is scored separately, so a miss can be attributed to one layer:

1. **Read.** Field accuracy against `truth.json`, quote verification rate, `unknown` rate.
2. **Audit.** The existing scorecard: class 1 and 2 recall, severity confusion, false blockers on clean and trap binders, evidence accuracy, ranking.
3. **Conversation.** Scripted multi-turn cases run against a stubbed or saved run:
   - the agent asks for the activation date when it is missing;
   - every finding ID it mentions exists in the run;
   - every severity and date it states matches the run;
   - `what_if` is used when dates change;
   - evidence links resolve.

   Grounding is checked by code. Tone and helpfulness are checked by a judge, scored lower.

The model matrix runs the read and audit layers across the section 7 candidates on the qualified dev set. Results go in `results.md`.

## 9. Build order

1. **Provenance in extraction.** Add `(page, quote)` per field and a quote verifier. Use the dev-04 signature misreads as the regression. This unblocks evidence links, read verification and `needs_review`.
2. **Run store and run identity.** `oracle audit` writes an immutable run, and repeated calls return it.
3. **Chat tools over the current v1 report.** Implement `audit`, `get_finding`, `read_evidence` and `what_if` against today's checks with Pydantic AI, wired to the existing Agent tab.
4. **Findings panel and evidence highlighting** in the viewer.
5. **Conversation eval** with five scripted cases.
6. **Swap verification to the v2 registry** after the bakeoff. Tools and UI are unchanged because they consume `Finding`.
7. **Extraction agent** for scans and multi-doc PDFs, after the dataset gains them (plan milestone 1.4).
8. **Open review** and **Bedrock** adapters.

Steps 1 to 5 can proceed now against frozen fixtures, alongside dataset qualification.

## 10. Decisions and open questions

- **Harness.** Pydantic AI. Local models for development, Bedrock for rigorous testing.
- **Hosting.** Bedrock on AWS is approved. The current binders are synthetic.
- **v1 scope.** Identify issues and name the owner of each. No drafted requests.
- **Open review.** Observations stay internal. Only the team sees them, as registry backlog, until their accuracy is measured.

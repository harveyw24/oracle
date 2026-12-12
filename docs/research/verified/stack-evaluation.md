# Stack Evaluation for the eBinder Audit Prototype

**Prepared:** 2026-12-11
**Scope:** Graph and rule layer, structured LLM output, PDF extraction and rendering, eval harness, and Python 3.14 compatibility.
**Status:** Verified research. Every claim carries a label.

- **[F]** marks a fact, cited to a page read for this review.
- **[F-local]** marks a fact measured on this machine (Python 3.14.4, Ollama 0.40.21, RTX 5070 Ti 16 GB). The method is in section 6.
- **[J]** marks a judgment. Treat it as a recommendation, not a finding.

## 0. Recommended stack

| Layer | Pick | Version (2026-12-11) | Why, in one line |
|---|---|---|---|
| Domain model | Pydantic v2 models plus pure rule functions | pydantic 2.14.4 | 20 rules over 40 documents do not need a graph engine. [J] |
| Graph view | NetworkX, used only for path-shaped rules and debug views | networkx 3.7 | In-process and dict-backed, with no server. [J] |
| Rule metadata | YAML rule registry (id, source, applicability, severity) feeding Python checks | n/a | Matches the README's "versioned machine-readable rules" plan. [J] |
| LLM output | Own `Extractor` protocol with two adapters: Ollama `format=` and Bedrock Converse `outputConfig.textFormat` | ollama 0.6.5, boto3 1.44.23 | Both providers now take a JSON schema natively, so no framework is needed. [J] |
| PDF extraction | PyMuPDF, one call per page | pymupdf 2.2 | Fast, exact per-page text, bboxes later. AGPL caveat. [J] |
| PDF rendering | Typst via the `typst` Python package, data passed in with `sys_inputs` | typst 0.15.2 | No system libraries, deterministic page breaks. [J] |
| Eval harness | Custom pytest-style scorer with plain precision, recall, F1, and nDCG | n/a | The metrics are set matching on findings, not text grading. [J] |

Every package in this table installed and imported on Python 3.14.4. [F-local]

## 1. Graph and ontology options

### 1.1 Options compared

| Option | What it is | Fit for 20 to 40 docs, about 20 rules |
|---|---|---|
| Typed Python objects plus rule functions | Pydantic models indexed by id; each rule is a function `BinderFacts -> list[Finding]`. | Best fit. Rules read like the requirements matrix and are unit-testable. Closed-world by construction: a missing key is a missing document. [J] |
| NetworkX | In-memory graph library. `MultiDiGraph` allows directed parallel edges; any hashable object can be a node; edges carry attribute dicts; storage is Python dicts. [F: NetworkX classes] | Good as a derived view for multi-hop checks (person -> delegation entry -> task -> training record). It adds nothing for single-document checks. [J] |
| RDF + OWL (rdflib, owlrl) | Ontology reasoning. | Poor fit for "missing document" rules. OWL makes the open-world assumption because it is "designed for inferring facts from incomplete data". [F: Oudshoorn et al. 2025] An absent triple is unknown, not false, so a min-cardinality axiom does not flag a missing 1572. [J, from that semantics] |
| RDF + SHACL (pySHACL) | Shape validation over an RDF graph. SHACL "treats the data as complete and must be validated under the closed-world assumption". [F: Oudshoorn et al. 2025] | Semantically right for missing-record checks (`sh:minCount` raises a result when value nodes are fewer than the minimum, §4.2.1). [F: W3C SHACL] Costs an RDF mapping layer and SPARQL for cross-node temporal rules. See 1.2. [J] |
| Kuzu | Embedded property-graph DB with Cypher. | Do not adopt. The GitHub repo `kuzudb/kuzu` is archived (last push 2025-10-10) [F-local: GitHub API] and its README says "We are archiving the KuzuDB project". [F: Kuzu README] The Register reported the project abandoned by its sponsor. [F: search result for The Register, 2025-10-14; the article itself was paywall-redirected and not read] |
| LadybugDB (Kuzu fork) | "Revival fork of Kuzu", MIT, started 2025. [F: dbdb.io] | Active: v0.23.1 released 2026-11-29, repo pushed 2026-12-12, cp314 wheels. [F-local] A young fork; nothing in our rules needs Cypher. [J] |
| FalkorDBLite | Embedded FalkorDB for Python. It "runs Redis as a separate process and communicates with it over a socket". Python 3.12+; Linux and Apple Silicon only, no Windows. Bundled Redis and FalkorDB module are SSPLv1/AGPLv3 (Redis also RSALv2). [F: falkordblite README] | Subprocess server, restrictive bundled licenses, 65 stars. Not worth it at this scale. [J] |
| DuckDB + DuckPGQ | SQL/PGQ (SQL:2023) graph queries as a community extension from CWI; "an ongoing research project"; DuckDB 2.0 needs `SET active_grammar_extensions = ['duckpgq']`. [F: DuckPGQ page] | Interesting if facts end up in tables, but research-grade and an extra query language. [J] |
| Neo4j | Server database; needs a pre-installed JVM (JDK 21 or 25 for current releases), 8 GB minimum memory on-premises. [F: Neo4j requirements] | Overkill for a local prototype. Used by the CO2 paper (1.3) for visualization and Cypher checks. [J] |

### 1.2 Open world, closed world, and temporal rules

- OWL is open-world; SHACL is closed-world. Combining them is hard because entailed facts can change a SHACL result. [F: Oudshoorn et al. 2025]
- SHACL does not require RDFS inferencing and makes no assumption about entailed triples; inference must be precomputed or declared with `sh:entailment`. [F: W3C SHACL §1.5, §3.2]
- SHACL Core compares dates only within one focus node: `sh:lessThan` and `sh:lessThanOrEquals` compare a property's values with another property's values "at the given focus node". [F: W3C SHACL §4.5.3–4.5.4] A rule such as "IRB approval date precedes the 1572 signature date on a different document" needs SPARQL-based constraints (Part 2, §5). [F: W3C SHACL] [J: that this rule shape is common in our matrix]
- pySHACL supports SHACL Advanced Features (rules), SHACL-JS, and `inference` options `rdfs`, `owlrl`, `both`, `none` (default `none`). Apache-2.0. [F: pySHACL README] Version 0.40.2 lists classifiers only up to 3.13, but it installed and ran a `sh:minCount` check correctly on 3.14.4. [F-local]

**Judgment.** Our checks are closed-world, temporal, and cross-document. Python functions express all three directly. SHACL would express the first well and the other two through embedded SPARQL strings, which are harder to test and debug than Python. [J]

### 1.3 Published LLM + KG + rules compliance work

| Work | Pipeline | Reported results |
|---|---|---|
| Anim, Robaldo, Wyner. *Information* 15(12):759, 2024. [F] | Hand-built OWL ontology; 48 SHACL-SPARQL CONSTRUCT rules and 26 SHACL shapes for Ghana petroleum local-content regulations; `sh:order` sequences rules. They built their own tooling because Protégé does not support SHACL-SPARQL. [F] | Argues OWL cannot express the needed aggregate and temporal reasoning. No runtime benchmarks; 8-individual case study. No LLM in the pipeline; LLM extraction is named as future work. [F] |
| PolicyKG. Kaewsawee, Silpasuwanchai, Anutariya. arXiv 2608.09028, Aug 2026, under review. [F] | LLM classifies policy sentences as obligation, permission, or prohibition, lifts them to first-order deontic logic, and emits SHACL shapes. LangGraph state machine with a validator per stage; a YAML vocabulary registry grounds predicates. [F] | Deontic classification 86.9% (κ = .709); SHACL shape F1 .866 on a 69-shape subset; 79.2% of rules go through the FOL path, the rest through an NL-to-SHACL fallback; LexDeMod Macro F1 .370 out of domain; repeated runs give hash-identical SHACL. [F] |
| CO2 (Co-Compliance Officer). Turaga et al. *IEEE Access* vol. 13, Dec 2025, DOI 10.1109/ACCESS.2025.3639228. [F] | LLMs (ChatGPT-5, Claude Sonnet 4.5, Gemini 2.5 Flash) build an EU AI Act knowledge graph in Neo4j; compliance checks are Cypher queries. [F] | Classic NER plus predefined Cypher "is not sufficient to effectively identify compliance issues". Quantitative results are graph structure metrics (nodes, edges, density, relevancy ratios), not precision or recall against ground truth. [F] |
| Baldwin, Ghanavati. arXiv 2604.27713, Apr 2026. [F] | KGs from 3 AI policy documents under a formal ontology versus an LLM-discovered schema; 42 QA tasks; 5 LLMs. [F] | KG augmentation improved scores for all five models; the LLM-discovered schema matched or beat the formal ontology. The abstract gives no numbers. [F] |

**Judgment.** All four papers put rules into a formal layer that the LLM does not decide, which supports our deterministic-checks design. None evaluates findings against injected-defect ground truth as we plan, so our eval design has no direct precedent to copy. PolicyKG's YAML registry is close to the rule-metadata registry in our README. [J]

### 1.4 Recommendation

Build `BinderFacts` as Pydantic models: documents, people, roles, dated events, and typed relations, each with page-level evidence. Write each rule as a pure function returning `Finding` objects tagged with the rule id from the YAML registry. Build a NetworkX `MultiDiGraph` from `BinderFacts` only when a rule needs a path query or for a debug graph dump. Revisit SHACL only if non-programmers must author rules. [J]

## 2. Structured LLM output

### 2.1 Provider capabilities

- **Ollama native.** Pass a JSON schema to `format`; the docs' Pydantic example passes `model_json_schema()` and parses with `model_validate_json`. The docs advise also putting the schema in the prompt and using temperature 0. Ollama's cloud does not support structured outputs. [F: Ollama docs] Self-hosted Ollama enforces `json_schema` through grammar-constrained decoding. [F: Pydantic AI Ollama page]
- **Known Ollama defects.** Issue #14645: `format` was ignored for qwen3.5 when `think=False` (reported on 0.17.6), closed by PR #15901 and confirmed fixed in 0.31.2; later commenters still saw chat-endpoint failures on 0.30.7 with `/no_think`. [F: ollama#14645] ollama-python #597 (open): thinking models such as qwen3:32b can leave `response` empty and put output in `thinking`; workarounds are `think=False` and larger `num_predict`. [F: ollama-python#597]
- **Measured here.** Ollama 0.40.21, `chat()` with `format=<Pydantic schema>`, temperature 0, one GCP-certificate text, 3 trials per cell. [F-local]

  | Model | think=False: valid / fields right | think=True: valid / fields right | Warm latency (no think / think) |
  |---|---|---|---|
  | qwen3.5:9b | 3/3, 9/9 | 3/3, 9/9 | ~1.1 s / ~23 s |
  | gemma4:12b | 3/3, 9/9 | 3/3, 9/9 | ~1.6 s / ~15 s |
  | qwen3:8b | 3/3, 9/9 | 3/3, **6/9** | ~0.8 s / ~10 s |

  No empty responses and no schema-invalid output. qwen3:8b with thinking returned schema-valid but wrong dates in every trial: a rerun gave `"effective_date": "1403-12-31"` and `"signed_on": "1503-12-31"` for a certificate dated 14 March 2026. [F-local] Constrained decoding guarantees shape, not truth, so date plausibility and evidence-quote checks belong in the deterministic layer. This is a smoke test of one easy document, not a reliability estimate; the eval harness should measure per-field accuracy on synthetic binders. Start with `think=False`: it was correct and 10 to 20 times faster here. [J]
- **Bedrock Converse.** Native structured outputs went GA on 2026-02-04 for Claude 4.5 models and select open-weight models. [F: search summary of the AWS What's New post; the post itself was not read] Converse takes `outputConfig.textFormat` with `type: json_schema`; `strict: true` on a tool definition is the alternative. [F: Bedrock structured-output guide] Limits that shape our schemas: every object must set `additionalProperties: false`; at most 12 optional properties and at most 16 union-typed (`anyOf` or type-array) properties per schema; no `minimum`, `maximum`, `minLength`, `maxLength`, or recursion; first use of a schema compiles a grammar for up to ~90 s (cached 24 h), so set the read timeout to at least 120 s; incompatible with citations on Anthropic models; hitting `maxTokens` returns truncated JSON. [F: Bedrock structured-output guide]
- **Consequence for Pydantic models.** By default Pydantic emits no `additionalProperties` and makes `X | None = None` fields optional. With `model_config = ConfigDict(extra="forbid")` and no defaults, it emits `additionalProperties: false` and lists nullable fields as required. [F-local] That satisfies the Bedrock rules, and the 16-union cap argues for one schema per document type rather than one large schema. [J]

### 2.2 Libraries

| Library | Ollama | Bedrock | Notes |
|---|---|---|---|
| ollama SDK + boto3 directly | `format=` schema [F] | Converse `outputConfig.textFormat` [F] | Two adapters of roughly 40 lines each; we own retry and validation. [J] |
| pydantic-ai 2.81.0 | `OllamaModel` over the OpenAI-compatible `/v1/chat/completions`; `NativeOutput` works on self-hosted 0.5.0+. [F] | `bedrock:` prefix uses boto3 Converse; a bare `output_type` uses NativeOutput where Bedrock supports it, else tool output; with Claude thinking it falls back because forced tool choice is not allowed. [F] | Default output mode is tool output; `PromptedOutput` is "often the least reliable"; output validators can raise `ModelRetry` (default budget 1). [F: Pydantic AI output docs] 16 releases in the last 30 days. [F-local: PyPI] |
| instructor 1.18.0 | `from_provider("ollama/...")`; auto-selects TOOLS mode for function-calling models, else JSON mode. [F] | `from_provider("bedrock/...")`; modes `JSON_SCHEMA`, `TOOLS_STRICT`, `TOOLS`, `MD_JSON`. [F] | The pages read do not state whether validation errors trigger re-asks. [F] |
| outlines 1.3.3 | Ollama supports only JSON-schema structure. [F: Outlines Ollama page] | Lists Anthropic and OpenAI, not Bedrock. [F: Outlines home] | Declares `Requires-Python <3.14` on PyPI. [F-local] Its value is local constrained decoding, which Ollama already does. [J] |
| LiteLLM 1.113.2 | Lists Ollama and Bedrock for `json_schema`; `supports_response_schema()` checks support. [F: LiteLLM JSON mode docs] | Same. | Compromised on PyPI twice in 2026: 1.82.7 and 1.82.8 in March, 1.107.0 on 2026-10-21, which ran a credential stealer on every interpreter start. [F: StepSecurity] A large dependency for a two-provider need. [J] |

### 2.3 Recommendation

Define one protocol: `extract(doc_type, pages, schema: type[BaseModel]) -> BaseModel`. Implement `OllamaExtractor` (`ollama.chat(format=schema.model_json_schema(), think=False, options={"temperature": 0})`) and `BedrockExtractor` (`boto3` `converse(outputConfig={"textFormat": {"type": "json_schema", ...}})`). Parse both with `model_validate_json` at the boundary and record model id, prompt hash, and schema hash on each assertion. This is the thinnest layer that swaps Ollama for Bedrock: two SDKs we already need, no framework. Move to pydantic-ai only if extraction becomes multi-step or tool-using. Avoid LiteLLM. [J]

## 3. PDF extraction and synthetic rendering

### 3.1 Extractors

| Library | License | Page provenance | Notes |
|---|---|---|---|
| PyMuPDF 2.2 | AGPL or commercial from Artifex. [F] | Iterate pages; `page.get_text()` per page; word and block bboxes available. [F-local for per-page text] | Benchmark on 7,031 pages: text extraction 8.01 s versus 101.64 s for PyPDF2 and 227.27 s for PDFMiner. [F: PyMuPDF docs] abi3 wheels, Python ≥3.11. [F-local] |
| pdfplumber 0.11.11 | MIT. [F-local: PyPI] | Per-page objects with character coordinates, font, size. [F] | Built on pdfminer.six; no OCR; "works best on machine-generated, rather than scanned, PDFs"; its README says PyMuPDF is "substantially faster". [F] |
| pypdf 7.3.1 | BSD-3-Clause. [F-local: PyPI] | Per-page `extract_text()`; layout mode. [F] | Docs warn about whitespace and coordinate errors in complex PDFs and say "pypdf is not OCR software". [F] |
| docling 2.158.0 | MIT. [F] | Docs list "provenance information" and bounding boxes "if available". [F] | Layout, reading order, tables, OCR, many formats, local execution. [F] Heavy ML dependencies. [J] |
| marker-pdf 2.2.1 | Code Apache-2.0; weights under a modified OpenRAIL-M, free below $5M funding or revenue. [F] | `--paginate_output` inserts page separators; JSON output is one item per page. [F] | GPU modes need Docker plus NVIDIA toolkit for vLLM. [F] |

**Recommendation.** Use PyMuPDF behind one function, `extract_pages(path) -> list[PageText(page_no, text)]`. Number pages in the prompt, require a `page` and a verbatim `evidence` quote on every extracted assertion, and check deterministically that the quote appears on that page. Synthetic PDFs are machine-generated, so OCR is not needed yet. If AGPL is a problem for distribution, swap in pypdf behind the same function. Add docling when real scanned binders arrive. [J]

### 3.2 Renderers

| Library | License | Install friction | Notes |
|---|---|---|---|
| typst 0.15.2 (`typst-py`) | Apache-2.0. [F-local: GitHub] | `pip install typst`; prebuilt abi3 and cp314 wheels. [F-local] | `typst.compile` returns PDF bytes when `output` is omitted; `sys_inputs` passes values that the template reads via `sys.inputs`; multi-file projects as a dict; PDF/A via `pdf_standards`. [F: typst-py README] |
| reportlab 5.1.3 | BSD. [F-local] | Pure wheel. [F-local] | Imperative canvas or flowables. Verbose for many document types. [J] |
| fpdf2 2.9.0 | LGPL-3.0. [F-local] | Pure wheel. [F-local] | Simple imperative API. [J] |
| weasyprint 70.0 | BSD. [F-local] | Needs Pango ≥1.44 and system libraries; Windows needs MSYS2. [F: WeasyPrint docs] | HTML and CSS templates. [J] |

**Recommendation.** Typst. Each document type is a `.typ` template, the ground-truth manifest goes in as JSON through `sys_inputs`, and an explicit `#pagebreak()` puts facts on known pages for provenance ground truth. A local run rendered a two-page Form 1572 stub and PyMuPDF returned each page's text on the right page. [F-local] [J for the choice]

## 4. Eval harness

| Option | Facts | Fit |
|---|---|---|
| Custom pytest-style scripts | n/a | Findings are typed records; scoring is set matching on `(rule_id, subject_id)` plus a rank metric. About 100 lines of Python. [J] |
| inspect-ai 0.3.297 (MIT) | `@scorer(metrics=[...])`; a `Score` value can be a scalar, a list, or a dict (with `None` for missing keys). [F: Inspect custom scorers] Python ≥3.11; active repo. [F-local] | Built around model-in-the-loop tasks and logs. Useful later to compare models on the extraction step. Heavier than needed for scoring a deterministic pipeline. [J] |
| promptfoo 0.127.0 (MIT) | Python assertions via `get_assert(output, context)` returning bool, float, or GradingResult. [F: promptfoo docs] Node package needing Node 22.22.2+ or 24.15+. [F-local: npm] OpenAI agreed to acquire it on 2026-03-09 and says it will "continue building the open-source project". [F: OpenAI] | Adds a Node toolchain and a YAML config layer to a Python project. [J] |

**Recommendation.** Write `eval/score.py`. Per binder, match predicted findings to ground-truth defects on `(rule_id, subject)`. Report precision, recall, and F1 overall and per rule and severity, plus ranking quality (nDCG@k and recall@k by severity). Score extraction separately, per field, against the manifest so a missed finding can be attributed to extraction or to the rule. Run it under pytest with a floor per metric so regressions fail CI. [J]

## 5. Versions and Python 3.14

Versions from the PyPI JSON API on 2026-12-11. "3.14 installed" means `uv pip install` into a CPython 3.14.4 venv and `import` succeeded. [F-local]

| Package | Version | Requires-Python | Declares 3.14 | 3.14 installed |
|---|---|---|---|---|
| pydantic | 2.14.4 | ≥3.10 | yes | yes |
| networkx | 3.7 | ≥3.12, excludes 3.14.1 | yes | yes |
| ollama | 0.6.5 | ≥3.8 | no classifiers | yes |
| boto3 | 1.44.23 | ≥3.10 | yes | yes |
| pymupdf | 2.2 | ≥3.11 (cp311 abi3 wheel) | no classifiers | yes |
| typst | 0.15.2 | ≥3.9 (abi3 plus cp314t wheels) | no classifiers | yes |
| pyshacl / rdflib | 0.40.2 / 7.6.0 | ≥3.9 / ≥3.8.1 | no (to 3.13) / yes | yes, SHACL check ran |
| pypdf | 7.3.1 | ≥3.10 | yes | yes |
| reportlab / fpdf2 | 5.1.3 / 2.9.0 | ≥3.10 / ≥3.11 | yes / yes | yes |
| pydantic-ai-slim[bedrock] | 2.81.0 | ≥3.11 | yes | yes |
| instructor | 1.18.0 | ≥3.10, <4 | no classifiers | yes |
| ladybug / falkordblite | 0.23.1 / 0.13.1 | ≥3.11 / ≥3.12 | cp314 wheels / yes | yes |
| kuzu | 0.11.3 (2025-10-10, final) | none | cp314 Linux wheels only | resolves |
| duckdb | 2.0.1 | ≥3.11 (cp312 abi3) | yes | resolves |
| outlines | 1.3.3 | ≥3.10, **<3.14** | no | uv resolves it, but the declared bound excludes 3.14 |
| litellm | 1.113.2 | ≥3.10, <3.16 | no classifiers | resolves |
| docling / marker-pdf | 2.158.0 / 2.2.1 | ≥3.10 | yes / no classifiers | resolves |
| inspect-ai | 0.3.297 | ≥3.11 | no classifiers | resolves |

Ollama server: local 0.40.21; latest release v0.40.22 (2026-12-05). [F-local: GitHub API] Pin the server version in the README, because structured-output behavior has regressed across releases (2.1). [J]

## 6. Local verification method

All scripts lived in the session scratchpad and were not committed.

1. `uv venv -p /usr/bin/python3.14`, then `uv pip install --dry-run <pkg>` for each candidate, then a real install and import of the recommended set plus pySHACL, instructor, pydantic-ai, LadybugDB, and FalkorDBLite.
2. Smoke script: `typst.compile()` of a two-page document, PyMuPDF per-page extraction, a pySHACL `sh:minCount` shape against a `Site` with no delegation log (returned `conforms=False` with the custom message), and a NetworkX `MultiDiGraph` edge.
3. Ollama probe: a Pydantic `Assertion` model (enum `doc_type`, nullable `protocol_id`, list of names, list of `Signature(signer_name, signed_on: date | None)`, nullable `effective_date`); 3 models × `think` on/off × 3 trials; scored schema validity and 3 exact fields.

## Sources

- NetworkX graph classes: https://networkx.org/documentation/stable/reference/classes/index.html
- W3C SHACL Recommendation: https://www.w3.org/TR/shacl/
- pySHACL README: https://github.com/RDFLib/pySHACL
- Oudshoorn, Ortiz, Simkus, "SHACL Validation in the Presence of Ontologies", arXiv 2507.12286: https://arxiv.org/abs/2507.12286
- Kuzu README (archived): https://raw.githubusercontent.com/kuzudb/kuzu/master/README.md
- LadybugDB on dbdb.io: https://dbdb.io/db/ladybugdb
- FalkorDBLite README: https://github.com/FalkorDB/falkordblite
- DuckPGQ extension page: https://duckdb.org/community_extensions/extensions/duckpgq
- Neo4j system requirements: https://neo4j.com/docs/operations-manual/current/installation/requirements/
- Anim, Robaldo, Wyner 2024: https://www.mdpi.com/2078-2489/15/12/759
- PolicyKG, arXiv 2608.09028: https://arxiv.org/abs/2608.09028
- CO2, IEEE Access 2025 (NSF PAR copy): https://par.nsf.gov/servlets/purl/10714462
- Baldwin, Ghanavati, arXiv 2604.27713: https://arxiv.org/abs/2604.27713
- Ollama structured outputs docs: https://docs.ollama.com/capabilities/structured-outputs
- Ollama structured outputs blog (2024-12-06): https://ollama.com/blog/structured-outputs
- ollama issue 14645: https://github.com/ollama/ollama/issues/14645
- ollama-python issue 597: https://github.com/ollama/ollama-python/issues/597
- Amazon Bedrock structured outputs guide: https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html
- Pydantic AI output modes: https://pydantic.dev/docs/ai/core-concepts/output/
- Pydantic AI model overview: https://pydantic.dev/docs/ai/models/overview/
- Pydantic AI Ollama: https://pydantic.dev/docs/ai/models/ollama/
- Pydantic AI Bedrock: https://pydantic.dev/docs/ai/models/bedrock/
- Instructor Ollama: https://python.useinstructor.com/integrations/ollama/
- Instructor Bedrock: https://python.useinstructor.com/integrations/bedrock/
- Outlines home: https://dottxt-ai.github.io/outlines/latest/
- Outlines Ollama: https://dottxt-ai.github.io/outlines/latest/features/models/ollama/
- LiteLLM JSON mode: https://docs.litellm.ai/docs/completion/json_mode
- StepSecurity on LiteLLM 1.107.0: https://www.stepsecurity.io/blog/litellm-1-107-0-compromised-pypi-backdoored-wheels-credential-stealer
- PyMuPDF about and license: https://pymupdf.readthedocs.io/en/latest/about.html
- pdfplumber README: https://github.com/jsvine/pdfplumber
- pypdf text extraction: https://pypdf.readthedocs.io/en/stable/user/extract-text.html
- Docling docs: https://docling-project.github.io/docling/ and https://docling-project.github.io/docling/concepts/docling_document/
- Marker README: https://github.com/datalab-to/marker
- typst-py README: https://github.com/messense/typst-py
- WeasyPrint first steps: https://doc.courtbouillon.org/weasyprint/stable/first_steps.html
- Inspect custom scorers: https://inspect.aisi.org.uk/custom-scorers.html
- promptfoo Python assertions: https://www.promptfoo.dev/docs/configuration/expected-outputs/python/
- OpenAI to acquire Promptfoo: https://openai.com/index/openai-to-acquire-promptfoo/
- PyPI JSON API (versions, Requires-Python, wheels): https://pypi.org/pypi/<package>/json

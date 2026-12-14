# Presenting an ontology to an LLM agent: evidence review (2026-12-13)

Opened and read (via fetch): KG-LLM-Bench 2504.07087; 2402.11541; 2411.10541 (abstract only); Talk like a Graph 2310.04560 (abstract only); Text2Cypher schema filtering 2505.05118; CROWN-QA (alphaxiv 2608.04591); Anthropic context-engineering and tool-writing posts; GraphRAG query overview. Palantir, ClosureBench, 2510.14296, CC-RAG, Neo4j graph builder: search-result snippets only, not opened.

## Ranked recommendations

1. No format wins; measure on your own model. (Strong, empirical.)
- KG-LLM-Bench (https://arxiv.org/html/2504.07087v1): 5 formats x 7 models. Mean accuracy: JSON .419, edge list .412, YAML .406, Turtle .349, JSON-LD .342. Best format flips per model (Claude 3.5 Sonnet best on Turtle .498; others on list/JSON/YAML). Mean input tokens: list 2.6k, YAML 2.9k, JSON 4.5k, Turtle 8.2k, JSON-LD 13.5k. Authors attribute the weaker RDF results partly to verbosity but did not test this.
- Prompt-format study (https://arxiv.org/abs/2411.10541): text/Markdown/JSON/YAML moved GPT-3.5 by up to 40% on one task; GPT-4 was much more robust. Older OpenAI models only.
- Talk like a Graph (https://arxiv.org/abs/2310.04560): encoder choice changes accuracy 4.8-61.8%, but on synthetic graph-algorithm tasks, not ontology comprehension.
- Practical read: avoid verbose RDF/OWL syntax (Turtle, JSON-LD, RDF/XML). Use compact edge lists, YAML or tables. Run a small A/B on your dev set with your agent model, since format ranking is model-specific.

2. Linearized triples vs natural-language verbalization: unresolved. (Mixed.)
- https://arxiv.org/html/2402.11541v4: unordered linearized triples beat fluent NL for KG QA (ChatGPT 1-hop DocRED 55.3 -> 73.4). Ordering or ranking helped only some models.
- A CEUR SKGi short paper (https://ceur-ws.org/Vol-4292/SKGi-paper2-short.pdf, snippet only) says NL is about equal. No study I found tests the thing you need, which is explaining rules and dependencies to an agent.
- Hybrid is reasonable but untested: compact structured lines, each with a one-sentence gloss.

3. Retrieve on demand; keep a small always-on map. (Moderate for pruning, strong as vendor guidance.)
- Anthropic context engineering (https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents): "smallest set of high-signal tokens". Keep lightweight pointers and load on demand. Hybrid (some up front, some just-in-time) "often works best". Costs: latency, and the agent needs good tools or it wastes context on dead ends. Vendor opinion, no ablation.
- Text2Cypher (https://arxiv.org/html/2505.05118v2): exact-match pruning cut P95 schema tokens about 6x (2,697 -> 529) and cost 2.5-2.7x. Small models gained accuracy. Larger models were flat or lost about 2% (Gemini 1.5 Flash was slightly better with longer prompts). Over-pruning can drop needed elements. So pruning is mainly a cost win for strong models.
- Text-to-SQL retrieved schema beat full schema on BIRD/Spider (https://arxiv.org/pdf/2510.14296, snippet only).
- Your case: ~55 checks is small. Pruning pays once the catalog is large or the model small. Keep the structural skeleton always loaded; fetch per-check detail through a tool.

4. Design ontology tools for agents. (Vendor guidance.)
- https://www.anthropic.com/engineering/writing-tools-for-agents: consolidate tools around workflows, namespace them, return high-signal fields with a concise/detailed switch (about 1/3 the tokens), name parameters unambiguously, write actionable errors, paginate and truncate with hints. Explain "niche terminology and resource relationships" in descriptions.
- Palantir (docs listed in search; snippets only): Agent Studio/AIP Logic/Ontology MCP expose object query, link traversal, function and action tools. Logic's query tool restricts which object types and properties the model sees "to keep prompts token-efficient". Calls run under the user's permissions and actions can need confirmation. https://palantir.com/docs/foundry/agent-studio/tools , https://palantir.com/docs/foundry/ontology-mcp/overview/
- GraphRAG (https://microsoft.github.io/graphrag/query/overview/): local search for entity-specific questions (graph plus source chunks), global search for whole-corpus questions (map-reduce over community reports), DRIFT bridges the two. Page gives no prompt-format details. For you: a "global" summary of how the checks hang together always loaded, "local" detail on demand.
- Pattern: always-on skeleton (entity types, check families, owners), with tools like describe_check(id), dependents_of(fact), explain_finding(id).

5. State closure explicitly; do not rely on the model to infer it. (Moderate, one new benchmark.)
- CROWN-QA (https://www.alphaxiv.org/abs/2608.04591.md, abstract-level read): models over-close, treating absence as negation, especially with partial evidence. A definition-aware prompt plus CoT lifted accuracy (Haiku 73.7 -> 89.9) and cut over-closure (40.8 -> 12.4). Abstain instructions mostly traded over-closure for under-closure. Prompting redistributes errors and does not remove them.
- ClosureBench (https://arxiv.org/pdf/2611.26335, snippet only) proposes a per-source closure contract (open, closed or local-closed).
- Write per-source scope: "closed for these 55 checks over extracted facts; open for everything else. No finding means checked and clean only if the check ran and its inputs were present. Missing or unextracted facts mean unknown." Report check coverage and input completeness per finding, and let tools return "not evaluated" distinct from "pass".

6. Dependencies and ripple effects: present explicit edges and paths. (Weak to moderate; I found no direct study.)
- CC-RAG and causal-graph CoT (https://arxiv.org/html/2506.08364v2, https://arxiv.org/pdf/2501.14892): explicit cause-effect DAGs with forward/backward chaining beat plain RAG. Evidence is on QA corpora, not rule engines.
- 2402.11541 shows corrupted subgraphs hurt a lot (ChatGPT 82.6 -> 54.3 with 90% replaced), so wrong or noisy edges are costly. Keep the dependency list accurate and generated from code.
- Best option: have a tool compute the closure deterministically (fact -> checks that read it -> findings affected -> owner) and give the model the result, rather than asking it to chain edges in its head. This follows from your "code decides" principle and is not an empirically tested claim.

7. Include a short "what this is, limits, when to trust" header. (Vendor opinion, plausible.)
- Anthropic: right "altitude", XML or Markdown sections, minimal but sufficient, a few canonical examples rather than edge-case lists. Add provenance and confidence to facts. State that extraction can be wrong and that a wrong fact propagates to every dependent check.

## Gaps
- No controlled study compares ontology serializations for agent system prompts with rules, ownership and dependencies. Extrapolating from KG QA and graph-algorithm benchmarks is the best available.
- Most numbers come from 2023-2025 models. Re-test on yours.
- Palantir and Neo4j LLM Graph Builder claims rest on docs and search snippets, not read in full.

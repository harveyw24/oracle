# Agent harness options (research, 2026-12-12)

Not committed. Sources are pages read this session. Claims marked (unverified) came from search snippets or memory only.

## Findings on the ChatGPT-account question (decides most of the ranking)

- Codex auth docs ([learn.chatgpt.com/docs/auth](https://learn.chatgpt.com/docs/auth)): two logins. ChatGPT sign-in is subscription access. API-key sign-in bills at API rates. OpenAI says API keys are the recommended default for automation, and access tokens are an enterprise-admin feature for trusted scripts. The page does not say whether third-party tools may use ChatGPT credentials. Using the subscription from our own harness is therefore a policy grey area. The CLI itself is the sanctioned path.
- **PydanticAI ships an `openai-codex:` provider** ([docs](https://pydantic.dev/docs/ai/models/openai-codex/)). After one `codex login`, it reads `~/.codex/auth.json` and runs `Agent('openai-codex:gpt-5.6-luna')` against the Codex backend with no API key. Limits: streaming-only backend (`run_sync` still works), `max_tokens`, `temperature` and `top_p` dropped, `store=false`, no `count_tokens`, no device-code login yet. The docs say use is governed by our OpenAI agreement. I did not verify that `gpt-5.6-terra@medium` works through it. Check this first.
- LiteLLM has a `chatgpt/` provider using a device-code flow ([docs](https://docs.litellm.ai/docs/providers/chatgpt)). It is interactive and fragile in proxies, and it strips token-limit fields. OpenAI Agents SDK reaches it only through its LiteLLM adapter ([doc moved](https://openai.github.io/openai-agents-python/models/litellm)). That is two adapters deep on an unofficial auth path.
- Codex SDK: the TypeScript `@openai/codex-sdk` wraps the CLI over JSONL ([socket.dev listing](https://socket.dev/npm/package/@openai/codex-sdk)). The Python `codex-sdk-python` on PyPI appears third-party. Both only give a Codex-shaped loop (see below).

Bottom line: a paid API key is not required to reach GPT-5.6 if we use the Codex CLI or PydanticAI's `openai-codex` provider. Every other framework route needs either an API key (clean, billed per token) or an unofficial credential path.

## Options

### 1. PydanticAI (best fit)
- Models: OpenAI (Chat and Responses), Anthropic, Ollama, vLLM, Bedrock, Vertex, OpenRouter, LiteLLM-over-HTTP and more; `provider:model` strings ([models overview](https://pydantic.dev/docs/ai/models/overview.md)). It also has `ModelFallback`.
- Tools are typed functions with validated args. Structured final output is `output_type=PydanticModel` with automatic retry on validation failure ([overview](https://pydantic.dev/docs/ai/overview/)). The codebase is already pydantic and `documents.py`/findings models can be reused directly.
- Ollama: `NativeOutput` is grammar-constrained on self-hosted Ollama. Ollama Cloud does not enforce schemas ([Ollama page](https://pydantic.dev/docs/ai/models/ollama/)). Tool calling goes through the OpenAI-compatible endpoint, so quality depends on the local model.
- Tracing: OpenTelemetry-native, Logfire optional, any OTLP backend. The page does not document message-history capture. In practice `result.all_messages()` returns every request, response, tool call and tool return, and `result.usage()` returns tokens. I did not verify this. A custom dump to our JSON is easy, and cost needs our own price table (genai-prices exists).
- Workflow: PydanticAI is a loop. Fixed pipeline steps are plain Python that call `agent.run` several times. A graph library (pydantic-graph) exists if wanted (unverified).
- Effort: low, a few days. Lock-in: low to medium. Tool functions are plain Python, so they are portable. Risks: young, fast-moving API. The Codex provider has the limits above. No built-in read-only sandbox, but our tools only expose binder paths, so it is easy.

### 2. LiteLLM + hand-rolled loop (~200-300 lines)
- LiteLLM normalizes tool calling and usage across OpenAI, Anthropic and Ollama, and has a `chatgpt/` subscription provider (fragile, see above). Our `llm.py` already has the `LLM` protocol and Codex/Claude CLI adapters. A hand-rolled loop fits "LLMs read, code decides" and gives full trace control: each turn, full tool result, usage, `response_cost`.
- Risks: we own retries, tool-schema quirks across providers, parallel tool calls, strict-schema handling (we already hit Ollama optional keys) and the final-output forcing. LiteLLM itself is a large dependency with a history of version churn (unverified). Lock-in: none. Effort: about one week to get all three providers solid.
- Variant: keep `ClaudeCli` and `CodexCli` as "backends" for extraction only, and use LiteLLM/PydanticAI for the agent loop.

### 3. OpenAI Agents SDK (+ LiteLLM adapter)
- Good tracing hooks (`add_trace_processor`, custom `TracingProcessor`, spans for generations, tools) and guardrails ([tracing](https://openai.github.io/openai-agents-python/tracing/)). The default exporter ships traces to OpenAI, so disable it, because this is PHI-adjacent regulatory data. Non-OpenAI models go through the LiteLLM extension, where usage appears only with `include_usage=True`.
- It wants `OPENAI_API_KEY`. The ChatGPT-account route is not documented. Tool and structured-output behavior with non-OpenAI models is the usual weak spot (unverified). Lock-in is medium, because its abstractions (handoffs, sessions) are OpenAI-shaped. Worse fit than PydanticAI on every axis except built-in trace spans.

### 4. Claude Agent SDK
- Strong: in-process custom tools via `@tool` + `create_sdk_mcp_server`, `disallowed_tools` to remove built-ins, hooks, and `ResultMessage` with `total_cost_usd` and per-model `model_usage` ([Python reference](https://code.claude.com/docs/en/agent-sdk/python.md), [custom tools](https://code.claude.com/docs/en/agent-sdk/custom-tools)).
- Fails the main requirement: it drives Claude Code and Claude models (plus Bedrock/Vertex/gateway of Claude). No GPT, no Ollama. It is useful only as the Claude arm of an eval, not as the harness.

### 5. Codex CLI/SDK as the loop
- Zero credential risk, since it is the sanctioned ChatGPT path, and it is what we use today in `CodexCli`. But custom fine-grained tools must be exposed as an MCP server (we already have a stdio one), the loop and system prompt are Codex's own (its built-in shell/patch tools need to be disabled or sandboxed), and traces come as JSONL events, so token/cost detail is thinner. GPT-only, so Claude and Ollama need separate paths. Good as the "GPT arm" fallback, not as the harness.

### 6. LangGraph
- Real workflow graphs, checkpoints, wide model support via LangChain. Heavy abstraction and a large dependency tree for a pipeline of about five steps. Tracing leans on LangSmith (OTel possible). Lock-in is high. Not recommended.

### 7. smolagents, DSPy
- smolagents is code-writing agents (the model emits Python), which contradicts "code decides" and needs sandboxing. DSPy optimizes prompts and signatures and could help extraction prompts later, but it is not a tool-calling harness with tracing as we need. Skip both for now.

## Ranked recommendation

1. **PydanticAI** with a thin `oracle.harness` layer. Provider strings give GPT (`openai-codex:` with ChatGPT credits, or `openai:` with a key later), Claude, and Ollama behind one interface. Fixed steps are plain Python. Our own JSON trace writer sits on top of `all_messages()` and `usage()`.
2. **LiteLLM + hand-rolled loop**, if PydanticAI's Codex provider cannot run `gpt-5.6-terra@medium` or its message capture proves too lossy. It is also the escape hatch: because tools and trace schema stay ours, switching from PydanticAI to this loop is a day or two.
3. **Codex CLI over our MCP server** as the GPT-only fallback for official-path runs. Keep Claude Agent SDK only for a "Claude Code plugin" arm, which already exists.

## Sketch for #1

Spike first (half a day): `codex login`, run a one-tool agent on `openai-codex:gpt-5.6-terra` at medium reasoning, one on `anthropic:claude-haiku`, one on `ollama:qwen3.5:9b`. Confirm tool calls, `output_type`, token usage and reasoning-effort setting on each.

Tools (read-only, scoped to the binder root, all return JSON with ids and evidence paths; code owns everything deterministic):
- `list_documents()`: path, page count, classified type, extraction status.
- `read_document(path, pages?)`: PyMuPDF text with page markers, truncated and paged.
- `get_facts(path)`: typed extracted facts (from cache) plus source quotes if available.
- `query_graph(kind: person|document|requirement|study, id)`: node, edges, applicable requirements, resolved dates and versions from `binder.py`/`graph/`.
- `list_findings()`: the deterministic findings so far, ranked, with check ids. This is the only source of the final list.
- `reextract_field(path, field, hint?)`: reruns one schema-bound extraction through the cheap extraction LLM, then normalizers in `binder.py`. Returns old/new value and re-evaluated findings.
- `propose_finding(check, subject, evidence[], rationale)`: validated against `CHECKS`. Code rechecks the evidence, assigns tier, dedupes against rule output, and either accepts it into a "model-proposed" lane or rejects it with a reason. It never sets severity.
- `set_context(as_of, activation_date, profile)`: kept out of the model's hands for evals (passed in the run config).

Loop:
1. Pipeline steps in plain Python: extract per PDF (existing code, optionally parallel), resolve, run rules and graph, rank. The result becomes a `Baseline`.
2. Agentic step (`Agent(model, tools=toolset, output_type=ChatAnswer, usage_limits=...)`): system prompt plus the user question. The model uses tools to verify uncertain facts and proposes findings. A `max turns/tool calls` cap applies.
3. Final structured output: `ChatAnswer{summary, items:[finding_id], proposals:[...], caveats}`. Items must reference ids from `list_findings()`. A validator rejects unknown ids or invented tiers. The renderer, not the model, orders and prints the list.
4. Condition config (pydantic): `{model, effort, system_prompt_id, toolset: [names], pipeline_steps, limits}`. A/B arms vary only this object, with the same user prompt.

Trace: one JSON per run with config, every message part (system, user, model text and reasoning summary, tool call args, full tool result), per-request usage, computed cost from a price table (subscription runs: tokens only, cost marked as notional), timings, deterministic baseline and final list. Fits the dashboard's existing trace shape (see `graph/trace.py` and `Metered`) (not checked in depth).

Sandbox: tools take only relative paths, resolve against the binder root, and reject escapes and symlinks. There are no shell or write tools, so read-only holds by construction.

## Open questions
- Does `openai-codex:` accept `gpt-5.6-terra` and a reasoning-effort setting? Is it acceptable under OpenAI's terms for our evals? Ask or read the Codex terms.
- Per-run determinism: the Codex provider drops temperature, so repeated runs need seeds-by-repetition in evals.
- Local Ollama tool-calling quality is the weak link for the agentic step. Use Ollama for extraction and cheap smoke runs only (consistent with the memory note on one model for judgment).

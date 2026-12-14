"""Schema-constrained LLM calls behind one interface. Spec strings: provider:model."""

import json
import os
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import httpx


class LLM(Protocol):
    name: str

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict: ...


def strict_schema(schema: dict) -> dict:
    """Every object closed and every property required (nullable instead of optional), as OpenAI and Bedrock need."""

    def walk(node):
        if isinstance(node, dict):
            field_maps = {"$defs", "definitions", "properties", "patternProperties", "dependentSchemas"}
            node = {
                key: {name: walk(value) for name, value in child.items()} if key in field_maps else walk(child)
                for key, child in node.items()
                if key not in ("default", "title")
            }
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"])
            return node
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(schema)


class GenerationLimitExceeded(ValueError):
    pass


def ollama_host() -> str:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    return host if "://" in host else f"http://{host}"


@dataclass
class Ollama:
    """A local model on the native /api/chat endpoint, which honours num_ctx; the OpenAI-compatible one does not."""

    model: str
    url: str = field(default_factory=ollama_host)
    num_ctx: int = 16384
    # Without a cap a looping structured answer keeps generating past the context window and holds Ollama's only slot.
    num_predict: int | None = 8192
    temperature: float = 0

    @property
    def name(self) -> str:
        return f"ollama:{self.model}"

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict:
        options = {"temperature": self.temperature, "num_ctx": self.num_ctx}
        if self.num_predict is not None:
            options["num_predict"] = self.num_predict
        response = httpx.post(
            f"{self.url}/api/chat",
            json={
                "model": self.model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "format": strict_schema(schema),
                "stream": False,
                "think": False,
                "options": options,
            },
            timeout=600,
        )
        response.raise_for_status()
        payload = response.json()
        if self.num_predict is not None and payload.get("done_reason") == "length":
            raise GenerationLimitExceeded(f"{self.name} reached its generation limit")
        try:
            return json.loads(payload["message"]["content"])
        except json.JSONDecodeError as error:
            if payload.get("done_reason") == "length":
                raise GenerationLimitExceeded(
                    f"{self.name} reached its generation limit before returning JSON"
                ) from error
            raise


def ollama_models(url: str | None = None, timeout: float = 0.5) -> list[str] | None:
    """Names of the models the Ollama server has pulled, or None when no server answers within the timeout."""
    try:
        reply = httpx.get(f"{url or ollama_host()}/api/tags", timeout=timeout)
        reply.raise_for_status()
        return [row["name"] for row in reply.json()["models"]]
    except httpx.HTTPError, ValueError, KeyError:
        return None


@dataclass
class AnthropicApi:
    model: str
    max_tokens: int = 16384

    @property
    def name(self) -> str:
        return f"anthropic:{self.model}"

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict:
        return self.run(system, prompt, schema)[0]

    def run(self, system: str, prompt: str, schema: dict) -> tuple[dict, float]:
        from anthropic import Anthropic

        reply = Anthropic().messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            tools=[{"name": "answer", "description": "Return the answer.", "input_schema": schema}],
            tool_choice={"type": "tool", "name": "answer"},
        )
        if reply.stop_reason == "max_tokens":
            raise GenerationLimitExceeded(f"{self.name} reached its generation limit")
        answer = next(block.input for block in reply.content if block.type == "tool_use")
        return answer, api_usd(self.model, reply.usage.input_tokens, reply.usage.output_tokens)


def api_usd(model: str, input_tokens: int, output_tokens: int, cache_read: int = 0, cache_write: int = 0) -> float:
    """API list price of a call; input_tokens counts cached tokens too."""
    from genai_prices import Usage, calc_price

    try:
        usage = Usage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read,
            cache_write_tokens=cache_write,
        )
        return float(calc_price(usage, model, provider_id="anthropic").total_price)
    except LookupError:
        return 0.0


@dataclass
class ClaudeCli:
    model: str

    @property
    def name(self) -> str:
        return f"claude:{self.model}"

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict:
        return self.run(system, prompt, schema, effort)[0]

    def run(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> tuple[dict, float]:
        with tempfile.TemporaryDirectory() as cwd:
            result = subprocess.run(
                [
                    "claude",
                    "-p",
                    "--safe-mode",
                    "--strict-mcp-config",
                    "--disable-slash-commands",
                    "--setting-sources",
                    "",
                    "--no-session-persistence",
                    "--model",
                    self.model,
                    *(["--effort", effort] if effort else []),
                    "--output-format",
                    "json",
                    "--tools",
                    "",
                    "--system-prompt",
                    system,
                    "--json-schema",
                    json.dumps(schema),
                ],
                input=prompt,
                capture_output=True,
                text=True,
                cwd=cwd,
                env={k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_") and k != "CLAUDECODE"},
                timeout=1200,
            )
        payload = json.loads(result.stdout)
        if payload.get("is_error") or "structured_output" not in payload:
            raise RuntimeError(f"claude CLI failed: {payload.get('result') or result.stderr[-500:]}")
        return payload["structured_output"], payload.get("total_cost_usd") or 0.0


@dataclass
class CodexCli:
    model: str
    isolated: bool = False

    @property
    def name(self) -> str:
        return f"codex:{self.model}"

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict:
        with tempfile.TemporaryDirectory() as cwd:
            answer, _ = self.run_at(Path(cwd), f"{system}\n\n{prompt}", schema, effort=effort)
            return answer

    def run_at(
        self, cwd: Path, prompt: str, schema: dict, *, timeout: int = 1800, effort: str | None = None
    ) -> tuple[dict, dict]:
        with tempfile.TemporaryDirectory(prefix="oracle-codex-output-") as output_dir:
            schema_file, out_file = Path(output_dir, "schema.json"), Path(output_dir, "out.json")
            schema_file.write_text(json.dumps(strict_schema(schema)))
            isolation = (
                [
                    "--ignore-user-config",
                    "--ignore-rules",
                    "-c",
                    "project_doc_max_bytes=0",
                    "-c",
                    'approval_policy="never"',
                ]
                if self.isolated
                else []
            )
            model, _, suffix = self.model.partition("@")
            effort = effort or suffix
            reasoning = ["-c", f'model_reasoning_effort="{effort}"'] if effort else []
            result = subprocess.run(
                [
                    "codex",
                    "exec",
                    *isolation,
                    *reasoning,
                    "-m",
                    model,
                    "--skip-git-repo-check",
                    "--ephemeral",
                    "--json",
                    "-s",
                    "read-only",
                    "--output-schema",
                    str(schema_file),
                    "-o",
                    str(out_file),
                    "-",
                ],
                input=prompt,
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=timeout,
            )
            events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
            if result.returncode or not out_file.exists():
                errors = [
                    event.get("error", event.get("message")) for event in events if event["type"] == "turn.failed"
                ]
                raise RuntimeError(f"codex failed: {errors[-1] if errors else result.stderr[-800:]}")
            details = {
                "usage": next(
                    (event["usage"] for event in reversed(events) if event["type"] == "turn.completed"), None
                ),
                "commands": [
                    {"command": item["command"], "exit_code": item.get("exit_code")}
                    for event in events
                    if event["type"] == "item.completed"
                    if (item := event["item"])["type"] == "command_execution"
                ],
            }
            return json.loads(out_file.read_text()), details


# Standard API list prices per million tokens (input, cached input, output); gpt-6.1-terra as listed 2026-11.
CODEX_PRICES = {"gpt-5.6-terra": (2.00, 0.20, 12.00), "gpt-6.1-terra": (1.00, 0.05, 5.00)}
LONG_CONTEXT_TOKENS = 272_000


def codex_usd(model: str, usage: dict | None) -> float | None:
    """API list-price cost of a Codex turn (USD per million: input, cached input, output). Codex itself bills plan
    credits, so this is the dollar figure a metered run would have cost. Output includes reasoning tokens."""
    price = CODEX_PRICES.get(model.removeprefix("codex:").split("@")[0])
    if price is None or not usage:
        return None
    cached = usage.get("cached_input_tokens") or 0
    fresh = (usage.get("input_tokens") or 0) - cached
    long = (usage.get("input_tokens") or 0) > LONG_CONTEXT_TOKENS
    usd = (fresh * price[0] + cached * price[1]) * (2 if long else 1) + (usage.get("output_tokens") or 0) * price[2] * (
        1.5 if long else 1
    )
    return round(usd / 1e6, 4)


@dataclass
class Metered:
    """Sums the cost of the calls the wrapped model reports. Codex and local models report none."""

    llm: LLM
    cost_usd: float = 0.0
    calls: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _last: threading.local = field(default_factory=threading.local, repr=False)

    @property
    def last_cost(self) -> float | None:
        """Cost of this thread's most recent call."""
        return getattr(self._last, "cost", None)

    @property
    def name(self) -> str:
        return self.llm.name

    def generate(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict:
        extra = {"effort": effort} if effort else {}
        if isinstance(self.llm, ClaudeCli):
            answer, cost = self.llm.run(system, prompt, schema, **extra)
        elif isinstance(self.llm, AnthropicApi):
            answer, cost = self.llm.run(system, prompt, schema)
        else:
            answer, cost = self.llm.generate(system, prompt, schema, **extra), 0.0
        self._last.cost = cost
        with self._lock:
            self.cost_usd += cost
            self.calls += 1
        return answer


PROVIDERS = {"ollama": Ollama, "anthropic": AnthropicApi, "claude": ClaudeCli, "codex": CodexCli}


def connect(spec: str) -> LLM:
    provider, _, model = spec.partition(":")
    if provider not in PROVIDERS or not model:
        raise ValueError(f"model spec must be one of {sorted(PROVIDERS)} followed by :model, got {spec!r}")
    return PROVIDERS[provider](model)

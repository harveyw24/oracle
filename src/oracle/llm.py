"""Schema-constrained LLM calls behind one interface. Spec strings: provider:model."""

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx


class LLM(Protocol):
    name: str

    def generate(self, system: str, prompt: str, schema: dict) -> dict: ...


def strict_schema(schema: dict) -> dict:
    """Every object closed and every property required (nullable instead of optional), as OpenAI and Bedrock need."""

    def walk(node):
        if isinstance(node, dict):
            node = {k: walk(v) for k, v in node.items() if k not in ("default", "title")}
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"])
            return node
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(schema)


@dataclass
class Ollama:
    model: str
    url: str = "http://localhost:11434"
    num_ctx: int = 16384
    num_predict: int | None = None
    temperature: float = 0

    @property
    def name(self) -> str:
        return f"ollama:{self.model}"

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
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
        try:
            return json.loads(payload["message"]["content"])
        except json.JSONDecodeError as error:
            if payload.get("done_reason") == "length":
                raise ValueError(f"{self.name} reached its generation limit before returning JSON") from error
            raise


@dataclass
class ClaudeCli:
    model: str

    @property
    def name(self) -> str:
        return f"claude:{self.model}"

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        with tempfile.TemporaryDirectory() as cwd:
            result = subprocess.run(
                [
                    "claude",
                    "-p",
                    "--model",
                    self.model,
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
                timeout=1200,
            )
        payload = json.loads(result.stdout)
        if payload.get("is_error") or "structured_output" not in payload:
            raise RuntimeError(f"claude CLI failed: {payload.get('result') or result.stderr[-500:]}")
        return payload["structured_output"]


@dataclass
class CodexCli:
    model: str

    @property
    def name(self) -> str:
        return f"codex:{self.model}"

    def generate(self, system: str, prompt: str, schema: dict) -> dict:
        with tempfile.TemporaryDirectory() as cwd:
            schema_file, out_file = Path(cwd, "schema.json"), Path(cwd, "out.json")
            schema_file.write_text(json.dumps(strict_schema(schema)))
            result = subprocess.run(
                [
                    "codex",
                    "exec",
                    "-m",
                    self.model,
                    "--skip-git-repo-check",
                    "--ephemeral",
                    "-s",
                    "read-only",
                    "--output-schema",
                    str(schema_file),
                    "-o",
                    str(out_file),
                    "-",
                ],
                input=f"{system}\n\n{prompt}",
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=1800,
            )
            if not out_file.exists():
                raise RuntimeError(f"codex failed: {result.stderr[-800:]}")
            return json.loads(out_file.read_text())


PROVIDERS = {"ollama": Ollama, "claude": ClaudeCli, "codex": CodexCli}


def connect(spec: str) -> LLM:
    provider, _, model = spec.partition(":")
    if provider not in PROVIDERS or not model:
        raise ValueError(f"model spec must be one of {sorted(PROVIDERS)} followed by :model, got {spec!r}")
    return PROVIDERS[provider](model)

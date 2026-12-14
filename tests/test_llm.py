def test_codex_turns_are_priced_at_the_api_list_price_with_cached_input_discounted():
    from oracle.llm import codex_usd

    usage = {"input_tokens": 205_415, "cached_input_tokens": 157_184, "output_tokens": 4_200}
    assert codex_usd("codex:gpt-5.6-terra@medium", usage) == 0.1783
    assert codex_usd("codex:gpt-5.6-terra", {"input_tokens": 300_000, "output_tokens": 1_000}) == 1.218
    assert codex_usd("codex:other", usage) is None


def test_the_anthropic_api_adapter_forces_a_schema_tool_and_prices_the_call(monkeypatch):
    from types import SimpleNamespace

    import anthropic
    import pytest

    from oracle.llm import AnthropicApi, GenerationLimitExceeded

    sent = {}

    def reply(stop_reason):
        block = SimpleNamespace(type="tool_use", input={"a": 1})
        return SimpleNamespace(
            content=[block], stop_reason=stop_reason, usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=0)
        )

    class Messages:
        stop = "tool_use"

        def create(self, **arguments):
            sent.update(arguments)
            return reply(self.stop)

    messages = Messages()
    monkeypatch.setattr(anthropic, "Anthropic", lambda: SimpleNamespace(messages=messages))
    schema = {"type": "object", "properties": {"a": {"type": "integer"}}}
    answer, cost = AnthropicApi("claude-haiku-5-5").run("system", "prompt", schema)
    assert answer == {"a": 1} and cost > 0
    assert sent["tool_choice"] == {"type": "tool", "name": "answer"} and sent["tools"][0]["input_schema"] == schema
    messages.stop = "max_tokens"
    with pytest.raises(GenerationLimitExceeded):
        AnthropicApi("claude-haiku-5-5").generate("system", "prompt", schema)


def test_a_document_whose_answer_hits_the_output_cap_becomes_a_read_error():
    from oracle.extract import VARIANTS, read_one
    from oracle.llm import GenerationLimitExceeded

    class Looping:
        name = "claude:claude-haiku-5-5"

        def generate(self, system, prompt, schema, effort=None):
            if "doc_type" in schema.get("properties", {}) and len(schema["properties"]) == 1:
                return {"doc_type": "cv"}
            raise GenerationLimitExceeded("claude:claude-haiku-5-5 reached its generation limit")

    read = read_one(Looping(), "cv.pdf", "TEXT", VARIANTS["v5"])
    assert read.document is None and "generation limit" in read.error

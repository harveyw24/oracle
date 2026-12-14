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


def test_ollama_uses_the_native_endpoint_with_its_context_size_and_output_cap(monkeypatch):
    import httpx
    import pytest

    from oracle.llm import GenerationLimitExceeded, Ollama

    sent = {}

    def post(url, json, timeout):
        sent.update(url=url, **json["options"])
        return httpx.Response(200, json={"message": {"content": '{"a": "' + "x" * 50}, "done_reason": "length"},
                              request=httpx.Request("POST", url))  # fmt: skip

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(GenerationLimitExceeded):
        Ollama("qwen3:8b", url="http://host:1").generate("system", "prompt", {"type": "object", "properties": {}})
    assert sent["url"] == "http://host:1/api/chat" and sent["num_predict"] == 8192 and sent["num_ctx"] == 16384


def test_the_ollama_probe_returns_none_when_no_server_answers():
    from oracle.llm import ollama_models

    assert ollama_models("http://127.0.0.1:1") is None


def test_corpus_authoring_screens_passages_with_any_connected_model_and_the_committed_corpus_is_complete():
    from oracle.synth.corpus import SECTIONS, passages, write_passage
    from oracle.synth.world import INDICATIONS

    class Writer:
        name = "claude:fake"

        def generate(self, system, prompt, schema, effort=None):
            return {"paragraphs": ["A clean paragraph.", "It was reviewed in March 2024.", "Another clean one."]}

    assert write_passage(Writer(), "asthma", "Background.") == ["A clean paragraph.", "Another clean one."]
    for code, _ in INDICATIONS:
        assert set(passages(code)) >= set(SECTIONS), code


def test_haiku_api_prices_match_the_published_list_with_the_long_prompt_tier():
    from oracle.llm import api_usd

    model = "claude-haiku-5-5"
    assert api_usd(model, 100_000, 0) == 0.01 and api_usd(model, 0, 1_000_000) == 0.5
    assert api_usd(model, 100_000, 0, cache_read=100_000) == 0.001
    assert api_usd(model, 100_000, 0, cache_write=100_000) == 0.0125
    assert api_usd(model, 200_000, 0) == 0.1 and api_usd(model, 200_000, 1_000_000) == 2.6

def test_codex_turns_are_priced_at_the_api_list_price_with_cached_input_discounted():
    from oracle.llm import codex_usd

    usage = {"input_tokens": 205_415, "cached_input_tokens": 157_184, "output_tokens": 4_200}
    assert codex_usd("codex:gpt-5.6-terra@medium", usage) == 0.1783
    assert codex_usd("codex:gpt-5.6-terra", {"input_tokens": 300_000, "output_tokens": 1_000}) == 1.218
    assert codex_usd("codex:other", usage) is None


def test_ollama_caps_its_output_so_a_looping_answer_fails_instead_of_holding_the_model(monkeypatch):
    import httpx
    import pytest

    from oracle.llm import GenerationLimitExceeded, Ollama

    sent = {}

    def post(url, json, timeout):
        sent.update(json["options"])
        return httpx.Response(200, json={"message": {"content": '{"a": "' + "x" * 50}, "done_reason": "length"},
                              request=httpx.Request("POST", url))  # fmt: skip

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(GenerationLimitExceeded):
        Ollama("qwen3:8b").generate("system", "prompt", {"type": "object", "properties": {}})
    assert sent["num_predict"] == 8192


def test_a_document_whose_answer_hits_the_output_cap_becomes_a_read_error():
    from oracle.extract import VARIANTS, read_one
    from oracle.llm import GenerationLimitExceeded

    class Looping:
        name = "ollama:qwen3:8b"

        def generate(self, system, prompt, schema, effort=None):
            if "doc_type" in schema.get("properties", {}) and len(schema["properties"]) == 1:
                return {"doc_type": "cv"}
            raise GenerationLimitExceeded("ollama:qwen3:8b reached its generation limit")

    read = read_one(Looping(), "cv.pdf", "TEXT", VARIANTS["v5"])
    assert read.document is None and "generation limit" in read.error

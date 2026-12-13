def test_codex_turns_are_priced_at_the_api_list_price_with_cached_input_discounted():
    from oracle.llm import codex_usd

    usage = {"input_tokens": 205_415, "cached_input_tokens": 157_184, "output_tokens": 4_200}
    assert codex_usd("codex:gpt-5.6-terra@medium", usage) == 0.1783
    assert codex_usd("codex:gpt-5.6-terra", {"input_tokens": 300_000, "output_tokens": 1_000}) == 1.218
    assert codex_usd("codex:other", usage) is None

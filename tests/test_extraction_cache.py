from oracle.calibrate import extraction_full_cost
from oracle.extract import Cached
from oracle.llm import ClaudeCli, Metered


class Priced(ClaudeCli):
    def __init__(self):
        super().__init__("priced")
        self.calls = 0

    def run(self, system, prompt, schema):
        self.calls += 1
        return {"answer": prompt}, 0.25


def test_a_cache_hit_still_counts_what_the_call_first_cost(tmp_path):
    first = Cached(Metered(Priced()), tmp_path)
    first.generate("s", "a", {})
    second_llm = Priced()
    second = Cached(Metered(second_llm), tmp_path)
    second.generate("s", "a", {})
    second.generate("s", "b", {})
    assert (first.full_usd, second.full_usd, second.llm.cost_usd, second_llm.calls) == (0.25, 0.5, 0.25, 1)


def test_an_unpriced_hit_is_counted_not_guessed(tmp_path):
    cached = Cached(Metered(Priced()), tmp_path)
    cached.generate("s", "a", {})
    next(tmp_path.glob("*.usd")).unlink()
    cached.generate("s", "a", {})
    assert (cached.full_usd, cached.unpriced_hits) == (0.25, 1)


def test_a_partly_cached_session_records_the_full_price_but_not_its_seconds(tmp_path):
    record = tmp_path / "r.json"
    assert extraction_full_cost(record, 0.02, 9.0, full=0.31) == {
        "extraction_full_usd": 0.31,
        "extraction_full_seconds": None,
    }
    assert extraction_full_cost(record, 0.31, 80.0, full=0.31) == {
        "extraction_full_usd": 0.31,
        "extraction_full_seconds": 80.0,
    }


def test_a_session_with_unpriced_hits_records_nothing(tmp_path):
    record = tmp_path / "r.json"
    assert extraction_full_cost(record, 0.02, 9.0) == {"extraction_full_usd": None, "extraction_full_seconds": None}
    assert not record.exists()

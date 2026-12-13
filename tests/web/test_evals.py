import json
from pathlib import Path

from oracle.web.evals import benchmark

DATA = Path(__file__).parents[2] / "data"
HOLDOUT = [f"h0{i}" for i in range(1, 7)]


def graded_run(root: Path, name: str, model: str, binders: list[str], score: float, cost: float) -> None:
    arm = root / name / model
    arm.mkdir(parents=True)
    (root / name / "manifest.json").write_text(json.dumps({"split": "holdout", "models": [model]}))
    head = {"score": score, "top_blocker_first": 0.5, "f1": 0.7, "false_positives": 6}
    (root / name / "summary.json").write_text(json.dumps({"models": {model: {"headline": head, "binders": binders}}}))
    for binder in binders:
        (arm / f"{binder}.session.json").write_text(json.dumps({"cost_usd": cost, "wall_seconds": 100}))


def test_runs_of_one_arm_average_into_one_point_and_retired_binders_are_left_out(tmp_path):
    graded_run(tmp_path, "a", "claude:claude-haiku-5-5", HOLDOUT, 0.5, 0.2)
    graded_run(tmp_path, "b", "claude:claude-haiku-5-5", HOLDOUT, 0.7, 0.4)
    graded_run(tmp_path, "old", "claude:claude-haiku-5-5", ["hard-03"], 0.9, 1.0)
    bench = benchmark(tmp_path, DATA, "holdout")
    assert (bench["binders"], bench["expected"], bench["dataset"]["name"]) == (6, 39, "v1")
    [arm] = bench["arms"]
    assert (arm["label"], len(arm["runs"]), arm["complete"]) == ("Haiku 5.5 (claude -p)", 2, True)
    assert arm["metrics"] == {
        "score": 0.6,
        "top_blocker_first": 0.5,
        "false_positives_per_binder": 1.0,
        "usd_per_binder": 0.3,
        "seconds_per_binder": 100.0,
    }
    assert bench["baseline"]["metrics"]["score"] == 0.6
    assert [v["name"] for v in bench["versions"]] == ["v1", "v2", "v3", "v3-pass", "v3.1"]

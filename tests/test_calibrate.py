from pathlib import Path

import pytest

from oracle.calibrate import check_judgment, decode_local_judgment, local_judge_schema, summarize, write_json


def test_calibration_distinguishes_severity_errors_and_missing_cases(tmp_path):
    out = tmp_path / "model"
    out.mkdir()
    write_json(
        out / "dev-04.session.json",
        {"findings": [{"severity": "blocker", "documents": []}], "cost_usd": 0, "wall_seconds": 5},
    )
    write_json(
        out / "dev-04.judge.json",
        {
            "expected": [{"index": 0, "prediction": None}, {"index": 1, "prediction": 0}],
            "unmatched": [],
        },
    )

    result = summarize(tmp_path, ["model"], [Path("data/dev/dev-04"), Path("data/dev/dev-05")])["model"]

    assert result["binders"] == ["dev-04"]
    assert result["missing_sessions"] == ["dev-05"]
    assert result["recall_by_class"][2] == {"found": 1, "expected": 1, "recall": 1.0}
    assert result["severity_correct_recall_by_class"][2] == {"found": 0, "expected": 1, "recall": 0.0}
    assert result["severity_confusion"] == {"2->1": 1}


def test_judge_must_account_for_each_prediction_once():
    judgment = {"expected": [], "unmatched": [{"prediction": 0}, {"prediction": 0}, {"prediction": 1}]}

    with pytest.raises(ValueError, match="unmatched prediction indices"):
        check_judgment(judgment, n_expected=0, n_predictions=2)


def test_local_judge_contract_allows_a_clean_binder():
    schema = local_judge_schema(n_expected=0, n_predictions=1)
    assert schema["properties"]["expected"]["properties"] == {}
    response = {"expected": {}, "predictions": {"0": {"label": "false_positive", "reason": "License is current"}}}
    judgment = check_judgment(decode_local_judgment(response), n_expected=0, n_predictions=1)
    assert judgment["expected"] == []
    assert judgment["unmatched"] == [{"prediction": 0, "label": "false_positive", "reason": "License is current"}]

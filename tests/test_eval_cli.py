import json
from pathlib import Path

from typer.testing import CliRunner

from oracle.cli import app
from oracle.synth.dataset import load_truth


def test_truth_replay_reports_duplicate_label_and_unreadable_case(tmp_path):
    truth = load_truth(Path("data/dev/dev-04"))
    truth.expected.append(truth.expected[0])
    case = tmp_path / "dev" / "dev-04"
    case.mkdir(parents=True)
    (case / "truth.json").write_text(truth.model_dump_json())
    (case.parent / "missing-truth").mkdir()

    result = CliRunner().invoke(app, ["eval", "--system", "oracle", "--data", str(tmp_path), "--json"])

    assert result.exit_code == 1
    report = json.loads(result.output)
    assert report["requested_binders"] == ["dev-04", "missing-truth"]
    assert report["completed_binders"] == ["dev-04"]
    assert report["missing"] == 1
    assert report["unexpected"] == 0
    assert report["binders"][0]["missing"] == [truth.expected[0].model_dump()]
    assert "truth.json" in report["errors"]["missing-truth"]

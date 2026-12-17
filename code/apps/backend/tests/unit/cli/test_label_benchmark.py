"""Label CLI, benchmark gate, and the synthetic mini set."""

import json
from pathlib import Path

import pytest
from tests.support import CODE_ROOT

from tft_automation.cli.benchmark_replay import main as bench_main
from tft_automation.cli.label_frames import main as label_main
from tft_automation.game_state_recognition.benchmark import gate_drop

pytestmark = pytest.mark.unit

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"
_BASELINE = CODE_ROOT / "benchmarks" / "baseline.json"


def test_label_cli_redacts_and_validates(tmp_path: Path) -> None:
    code = label_main(
        [
            "append",
            "--dataset",
            str(tmp_path),
            "--frame-id",
            "a",
            "--state",
            json.dumps({"phase": "PLANNING", "player_name": "Summoner"}),
            "--notes",
            "note",
        ]
    )
    assert code == 0
    text = (tmp_path / "labels.jsonl").read_text(encoding="utf-8")
    assert "Summoner" not in text
    assert '"player_name":"***"' in text or '"player_name": "***"' in text
    assert label_main(["validate", "--dataset", str(tmp_path)]) == 0
    (tmp_path / "labels.jsonl").write_text("{}\n", encoding="utf-8")
    assert label_main(["validate", "--dataset", str(tmp_path)]) == 1


def test_gate_rejects_a_one_point_drop() -> None:
    report = {"accuracy": {"stage_round": 0.90}}
    baseline = {"accuracy": {"stage_round": 0.92}}
    assert gate_drop(report, baseline, max_drop=0.01)
    assert gate_drop(report, {"accuracy": {"stage_round": 0.90}}, max_drop=0.01) == []


@pytest.mark.benchmark
def test_benchmark_cli_on_mini_dataset(tmp_path: Path) -> None:
    if not _DATASET.is_dir() or not _BASELINE.is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    code = bench_main(
        [
            "--dataset",
            str(_DATASET),
            "--split",
            "test",
            "--baseline",
            str(_BASELINE),
            "--output-dir",
            str(tmp_path),
            "--env",
            "test",
        ]
    )
    assert code == 0
    report = json.loads((tmp_path / "accuracy_report.json").read_text(encoding="utf-8"))
    assert report["nfr05_met"] is False
    assert report["dataset_kind"] == "synthetic"
    assert report["frames"] >= 20
    assert "NFR-05/B-03 gap" in report["gap_plan"]
    assert "500" in report["gap_plan"]
    assert "CoachingTFT" in report["gap_plan"]
    assert report["latency_ms_p95"] <= 250

"""I-03: replay frames become a schema-valid GameState matching labels within threshold."""

from pathlib import Path

import pytest
from tests.support import CODE_ROOT, load

from tft_automation.bootstrap.replay import bootstrap_replay, build_replay_runtime
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.game_state_recognition.benchmark import _confirm
from tft_automation.game_state_recognition.evaluator import compare_state
from tft_automation.game_state_recognition.labels import read_labels
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.shared.contracts.observation import Frame
from tft_automation.shared.enums import ExecutionMode, Mode, StateMachineMode
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.raster import load_image

pytestmark = pytest.mark.integration

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"


def test_i03_replay_frame_matches_schema() -> None:
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    loaded = load("test", overrides={"adapter.type": "replay"})
    catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
    recognizer = GameStateRecognizer(loaded.config, catalog, loaded.code_root, source=Mode.REPLAY)
    record = read_labels(_DATASET / "labels.jsonl")[0]
    image = _DATASET / f"{record.frame_id}.png"
    with load_image(image) as handle:
        width, height = handle.size
    need = max(1, int(loaded.config.recognition.confirm_frames))
    output = _confirm(
        recognizer,
        Frame(
            frame_id=record.frame_id,
            ts="2026-01-01T00:00:00+00:00",
            width=width,
            height=height,
            data_ref=str(image),
        ),
        need,
    )
    parsed = GameState.model_validate(output.state.model_dump())
    assert parsed.schema_version == 2
    assert parsed.source is Mode.REPLAY
    scores = compare_state(output.state, record.labeled_state)
    targets = loaded.config.quality.accuracy
    assert scores["phase"] >= float(targets.gold_hp_level)
    assert scores["gold_hp_level"] >= float(targets.gold_hp_level)


def test_replay_bootstrap_is_suggest_only(tmp_path: Path) -> None:
    boot = bootstrap_replay(
        "test",
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_DATASET),
        },
    )
    assert boot.wiring.executor is None
    assert boot.wiring.action_mode is ExecutionMode.SUGGEST_ONLY
    assert boot.wiring.state_machine_mode is StateMachineMode.OBSERVE
    runtime = build_replay_runtime(boot, results_dir=tmp_path)
    assert runtime.wiring.executor is None
    assert not hasattr(runtime.adapter, "execute")
    assert not hasattr(runtime.adapter, "start_match")
    assert runtime.manager.machine.mode is StateMachineMode.OBSERVE

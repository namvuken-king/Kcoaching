"""Replay adapter stays read-only and skips a bad clip (F-14)."""

import json
from pathlib import Path

import pytest
from tests.decision_factory import mini_catalog
from tests.support import load

from tft_automation.adapters.replay import ReplayAdapter
from tft_automation.shared.contracts.wiring import AdapterContext
from tft_automation.shared.enums import ErrorCode, Phase
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.labels import LabeledState, LabelRecord
from tft_automation.shared.raster import Raster

pytestmark = pytest.mark.unit


def _dataset(tmp_path: Path, *, interval: int = 0) -> Path:
    root = tmp_path / "replay"
    root.mkdir()
    Raster("L", (8, 8), 0).save(root / "bad.png")
    (root / "bad.png").write_bytes(b"not-a-png")
    Raster("L", (16, 16), 255).save(root / "mini_000.png")
    (root / "clip.mp4").write_bytes(b"")
    state = LabeledState(phase=Phase.PLANNING, stage="2-1", gold=4, hp=90, level=3)
    record = LabelRecord(frame_id="mini_000", labeled_state=state, notes="", split="test")
    (root / "labels.jsonl").write_text(record.model_dump_json() + "\n", encoding="utf-8")
    (root / "meta.json").write_text(json.dumps({"frame_interval_ms": interval}), encoding="utf-8")
    return root


def test_replay_has_no_execute_and_scales_speed(tmp_path: Path) -> None:
    delays: list[float] = []
    loaded = load(
        "test",
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_dataset(tmp_path, interval=1000)),
            "replay.speed": 2,
            "replay.playback": "frames",
        },
    )
    adapter = ReplayAdapter(loaded.config, loaded.code_root, sleeper=delays.append)
    assert "execute" not in dir(adapter)
    assert "start_match" not in dir(adapter)
    with pytest.raises(AttributeError):
        adapter.execute()  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        adapter.start_match(1)  # type: ignore[attr-defined]
    adapter.open(AdapterContext(session_id="s", config_hash="h"))
    observed = adapter.observe(None)
    assert delays == [0.5]
    assert observed.kind == "frame"
    assert "bad.png" in adapter.unreadable
    assert "clip.mp4" in adapter.unreadable
    adapter.close()


def test_labeled_playback_and_missing_dataset(tmp_path: Path) -> None:
    root = _dataset(tmp_path)
    loaded = load(
        "test",
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(root),
            "replay.playback": "labeled_state",
        },
    )
    adapter = ReplayAdapter(loaded.config, loaded.code_root, catalog=mini_catalog())
    adapter.open(AdapterContext(session_id="ses", config_hash="h"))
    observed = adapter.observe(None)
    assert observed.kind == "state"
    assert observed.state.gold == 4
    assert observed.state.phase is Phase.PLANNING
    missing = load(
        "test",
        overrides={"adapter.type": "replay", "replay.dataset_dir": str(tmp_path / "nope")},
    )
    broken = ReplayAdapter(missing.config, missing.code_root)
    with pytest.raises(TftError) as caught:
        broken.open(AdapterContext(session_id="s", config_hash="h"))
    assert caught.value.code is ErrorCode.DATASET_NOT_FOUND

"""Clip recorder stays off unless privacy.store_frames is set (V-22, OQ-17)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from tests.support import load

from tft_automation.clip_recorder import ClipRecorder
from tft_automation.shared.contracts.observation import Frame
from tft_automation.shared.raster import Raster

pytestmark = pytest.mark.unit


def _frame(path: Path) -> Frame:
    image = Raster("RGB", (200, 80), (255, 255, 255))
    image.save(path)
    return Frame(
        frame_id="f1",
        ts="2026-01-01T00:00:00+00:00",
        width=200,
        height=80,
        data_ref=str(path),
    )


def test_disabled_by_default_writes_nothing(tmp_path: Path) -> None:
    loaded = load("test")
    assert loaded.config.clip_recorder.enabled is False
    recorder = ClipRecorder(loaded.config.clip_recorder, loaded.config.privacy, code_root=tmp_path)
    recorder.write_frame(_frame(tmp_path / "src.png"))
    assert list(tmp_path.rglob("clip")) == []


def test_opt_in_masks_and_stops_at_disk_limit(tmp_path: Path) -> None:
    loaded = load("test", overrides={"clip_recorder.enabled": True, "privacy.store_frames": True})
    clip = loaded.config.clip_recorder.model_copy(update={"max_disk_mb": 1})
    privacy = loaded.config.privacy.model_copy(
        update={
            "store_frames": True,
            "mask_player_names": True,
            "recordings_dir": str(tmp_path / "rec"),
            "retention_days": 30,
        }
    )
    recorder = ClipRecorder(
        clip,
        privacy,
        code_root=tmp_path,
        name_box=(0, 0, 40, 20),
        normalized_height=80,
    )
    recorder.write_frame(_frame(tmp_path / "src.png"))
    saved = tmp_path / "rec" / "clip" / "f1.png"
    assert saved.is_file()
    pixel = Raster.open(saved).getpixel((1, 1))
    assert pixel == (0, 0, 0)
    (tmp_path / "rec" / "blob.bin").write_bytes(b"x" * (1024 * 1024))
    recorder.write_frame(_frame(tmp_path / "src2.png"))
    assert recorder.stopped_for_disk is True
    assert not (tmp_path / "rec" / "clip" / "f2.png").exists()


def test_retention_deletes_old_clips(tmp_path: Path) -> None:
    loaded = load("test")
    privacy = loaded.config.privacy.model_copy(
        update={"recordings_dir": str(tmp_path / "rec"), "retention_days": 7}
    )
    old = tmp_path / "rec" / "old"
    old.mkdir(parents=True)
    (old / "a.png").write_bytes(b"x")
    stamp = datetime(2020, 1, 1, tzinfo=UTC).timestamp()
    import os

    os.utime(old, (stamp, stamp))
    recorder = ClipRecorder(loaded.config.clip_recorder, privacy, code_root=tmp_path)
    removed = recorder.cleanup(datetime(2026, 6, 1, tzinfo=UTC))
    assert old in removed
    assert not old.exists()

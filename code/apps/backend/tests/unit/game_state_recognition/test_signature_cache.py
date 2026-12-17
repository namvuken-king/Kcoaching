"""P5 H1: adjacent-only signature skip; never reuse another frame's raw."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.support import CODE_ROOT, load

from tft_automation.data_catalog.loader import load_catalog
from tft_automation.game_state_recognition.labels import read_labels
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.game_state_recognition.signature import ThumbnailCache, frame_signature
from tft_automation.shared.contracts.observation import Frame
from tft_automation.shared.enums import Mode, Phase
from tft_automation.shared.raster import load_image

pytestmark = pytest.mark.unit

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"


def _frame(frame_id: str) -> Frame:
    image = _DATASET / f"{frame_id}.png"
    with load_image(image) as handle:
        width, height = handle.size
    return Frame(
        frame_id=frame_id,
        ts="2026-01-01T00:00:00+00:00",
        width=width,
        height=height,
        data_ref=str(image),
    )


def test_thumbnail_cache_seen_is_adjacent_only() -> None:
    cache = ThumbnailCache(enabled=True)
    cache.remember("aaa")
    cache.remember("bbb")
    assert not cache.seen("aaa"), "non-adjacent prior signature must not skip (H1)"
    assert cache.seen("bbb")
    assert not cache.seen("ccc")


def test_skip_reuses_same_signature_raw_not_previous_frame(tmp_path: Path) -> None:
    """RED if skip returns _last_raw from a different (non-adjacent) signature (H1)."""
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    del tmp_path
    loaded = load("test", overrides={"adapter.type": "replay"})
    catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
    recognizer = GameStateRecognizer(loaded.config, catalog, loaded.code_root, source=Mode.REPLAY)
    labels = read_labels(_DATASET / "labels.jsonl")
    loading = next(row for row in labels if row.labeled_state.phase is Phase.LOADING)
    planning = next(row for row in labels if row.labeled_state.phase is Phase.PLANNING)
    assert loading.frame_id != planning.frame_id

    first = recognizer.recognize(_frame(loading.frame_id), None, None)
    for _ in range(max(1, int(loaded.config.recognition.confirm_frames) - 1)):
        first = recognizer.recognize(_frame(loading.frame_id), first.state, None)
    assert first.state.phase is Phase.LOADING

    second = recognizer.recognize(_frame(planning.frame_id), first.state, None)
    assert second.stats.skipped is False
    for _ in range(max(1, int(loaded.config.recognition.confirm_frames) - 1)):
        second = recognizer.recognize(_frame(planning.frame_id), second.state, None)
    assert second.state.phase is Phase.PLANNING


def test_skip_path_increments_tick() -> None:
    """RED if skip returns without advancing GameState.tick (P5 L7)."""
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    loaded = load("test", overrides={"adapter.type": "replay"})
    catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
    recognizer = GameStateRecognizer(loaded.config, catalog, loaded.code_root, source=Mode.REPLAY)
    labels = read_labels(_DATASET / "labels.jsonl")
    row = labels[0]
    frame = _frame(row.frame_id)
    first = recognizer.recognize(frame, None, None)
    skipped = recognizer.recognize(frame, first.state, None)
    assert skipped.stats.skipped is True
    assert skipped.state.tick == first.state.tick + 1


def test_frame_signature_stable_for_identical_pixels() -> None:
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    from tft_automation.game_state_recognition.pixels import load_frame_pixels

    frame = _frame(read_labels(_DATASET / "labels.jsonl")[0].frame_id)
    pixels = load_frame_pixels(frame)
    assert pixels is not None
    assert frame_signature(pixels) == frame_signature(pixels)

"""Edges that the painted 1080p frame does not hit, plus the mini-set writer."""

from pathlib import Path

import pytest
from tests.decision_factory import mini_catalog
from tests.support import CODE_ROOT, load

from tft_automation.game_state_recognition.assemble import assemble_state
from tft_automation.game_state_recognition.layout import load_layout
from tft_automation.game_state_recognition.mini_dataset import write_mini_dataset
from tft_automation.game_state_recognition.ncc import clamp01, normalized_cross_correlation
from tft_automation.game_state_recognition.pixels import crop_box, load_frame_pixels, resize_nearest
from tft_automation.game_state_recognition.templates import load_templates, sync_templates
from tft_automation.game_state_recognition.worker import InferenceWorker
from tft_automation.shared.contracts.observation import Frame
from tft_automation.shared.enums import Mode, Phase
from tft_automation.shared.models.readings import FieldReading
from tft_automation.shared.raster import Raster

pytestmark = pytest.mark.unit


def _strong(value: object) -> FieldReading:
    return FieldReading(value=value, confidence=1, margin=1, weak=False)


def test_assemble_covers_board_cells_and_bad_numbers() -> None:
    readings = {
        "phase": _strong("NOPE"),
        "gold": _strong(4),
        "hp": _strong("no"),
        "level": _strong(True),
        "stage": FieldReading(value="2-1", confidence=1, margin=1, weak=True),
        "shop_0": _strong("missing_champ"),
        "bench_x": _strong("c_bramble"),
        "item_0": _strong(""),
        "board_": _strong("c_bramble"),
        "board_Z9": _strong("c_bramble"),
        "board_A8": _strong("c_bramble"),
    }
    for row in ("A", "B", "C", "D"):
        for col in range(1, 8):
            readings[f"board_{row}{col}"] = _strong("c_bramble")
    state = assemble_state(
        readings,
        catalog=mini_catalog(),
        source=Mode.REPLAY,
        session_id="s",
        match_id="m",
        tick=0,
        ts="2026-01-01T00:00:00+00:00",
        frame_id="edge",
        spectating=False,
        started_mid_match=False,
        derived_fields=(),
    )
    assert state.phase is Phase.UNKNOWN
    assert state.gold == 4
    assert state.hp is None
    assert state.level is None
    assert len(state.board) == 28
    assert state.shop[0] is not None and state.shop[0].cost == 0


def test_mini_dataset_writes_confirm_repeats(tmp_path: Path) -> None:
    loaded = load("test")
    repeats = int(loaded.config.recognition.confirm_frames)
    layout = load_layout(CODE_ROOT / loaded.config.recognition.layout_profile)
    templates_dir = tmp_path / "templates"
    sync_templates(mini_catalog(), templates_dir, layout)
    dest = write_mini_dataset(
        tmp_path / "set",
        layout,
        load_templates(templates_dir),
        confirm_repeats=repeats,
    )
    frames = list(dest.glob("mini_*.png"))
    assert len(frames) == 40 * repeats
    assert (dest / "labels.jsonl").is_file()
    meta = (dest / "meta.json").read_text(encoding="utf-8")
    assert "synthetic" in meta
    assert f'"confirm_repeats": {repeats}' in meta


def test_worker_without_onnxruntime_stays_unused(tmp_path: Path) -> None:
    loaded = load("test")
    (tmp_path / "stub.onnx").write_bytes(b"not-a-model")
    worker = InferenceWorker(loaded.config.recognition.inference, tmp_path)
    assert worker.unused is True
    assert worker.cpu_fallback is True
    assert worker.infer({"frame_id": "x"}) == {}


def test_pixels_and_ncc_reject_empty_inputs(tmp_path: Path) -> None:
    missing = Frame(frame_id="a", ts="2026-01-01T00:00:00+00:00", width=1, height=1, data_ref=None)
    assert load_frame_pixels(missing) is None
    gone = missing.model_copy(update={"data_ref": str(tmp_path / "nope.png")})
    assert load_frame_pixels(gone) is None
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"not-a-png")
    broken = missing.model_copy(update={"data_ref": str(bad)})
    assert load_frame_pixels(broken) is None
    assert resize_nearest(object(), 0, 4).width == 1
    assert crop_box(object(), (0, 0, 1, 1)).width == 1
    assert clamp01(2) == 1 and clamp01(-1) == 0
    left = Raster("L", (2, 2), 0)
    right = Raster("L", (1, 1), 0)
    assert normalized_cross_correlation(left, right) == 0
    assert normalized_cross_correlation([[0, 0], [0, 0]], [[1, 1], [1, 1]]) == 0


@pytest.mark.parametrize("backend", ("numpy", "pure"))
def test_ncc_identical_vectors_score_one(backend: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both numpy and pure-Python NCC paths must agree (float noise → approx).

    CI Linux runs both. Local WDAC may skip the numpy case if the DLL is blocked.
    """
    import tft_automation.game_state_recognition.ncc as ncc_mod

    if backend == "numpy":
        try:
            import numpy as np

            np.asarray([1.0, 2.0, 3.0], dtype=np.float64)
        except ImportError as exc:
            pytest.skip(f"numpy C extension unavailable: {exc}")
        monkeypatch.setattr(ncc_mod, "_NUMPY", np)
    else:
        monkeypatch.setattr(ncc_mod, "_NUMPY", None)

    score = ncc_mod.normalized_cross_correlation([1, 2, 3], [1, 2, 3])
    assert score == pytest.approx(1.0)

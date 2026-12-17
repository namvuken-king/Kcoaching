"""Readers, smoother, scan plan, contract, and worker."""

import json
from pathlib import Path

import pytest
from tests.decision_factory import context, mini_catalog
from tests.support import CODE_ROOT, load
from tests.unit.game_state_recognition.paint_support import confirm as _confirm
from tests.unit.game_state_recognition.paint_support import frame as _frame
from tests.unit.game_state_recognition.paint_support import stack as _stack
from tests.unit.game_state_recognition.paint_support import values as _values

from tft_automation.augment_selection import AugmentSelection
from tft_automation.game_state_recognition.contract import ModelContractChecker
from tft_automation.game_state_recognition.layout import load_anchors
from tft_automation.game_state_recognition.match import apply_threshold
from tft_automation.game_state_recognition.paint import render_frame
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.game_state_recognition.scan import ScanScheduler
from tft_automation.game_state_recognition.smoother import StateSmoother
from tft_automation.game_state_recognition.stage_infer import infer_stage
from tft_automation.game_state_recognition.worker import InferenceWorker
from tft_automation.shared.contracts.observation import Frame, ScanPlan
from tft_automation.shared.enums import ActionType, ErrorCode, Phase
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.readings import FieldReading

pytestmark = pytest.mark.unit


def test_painted_frame_reads_fields(tmp_path: Path) -> None:
    recognizer, bits = _stack(tmp_path)
    layout = bits["layout"]
    from tft_automation.game_state_recognition.templates import load_templates

    templates = load_templates(bits["templates"])  # type: ignore[arg-type]
    image = render_frame(layout, templates, _values())  # type: ignore[arg-type]
    output = _confirm(recognizer, _frame(tmp_path / "ok.png", image))
    state = output.state  # type: ignore[attr-defined]
    assert state.gold == 30
    assert state.hp == 88
    assert state.level == 5
    assert state.stage is not None and state.stage.label == "2-1"
    assert state.phase is Phase.PLANNING
    assert state.shop[0] is not None and state.shop[0].champion_id == "c_bramble"
    assert state.board[0].champion_id == "c_nova"
    assert state.offered_augments[0].augment_id == "aug_gold"
    assert state.items[0].item_id == "i_tear"
    assert state.spectating is False
    # Last confirm pass may be signature-skipped while still advancing smoother.


def test_empty_and_noise_are_weak(tmp_path: Path) -> None:
    from tft_automation.shared.raster import Raster

    recognizer, _bits = _stack(tmp_path)
    blank = Raster("L", (1920, 1080), 0)
    empty = recognizer.recognize(_frame(tmp_path / "blank.png", blank), None, None)
    assert empty.state.gold is None
    assert empty.state.phase is Phase.UNKNOWN
    assert all(reading.weak for reading in empty.state.readings.values())
    noise = Raster("L", (1920, 1080), 0)
    noise.fill_noise(0)
    noisy = recognizer.recognize(_frame(tmp_path / "noise.png", noise), None, None)
    assert noisy.state.gold is None
    assert noisy.state.readings["gold"].weak is True


def test_old_season_template_is_weak(tmp_path: Path) -> None:
    recognizer, bits = _stack(tmp_path)
    from tft_automation.game_state_recognition.templates import load_templates

    templates = load_templates(bits["templates"])  # type: ignore[arg-type]
    values = _values()
    values["shop_0"] = "old_champ_z"
    image = render_frame(bits["layout"], templates, values)  # type: ignore[arg-type]
    output = recognizer.recognize(_frame(tmp_path / "old.png", image), None, None)
    assert output.state.shop[0] is None
    assert output.state.readings["shop_0"].weak is True
    assert any(item.code == EventType.UNKNOWN_CATALOG_KEY.value for item in output.warnings)


def test_duplicate_frame_skips(tmp_path: Path) -> None:
    recognizer, bits = _stack(tmp_path)
    from tft_automation.game_state_recognition.templates import load_templates

    templates = load_templates(bits["templates"])  # type: ignore[arg-type]
    image = render_frame(bits["layout"], templates, _values())  # type: ignore[arg-type]
    frame = _frame(tmp_path / "same.png", image)
    first = _confirm(recognizer, frame)
    second = recognizer.recognize(frame, first.state, None)  # type: ignore[attr-defined]
    assert second.stats.skipped is True
    assert second.state.gold == first.state.gold  # type: ignore[attr-defined]
    assert second.state.tick == first.state.tick + 1  # type: ignore[attr-defined]


def test_scaled_frame_still_matches(tmp_path: Path) -> None:
    recognizer, bits = _stack(tmp_path)
    from tft_automation.game_state_recognition.templates import load_templates

    templates = load_templates(bits["templates"])  # type: ignore[arg-type]
    image = render_frame(bits["layout"], templates, _values(), width=3840, height=2160)  # type: ignore[arg-type]
    output = _confirm(recognizer, _frame(tmp_path / "big.png", image))
    assert output.state.gold == 30  # type: ignore[attr-defined]
    assert output.state.phase is Phase.PLANNING  # type: ignore[attr-defined]


def test_missing_pixels_are_weak(tmp_path: Path) -> None:
    recognizer, _bits = _stack(tmp_path)
    frame = Frame(
        frame_id="gone",
        ts="2026-01-01T00:00:00+00:00",
        width=10,
        height=10,
        data_ref=None,
    )
    output = recognizer.recognize(frame, None, None)
    assert output.state.gold is None
    assert output.state.phase is Phase.UNKNOWN


def test_low_margin_and_reject_are_weak() -> None:
    low = apply_threshold(
        "c_bramble",
        0.99,
        "c_moss",
        0.01,
        min_confidence=0.85,
        min_margin=0.15,
        empty_id="empty",
        reject_ids=frozenset(),
    )
    assert low.weak is True and low.value is None
    rejected = apply_threshold(
        "old_champ_z",
        0.99,
        "c_moss",
        0.5,
        min_confidence=0.85,
        min_margin=0.15,
        empty_id="empty",
        reject_ids=frozenset({"old_champ_z"}),
    )
    assert rejected.weak is True
    empty = apply_threshold(
        "empty",
        0.99,
        "c_moss",
        0.4,
        min_confidence=0.85,
        min_margin=0.15,
        empty_id="empty",
        reject_ids=frozenset(),
    )
    assert empty.weak is False and empty.value is None


def test_smoother_holds_until_confirmed_and_ignores_weak() -> None:
    smoother = StateSmoother(2, 2)
    # First strong value still needs confirm_frames agreements (GAMEPLAY §3).
    first = smoother.apply({"gold": FieldReading(value="10", confidence=1, margin=1, weak=False)})
    assert first["gold"].value == "10" and first["gold"].weak is True
    second = smoother.apply({"gold": FieldReading(value="10", confidence=1, margin=1, weak=False)})
    assert second["gold"].value == "10" and second["gold"].weak is False
    strong = FieldReading(value="11", confidence=1, margin=1, weak=False)
    changed = smoother.apply({"gold": strong})
    assert changed["gold"].value == "10" and changed["gold"].weak is True
    confirmed = smoother.apply({"gold": strong})
    assert confirmed["gold"].value == "11" and confirmed["gold"].weak is False
    held = smoother.apply({"gold": FieldReading(value=None, confidence=0.1, margin=0, weak=True)})
    assert held["gold"].weak is True and held["gold"].value == "11"


def test_stage_fallback_spectating_and_mid_match() -> None:
    readings = {
        "stage": FieldReading(value=None, confidence=0.1, margin=0, weak=True),
        "level": FieldReading(value="6", confidence=1, margin=1, weak=False),
        "spectating": FieldReading(value="flag_on", confidence=1, margin=1, weak=False),
    }
    updated, derived, spectating, started = infer_stage(
        readings,
        {"6": "3-1"},
        allow_derived=True,
        prev=None,
    )
    assert derived == ("stage",)
    assert updated["stage"].value == "3-1" and updated["stage"].derived is True
    assert spectating is True
    assert started is True
    blocked, derived_off, _spec, _mid = infer_stage(
        readings,
        {"6": "3-1"},
        allow_derived=False,
        prev=None,
    )
    assert derived_off == ()
    assert blocked["stage"].weak is True


def test_scan_plan_follows_phase_and_drops_core_outside_augment_rounds() -> None:
    loaded = load("test")
    scheduler = ScanScheduler(loaded.config.recognition, mini_catalog().round_schedule())
    planning = scheduler.plan(Phase.PLANNING, "2-2")
    assert "augment" not in planning.detectors
    assert "shop" in planning.detectors
    core = scheduler.plan(Phase.AUGMENT_SELECT, "2-1")
    assert "augment" in core.detectors
    outside = scheduler.plan(Phase.AUGMENT_SELECT, "2-2")
    assert "augment" not in outside.detectors
    carousel = scheduler.plan(Phase.CAROUSEL, "1-4")
    assert "carousel" in carousel.detectors
    choice = scheduler.plan(Phase.PLANNING, "1-3")
    assert "item_choice" in choice.detectors
    for _ in range(loaded.config.recognition.perf.auto_low_samples):
        changed = scheduler.note_latency(loaded.config.recognition.perf.auto_low_median_ms + 50)
    assert changed == "low"
    low = scheduler.plan(Phase.PLANNING, "2-2")
    assert "board" not in low.detectors
    assert scheduler.note_idle(loaded.config.recognition.perf.idle_release_seconds) == "normal"


def test_contract_mismatch_is_fatal(tmp_path: Path) -> None:
    catalog = mini_catalog()
    good = tmp_path / "ok"
    good.mkdir()
    (good / "model_contract.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "tft_set": catalog.tft_set,
                "box_channels": 4,
                "output_channels": 5,
                "classes": ["c_bramble"],
            }
        ),
        encoding="utf-8",
    )
    ModelContractChecker(good, catalog)
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "model_contract.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "tft_set": catalog.tft_set,
                "box_channels": 4,
                "output_channels": 4,
                "classes": ["not_in_set"],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(TftError) as caught:
        ModelContractChecker(bad, catalog)
    assert caught.value.code is ErrorCode.MODEL_CONTRACT_MISMATCH
    assert caught.value.error_class.value == "FATAL"


def test_worker_unused_restart_and_timeout(tmp_path: Path) -> None:
    import threading

    loaded = load("test")
    idle = InferenceWorker(loaded.config.recognition.inference, tmp_path)
    assert idle.unused is True
    assert idle.infer({}) == {}

    def crash(_payload: object) -> dict[str, object]:
        raise RuntimeError("boom")

    tight = loaded.config.recognition.inference.model_copy(
        update={"max_restarts": 0, "timeout_ms": 50}
    )
    worker = InferenceWorker(tight, tmp_path, runner=crash)
    with pytest.raises(TftError) as crashed:
        worker.infer({})
    assert crashed.value.code is ErrorCode.INFERENCE_WORKER_CRASHED
    assert worker.cpu_fallback is True

    gate = threading.Event()

    def hang(_payload: object) -> dict[str, object]:
        gate.wait(2)
        return {}

    slow = InferenceWorker(tight, tmp_path, runner=hang)
    with pytest.raises(TftError) as timed:
        slow.infer({})
    assert timed.value.code is ErrorCode.INFERENCE_TIMEOUT
    gate.set()


def test_anchor_offset_breaks_a_match_until_cleared(tmp_path: Path) -> None:
    recognizer, bits = _stack(tmp_path)
    from tft_automation.game_state_recognition.templates import load_templates

    templates = load_templates(bits["templates"])  # type: ignore[arg-type]
    image = render_frame(bits["layout"], templates, _values())  # type: ignore[arg-type]
    frame = _frame(tmp_path / "anchor.png", image)
    assert _confirm(recognizer, frame).state.gold == 30  # type: ignore[attr-defined]
    anchor = tmp_path / "anchors" / "1920x1080_en_US.json"
    anchor.parent.mkdir(parents=True, exist_ok=True)
    anchor.write_text(json.dumps({"regions": {"gold": {"dx": 80, "dy": 0}}}), encoding="utf-8")
    shifted = GameStateRecognizer(
        bits["loaded"].config,  # type: ignore[attr-defined]
        bits["catalog"],  # type: ignore[arg-type]
        CODE_ROOT,
        session_id="s",
        match_id="m",
    )
    assert load_anchors(anchor)["gold"] == (80.0, 0.0)
    assert _confirm(shifted, frame).state.gold is None  # type: ignore[attr-defined]


def test_unreadable_augment_is_noop(tmp_path: Path) -> None:
    recognizer, bits = _stack(tmp_path)
    from tft_automation.game_state_recognition.templates import load_templates

    templates = load_templates(bits["templates"])  # type: ignore[arg-type]
    values = _values()
    values["augment_0"] = None
    values["augment_1"] = None
    values["augment_2"] = None
    image = render_frame(bits["layout"], templates, values)  # type: ignore[arg-type]
    plan = ScanPlan(
        phase=Phase.AUGMENT_SELECT,
        regions=("augment_0", "augment_1", "augment_2", "phase"),
        detectors=("augment", "phase"),
        next_due_ms=100,
    )
    output = recognizer.recognize(_frame(tmp_path / "weak.png", image), None, plan)
    assert output.state.offered_augments[0].augment_id is None
    result = AugmentSelection().decide(output.state, context(output.state))
    assert result.intents[0].params.type is ActionType.NOOP
    assert result.intents[0].params.reason_code == "AUGMENT_UNREADABLE"


def test_learn_writes_default_anchors(tmp_path: Path) -> None:
    recognizer, _bits = _stack(tmp_path, learn=True)
    path = tmp_path / "anchors" / "1920x1080_en_US.json"
    assert path.is_file()
    assert "augment_0" in load_anchors(path)
    assert recognizer.layout.anchors["augment_0"] == (0.0, 0.0)

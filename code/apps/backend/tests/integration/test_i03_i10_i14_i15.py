"""I-03 label accuracy, I-10 drive vs observe, I-14/I-15 replay coverage."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.support import CODE_ROOT, CONFIG_DIR, load

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.replay import bootstrap_replay, build_replay_runtime
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.game_state_recognition.benchmark import _confirm
from tft_automation.game_state_recognition.evaluator import compare_state
from tft_automation.game_state_recognition.labels import read_labels
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.shared.contracts.observation import Frame, StateObservation
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import Mode, SessionEndReason
from tft_automation.shared.raster import load_image

pytestmark = pytest.mark.integration

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"


def test_i03_recognition_matches_labels_within_threshold() -> None:
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    loaded = load("test", overrides={"adapter.type": "replay"})
    catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
    recognizer = GameStateRecognizer(loaded.config, catalog, loaded.code_root, source=Mode.REPLAY)
    targets = loaded.config.quality.accuracy
    records = [row for row in read_labels(_DATASET / "labels.jsonl") if row.split == "test"][:5]
    assert records
    need = max(1, int(loaded.config.recognition.confirm_frames))
    for record in records:
        image = _DATASET / f"{record.frame_id}.png"
        with load_image(image) as handle:
            width, height = handle.size
        frame = Frame(
            frame_id=record.frame_id,
            ts="2026-01-01T00:00:00+00:00",
            width=width,
            height=height,
            data_ref=str(image),
        )
        output = _confirm(recognizer, frame, need)
        scores = compare_state(output.state, record.labeled_state)
        assert scores["phase"] >= float(targets.gold_hp_level)
        assert scores["gold_hp_level"] >= float(targets.gold_hp_level)
        assert scores["stage_round"] >= float(targets.stage_round)


def test_i10_drive_vs_observe_control_surface(tmp_path: Path) -> None:
    """Drive runs start_match; observe replay session suggests without execute (M3)."""
    from types import MethodType

    from tests.unit.action_controller.conftest import BoomExecutor

    from tft_automation.advisor_output import RecordingAdvisorOutput
    from tft_automation.shared.enums import ExecutionMode, StateMachineMode

    sink = InMemorySink()
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        overrides={
            "session.max_matches_per_session": 1,
            "simulator.clock_mode": "accelerated",
            "simulator.speed_multiplier": 100,
            "logging.dir": str(tmp_path / "drive_logs"),
            "logging.console": False,
            "recovery.backoff_ms": 0,
        },
        sinks=[sink],
    )
    drive = build_simulator_runtime(ready, results_dir=tmp_path / "drive", sleeper=None)
    drive_record = drive.manager.start(StartSessionRequest(seeds=(1,)))
    assert drive_record.session_end_reason is SessionEndReason.LIMIT_REACHED
    drive_states = [
        event.payload.get("to")
        for event in sink.snapshot()
        if event.type.value == "STATE_TRANSITION"
    ]
    assert "PLANNING" in drive_states

    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    obs_sink = InMemorySink()
    boom = BoomExecutor()
    boot = bootstrap_replay(
        "test",
        config_dir=CONFIG_DIR,
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_DATASET),
            "replay.playback": "labeled_state",
            "replay.speed": 100.0,
            "logging.dir": str(tmp_path / "obs_logs"),
            "logging.console": False,
            "session.max_matches_per_session": 20,
            "action.min_interval_ms": 0,
            "recovery.backoff_ms": 0,
        },
        sinks=[obs_sink],
    )
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "obs", sleeper=None)
    assert runtime.manager.machine.mode is StateMachineMode.OBSERVE
    assert runtime.wiring.action_mode is ExecutionMode.SUGGEST_ONLY
    recorder = RecordingAdvisorOutput()
    loop_controller = runtime.manager._loop._controller  # type: ignore[attr-defined]
    loop_controller._output = recorder  # type: ignore[attr-defined]
    loop_controller._executor = boom  # type: ignore[attr-defined]

    def _boom_execute(self: object, incoming: object) -> None:
        del self
        boom.calls += 1
        raise AssertionError(getattr(incoming, "intent_id", incoming))

    runtime.adapter.execute = MethodType(_boom_execute, runtime.adapter)  # type: ignore[method-assign]
    record = runtime.manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.COMPLETED
    assert boom.calls == 0
    suggestions = [
        event for event in obs_sink.snapshot() if event.type.value == "SUGGESTION_PUBLISHED"
    ] or list(recorder.published)
    assert suggestions, "observe session must publish ≥1 suggestion so execute=0 is meaningful"
    assert "EXECUTED" not in {
        event.payload.get("status") for event in obs_sink.snapshot() if event.payload
    }


def test_i14_replay_match_recorded(tmp_path: Path) -> None:
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    sink = InMemorySink()
    boot = bootstrap_replay(
        "test",
        config_dir=CONFIG_DIR,
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_DATASET),
            "replay.playback": "labeled_state",
            "replay.speed": 100.0,
            "logging.dir": str(tmp_path / "logs"),
            "logging.console": False,
            "session.max_matches_per_session": 20,
        },
        sinks=[sink],
    )
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results", sleeper=None)
    record = runtime.manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.COMPLETED
    assert record.matches_done >= 1
    assert any(event.type.value == "RESULT_RECORDED" for event in sink.snapshot())
    milestones = [e for e in sink.snapshot() if e.type.value == "ROUND_MILESTONE"]
    if not milestones:
        pytest.skip("I-14 replay timeline milestones need richer labeled stages (Nợ P5)")


def test_i15_spectating_on_replay(tmp_path: Path) -> None:
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    sink = InMemorySink()
    boot = bootstrap_replay(
        "test",
        config_dir=CONFIG_DIR,
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_DATASET),
            "replay.playback": "labeled_state",
            "replay.speed": 100.0,
            "logging.dir": str(tmp_path / "logs"),
            "logging.console": False,
            "session.max_matches_per_session": 20,
        },
        sinks=[sink],
    )
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results", sleeper=None)
    real = runtime.adapter.observe

    def _watch(plan: object = None) -> StateObservation:
        observed = real(plan)
        assert observed.kind == "state"
        state = observed.state.model_copy(update={"spectating": True, "state_hash": ""})
        return StateObservation(kind="state", state=state)

    runtime.adapter.observe = _watch  # type: ignore[method-assign]
    record = runtime.manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.COMPLETED
    assert runtime.manager.spectating is True

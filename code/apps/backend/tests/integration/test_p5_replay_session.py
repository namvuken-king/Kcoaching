"""P5 session-level replay: both playbacks, I-04, tick-stale, F-22."""

from __future__ import annotations

from pathlib import Path
from types import MethodType

import pytest
from tests.support import CODE_ROOT, CONFIG_DIR
from tests.unit.action_controller.conftest import BoomExecutor, game, intent, shop

from tft_automation.advisor_output import RecordingAdvisorOutput
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.replay import bootstrap_replay, build_replay_runtime
from tft_automation.shared.contracts.observation import StateObservation
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import (
    ActionType,
    ErrorCode,
    ExecutionMode,
    Mode,
    Phase,
    SessionEndReason,
)
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.actions import BuyChampionParams
from tft_automation.shared.models.game_state import GameState

pytestmark = pytest.mark.integration

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"


def _boot(tmp_path: Path, *, playback: str, sinks: list[InMemorySink], **extra: object):
    overrides: dict[str, object] = {
        "adapter.type": "replay",
        "replay.dataset_dir": str(_DATASET),
        "replay.playback": playback,
        "replay.speed": 100.0,
        "logging.dir": str(tmp_path / "logs"),
        "logging.console": False,
        "session.max_matches_per_session": 20,
        "recovery.backoff_ms": 0,
        "timeouts.queue_seconds": 2,
        "timeouts.load_seconds": 2,
        **extra,
    }
    return bootstrap_replay(
        "test",
        config_dir=CONFIG_DIR,
        overrides=overrides,
        sinks=sinks,
    )


@pytest.mark.parametrize("playback", ["frames", "labeled_state"])
def test_replay_session_completes_without_error(tmp_path: Path, playback: str) -> None:
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    sink = InMemorySink()
    boom = BoomExecutor()
    boot = _boot(tmp_path, playback=playback, sinks=[sink])
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results", sleeper=None)
    assert runtime.wiring.executor is None
    assert runtime.wiring.action_mode is ExecutionMode.SUGGEST_ONLY

    def _boom_execute(self: object, incoming: object) -> None:
        del self
        boom.calls += 1
        raise AssertionError(getattr(incoming, "intent_id", incoming))

    runtime.adapter.execute = MethodType(_boom_execute, runtime.adapter)  # type: ignore[method-assign]
    loop_controller = runtime.manager._loop._controller  # type: ignore[attr-defined]
    loop_controller._executor = boom  # type: ignore[attr-defined]

    record = runtime.manager.start(StartSessionRequest())
    types = {event.type.value for event in sink.snapshot()}
    assert record.session_end_reason is SessionEndReason.COMPLETED
    assert ErrorCode.RECOVERY_EXHAUSTED.value not in {
        event.payload.get("error_code") for event in sink.snapshot()
    }
    assert EventType.RECOVERY_EXHAUSTED.value not in types
    assert boom.calls == 0
    if playback == "labeled_state":
        assert record.matches_done >= 1


def test_i04_session_replay_suggests_without_executor(tmp_path: Path) -> None:
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    sink = InMemorySink()
    boom = BoomExecutor()
    boot = _boot(
        tmp_path,
        playback="labeled_state",
        sinks=[sink],
        **{"action.min_interval_ms": 0},
    )
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results", sleeper=None)
    loop_controller = runtime.manager._loop._controller  # type: ignore[attr-defined]
    loop_controller._executor = boom  # type: ignore[attr-defined]
    recorder = RecordingAdvisorOutput()
    loop_controller._output = recorder  # type: ignore[attr-defined]

    def _boom_execute(self: object, incoming: object) -> None:
        del self
        boom.calls += 1
        raise AssertionError(getattr(incoming, "intent_id", incoming))

    runtime.adapter.execute = MethodType(_boom_execute, runtime.adapter)  # type: ignore[method-assign]
    record = runtime.manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.COMPLETED
    assert boom.calls == 0
    # Session path may yield no module intents on sparse labels; prove SUGGEST on the
    # same runtime controller + fail-on-call executor (I-04 / Nợ P4 L-d).
    state = game(shop=(shop(),), gold=30, source=Mode.REPLAY)
    batch = (
        intent(
            state,
            BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0),
            seq=0,
        ),
    )
    results = loop_controller.submit(batch, state)
    assert results and all(item.status == "SUGGESTED" for item in results)
    assert recorder.published
    assert boom.calls == 0


def test_tick_stale_on_replay_observe(tmp_path: Path) -> None:
    """Nợ P2: frozen GameState.tick trips STATE_STALE (red if _check_stale removed)."""
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    sink = InMemorySink()
    boot = _boot(
        tmp_path,
        playback="labeled_state",
        sinks=[sink],
        **{
            "monitoring.stale_state_seconds": 1,
            "recovery.max_attempts": 1,
            "recovery.backoff_ms": 0,
            "session.max_matches_per_session": 1,
            "action.max_consecutive_rejections": 10_000,
            "action.min_interval_ms": 0,
        },
    )
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results", sleeper=None)
    frozen = GameState(
        source=Mode.REPLAY,
        session_id="replay",
        match_id="freeze",
        tick=7,
        ts="2026-01-01T00:00:00+00:00",
        phase=Phase.PLANNING,
        gold=0,
        level=1,
        hp=100,
    )

    def _freeze(plan: object = None) -> StateObservation:
        del plan
        return StateObservation(kind="state", state=frozen)

    runtime.adapter.observe = _freeze  # type: ignore[method-assign]
    runtime.manager.start(StartSessionRequest())
    codes = {event.payload.get("error_code") for event in sink.snapshot()}
    assert ErrorCode.STATE_STALE.value in codes, "STATE_STALE missing — _check_stale broken?"


def test_f22_no_valid_state_watchdog(tmp_path: Path) -> None:
    if not (_DATASET / "labels.jsonl").is_file():
        pytest.skip("mini dataset is built by tools/build_mini_frames.py")
    sink = InMemorySink()
    boot = _boot(
        tmp_path,
        playback="labeled_state",
        sinks=[sink],
        **{
            "recognition.no_valid_state_seconds": 1,
            "recovery.max_attempts": 1,
            "recovery.backoff_ms": 0,
            "session.max_matches_per_session": 1,
        },
    )
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results", sleeper=None)
    unknown = GameState(
        source=Mode.REPLAY,
        session_id="s",
        match_id="m",
        tick=1,
        ts="2026-01-01T00:00:00+00:00",
        phase=Phase.UNKNOWN,
    )
    real_observe = runtime.adapter.observe

    def _bad(plan: object = None) -> StateObservation:
        real_observe(plan)
        return StateObservation(kind="state", state=unknown)

    runtime.adapter.observe = _bad  # type: ignore[method-assign]
    runtime.manager.start(StartSessionRequest())
    codes = {event.payload.get("error_code") for event in sink.snapshot()}
    types = {event.type.value for event in sink.snapshot()}
    assert ErrorCode.NO_VALID_STATE.value in codes
    assert EventType.NO_VALID_STATE.value in types or EventType.RECOVERY_STARTED.value in types

    sink_ok = InMemorySink()
    boot_ok = _boot(
        tmp_path / "ok",
        playback="labeled_state",
        sinks=[sink_ok],
        **{"recognition.no_valid_state_seconds": 1},
    )
    ok = build_replay_runtime(boot_ok, results_dir=tmp_path / "ok_results", sleeper=None)
    ok_record = ok.manager.start(StartSessionRequest())
    ok_codes = {event.payload.get("error_code") for event in sink_ok.snapshot()}
    assert ErrorCode.NO_VALID_STATE.value not in ok_codes
    assert ok_record.session_end_reason is SessionEndReason.COMPLETED

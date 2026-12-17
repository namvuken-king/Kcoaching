"""P5 session-level replay: both playbacks, I-04, tick-stale, F-22."""

from __future__ import annotations

import itertools
from pathlib import Path
from types import MethodType

import pytest
from tests.support import CODE_ROOT, CONFIG_DIR
from tests.unit.action_controller.conftest import BoomExecutor, game, intent, shop

from tft_automation.advisor_output import RecordingAdvisorOutput
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.replay import bootstrap_replay, build_replay_runtime
from tft_automation.game_state_recognition.labels import read_labels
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

# pytest-timeout (pyproject timeout=120, method=signal on Linux) fails hangs.
pytestmark = pytest.mark.integration

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"
_PLAY = frozenset(
    {
        Phase.PLANNING.value,
        Phase.COMBAT.value,
        Phase.CAROUSEL.value,
        Phase.AUGMENT_SELECT.value,
    }
)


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

    observed: list[tuple[str, Phase]] = []
    if playback == "frames":
        recognizer = runtime.manager._loop._recognizer  # type: ignore[attr-defined]
        assert recognizer is not None
        real_recognize = recognizer.recognize

        def _spy_recognize(frame: object, prev: object, plan: object) -> object:
            output = real_recognize(frame, prev, plan)
            frame_id = getattr(frame, "frame_id", "")
            observed.append((str(frame_id), output.state.phase))
            return output

        recognizer.recognize = _spy_recognize  # type: ignore[method-assign]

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
        return
    # M1 frames: must visit a play phase (H1 wrong-raw skip stuck at LOADING forever).
    visited = {
        event.payload.get("to")
        for event in sink.snapshot()
        if event.type is EventType.STATE_TRANSITION
    }
    assert visited & _PLAY, f"frames session never left loading path: {visited}"
    assert record.matches_done >= 1
    _assert_session_phase_rates(observed, boot.loaded.config)


def _assert_session_phase_rates(
    observed: list[tuple[str, Phase]],
    config: object,
) -> None:
    """Phase match from session recognizes; report all-frames + settled rates.

    First frame of each confirm_frames group is often UNKNOWN/weak by design
    (StateSmoother); settled = last frame of each group.
    """
    assert observed, "frames session produced no recognition samples"
    rows = read_labels(_DATASET / "labels.jsonl")
    labels = {row.frame_id: row.labeled_state.phase for row in rows}
    index_of = {row.frame_id: index for index, row in enumerate(rows)}
    repeats = max(1, int(config.recognition.confirm_frames))  # type: ignore[attr-defined]
    threshold = float(config.quality.accuracy.phase)  # type: ignore[attr-defined]
    samples = [(frame_id, phase) for frame_id, phase in observed if frame_id in labels]
    assert samples, "no labeled frame_ids observed"
    all_hits = 0
    settled_hits = 0
    settled_total = 0
    for frame_id, predicted in samples:
        truth = labels[frame_id]
        if predicted is truth:
            all_hits += 1
        label_index = index_of[frame_id]
        if (label_index % repeats) == (repeats - 1):
            settled_total += 1
            if predicted is truth:
                settled_hits += 1
    all_rate = all_hits / max(len(samples), 1)
    settled_rate = settled_hits / max(settled_total, 1)
    # Report both rates (all-frames is expected ~0.5 with confirm_frames=2).
    print(
        f"phase_match all_frames={all_rate:.4f} settled={settled_rate:.4f} "
        f"threshold={threshold} n={len(samples)} settled_n={settled_total}"
    )
    assert settled_rate >= threshold, (
        f"settled phase match {settled_rate:.3f} < {threshold} "
        f"(all_frames={all_rate:.3f}; H1 regression?)"
    )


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
            "recovery.max_attempts": 5,
            "recovery.backoff_ms": 0,
            "session.max_matches_per_session": 1,
        },
    )
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results", sleeper=None)
    budget = float(boot.loaded.config.recognition.no_valid_state_seconds)
    unknown = GameState(
        source=Mode.REPLAY,
        session_id="s",
        match_id="m",
        tick=1,
        ts="2026-01-01T00:00:00+00:00",
        phase=Phase.UNKNOWN,
    )
    real_observe = runtime.adapter.observe
    from tft_automation.shared.enums import SessionState

    _in_game = {
        SessionState.PLANNING,
        SessionState.AUGMENT_SELECT,
        SessionState.COMBAT,
        SessionState.CAROUSEL,
        SessionState.IN_GAME,
    }

    def _bad_in_game(plan: object = None) -> StateObservation:
        if runtime.manager.machine.state in _in_game:
            return StateObservation(kind="state", state=unknown)
        return real_observe(plan)

    runtime.adapter.observe = _bad_in_game  # type: ignore[method-assign]

    # Behaviour: consecutive NO_VALID_STATE fires must be ≥ budget apart (RED if reset removed).
    loop = runtime.manager._loop
    fire_virtual: list[float] = []
    real_emit = loop._emit  # type: ignore[attr-defined]

    def _spy_emit(
        event_type: object,
        payload: object = None,
        **kwargs: object,
    ) -> None:
        body = payload if isinstance(payload, dict) else {}
        is_novalid = event_type is EventType.NO_VALID_STATE or (
            event_type is EventType.ERROR_RAISED
            and body.get("error_code") == ErrorCode.NO_VALID_STATE.value
        )
        if is_novalid:
            fire_virtual.append(float(loop._virtual))  # type: ignore[attr-defined]
        real_emit(event_type, payload, **kwargs)  # type: ignore[misc]

    loop._emit = _spy_emit  # type: ignore[method-assign]

    runtime.manager.start(StartSessionRequest())
    events = sink.snapshot()
    codes = {event.payload.get("error_code") for event in events}
    types = {event.type.value for event in events}
    assert ErrorCode.NO_VALID_STATE.value in codes
    assert EventType.NO_VALID_STATE.value in types or EventType.RECOVERY_STARTED.value in types
    fired = [event for event in events if event.type is EventType.NO_VALID_STATE]
    assert fired, "expected NO_VALID_STATE events"
    for event in fired:
        seconds = float(event.payload.get("seconds") or 0)
        assert seconds + 1e-9 >= budget, f"fire elapsed {seconds} < budget {budget}"
    # ERROR_RAISED + NO_VALID_STATE both spy — keep unique virtual times only.
    unique_fires = []
    for moment in fire_virtual:
        if not unique_fires or abs(moment - unique_fires[-1]) > 1e-9:
            unique_fires.append(moment)
    assert len(unique_fires) >= 2, f"need >=2 F-22 fires to prove reset spacing; got {unique_fires}"
    for earlier, later in itertools.pairwise(unique_fires):
        gap = later - earlier
        assert gap + 1e-9 >= budget, (
            f"NO_VALID_STATE gap {gap:.3f}s < budget {budget}s — "
            "reset() after fire missing? (would re-fire every tick)"
        )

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


def test_f22_queueing_does_not_trip_watchdog(tmp_path: Path) -> None:
    """QUEUEING uses timeouts.queue_seconds — F-22 must not steal those ticks (M2)."""
    from tests.fakes.harness import manager_for

    from tft_automation.shared.enums import SessionState, StateMachineMode

    manager, _fake, sink = manager_for(
        tmp_path,
        mode=StateMachineMode.OBSERVE,
        overrides={
            "recognition.no_valid_state_seconds": 1,
            "simulator.tick_rate_hz": 10,
            "logging.dir": str(tmp_path / "logs"),
        },
    )
    manager.adopt_state(SessionState.QUEUEING, match_id="queue")
    loop = manager._loop
    loop._last_state = GameState(  # type: ignore[attr-defined]
        source=Mode.REPLAY,
        session_id="s",
        match_id="queue",
        tick=1,
        ts="2026-01-01T00:00:00+00:00",
        phase=Phase.UNKNOWN,
    )
    # Past F-22 budget while QUEUEING — must not raise NO_VALID_STATE.
    for _ in range(25):
        loop._advance()  # type: ignore[attr-defined]
    codes = {event.payload.get("error_code") for event in sink.snapshot()}
    assert ErrorCode.NO_VALID_STATE.value not in codes

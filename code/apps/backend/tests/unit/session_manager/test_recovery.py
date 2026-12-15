"""Failure injection F-01..F-04, F-07, F-08, F-11, and F-12."""

from pathlib import Path

import pytest
from tests.fakes.adapter import (
    FakeExecutableAdapter,
    capture_error,
    inconsistent_error,
    sample_result,
    timeout_error,
)
from tests.fakes.harness import event_types, manager_for

from tft_automation.action_controller.controller import ActionController
from tft_automation.advisor_output import NullAdvisorOutput
from tft_automation.config.schema_session import ActionConfig
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import (
    ErrorClass,
    ErrorCode,
    ExecutionMode,
    Phase,
    PolicyProfile,
    SessionEndReason,
    SessionState,
    SmEvent,
    StateMachineMode,
    StopSource,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.actions import ActionIntent, ActionResult
from tft_automation.shared.models.game_state import GameState

pytestmark = pytest.mark.unit


class _TimeoutController(ActionController):
    """Calls execute so an ADAPTER_TIMEOUT is a real executor failure (F-02)."""

    def __init__(self, adapter: FakeExecutableAdapter) -> None:
        super().__init__(**_bare(adapter))
        self._adapter = adapter

    def submit(
        self,
        intents: tuple[ActionIntent, ...],
        state: GameState,
    ) -> tuple[ActionResult, ...]:
        del intents, state
        self._adapter.execute(object())
        return ()


class _RejectController(ActionController):
    def __init__(self) -> None:
        super().__init__(**_bare(FakeExecutableAdapter()))

    def submit(
        self,
        intents: tuple[ActionIntent, ...],
        state: GameState,
    ) -> tuple[ActionResult, ...]:
        del intents, state
        return tuple(
            ActionResult(
                intent_id=f"r{index}",
                status="REJECTED",
                error_code=ErrorCode.INTENT_REJECTED_PRECONDITION,
            )
            for index in range(5)
        )


def _bare(adapter: FakeExecutableAdapter) -> dict[str, object]:
    return {
        "mode": ExecutionMode.EXECUTE,
        "executor": adapter,
        "output": NullAdvisorOutput(),
        "gate": SafetyGate(StopSignal()),
        "features": FeaturePolicy(PolicyProfile.STUDY_ONLY, frozenset()),
        "cfg": ActionConfig(
            max_intents_per_tick=3,
            min_interval_ms=0,
            max_consecutive_rejections=5,
            intent_ttl_ticks=5,
            conflict_resolution="priority",
        ),
    }


def _enter_planning(adapter: FakeExecutableAdapter) -> None:
    def on_tick(current: FakeExecutableAdapter) -> None:
        if current.ticks == 1:
            current.signals.append("MATCH_FOUND")
        elif current.ticks == 2:
            current.signals.append("MATCH_LOADED")
            current.phase = Phase.PLANNING

    adapter.on_tick = on_tick


def test_f01_capture_retries_do_not_change_state_or_count(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    fake.fail_observe = [capture_error(), capture_error()]
    fake.result = sample_result("m1", "s")

    def on_tick(current: FakeExecutableAdapter) -> None:
        if current.ticks == 1:
            current.signals.append("MATCH_FOUND")
        elif current.ticks == 2:
            current.signals.append("MATCH_LOADED")
            current.phase = Phase.GAME_OVER

    fake.on_tick = on_tick
    manager, _fake, sink = manager_for(
        tmp_path,
        overrides={"session.max_matches_per_session": 1},
        source=fake,
    )
    record = manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    assert "RECOVERY_STARTED" not in event_types(sink)
    _stored, matches = manager.repository.load_session(record.session_id)
    assert matches[0].recoveries_count == 0


def test_f02_execute_timeout_enters_recovery(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    fake.execute_error = timeout_error()
    _enter_planning(fake)
    controller = _TimeoutController(fake)
    manager, _fake, sink = manager_for(
        tmp_path,
        overrides={"recovery.transient_retries": 2, "recovery.max_attempts": 1},
        source=fake,
        controller=controller,
    )
    record = manager.start(StartSessionRequest())
    assert fake.executed > 2
    assert "RECOVERY_STARTED" in event_types(sink)
    assert record.session_end_reason is SessionEndReason.ERROR


def test_f03_rejections_enter_recovery(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    _enter_planning(fake)
    manager, _fake, sink = manager_for(
        tmp_path,
        overrides={"recovery.max_attempts": 1, "action.max_consecutive_rejections": 5},
        source=fake,
        controller=_RejectController(),
    )
    record = manager.start(StartSessionRequest())
    assert ErrorCode.STATE_INCONSISTENT.value in _codes(sink)
    assert "RECOVERY_STARTED" in event_types(sink)
    assert record.session_end_reason is SessionEndReason.ERROR


def test_f04_stale_state_enters_recovery(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    fake.freeze = True
    _enter_planning(fake)
    manager, _fake, sink = manager_for(
        tmp_path,
        overrides={
            "simulator.tick_rate_hz": 1,
            "monitoring.stale_state_seconds": 1,
            "recovery.max_attempts": 1,
        },
        source=fake,
    )
    record = manager.start(StartSessionRequest())
    assert ErrorCode.STATE_STALE.value in _codes(sink)
    assert record.session_end_reason is SessionEndReason.ERROR


def test_f07_illegal_event_recovers_in_drive_and_resyncs_in_observe(tmp_path: Path) -> None:
    drive, _fake, sink = manager_for(tmp_path)
    drive.adopt_state(SessionState.PLANNING, match_id="m-drive")
    drive.notify(SmEvent.SESSION_CLOSED)
    assert drive.machine.state is SessionState.RECOVERING
    assert ErrorCode.ILLEGAL_TRANSITION.value in _codes(sink)

    observe, _other, observe_sink = manager_for(tmp_path, mode=StateMachineMode.OBSERVE)
    observe.adopt_state(SessionState.PLANNING, match_id="m-observe")
    observe.notify(SmEvent.MATCH_FOUND)
    assert "OBSERVE_RESYNC" in event_types(observe_sink)
    assert observe.machine.state is SessionState.PLANNING


def test_f08_queue_timeout_retries_start_match(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    fake.result = sample_result("m-retry", "s")

    def on_start(current: FakeExecutableAdapter) -> None:
        if len(current.started) >= 2:
            current.signals.extend(("MATCH_FOUND", "MATCH_LOADED"))
            current.phase = Phase.GAME_OVER

    fake.on_start = on_start
    manager, _fake, _sink = manager_for(
        tmp_path,
        overrides={
            "session.max_matches_per_session": 1,
            "simulator.tick_rate_hz": 1,
            "timeouts.queue_seconds": 1,
            "timeouts.load_seconds": 30,
        },
        source=fake,
    )
    record = manager.start(StartSessionRequest())
    assert len(fake.started) >= 2
    assert ErrorCode.QUEUE_TIMEOUT.value in _codes(_sink)
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED


def test_f11_stop_during_recovery_cancels_retry(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    fake.fail_observe = [inconsistent_error()] * 20
    manager, _fake, sink = manager_for(tmp_path, source=fake)

    def on_notice(notice: dict[str, object]) -> None:
        if notice.get("type") == "RECOVERY_STARTED":
            manager.stop(StopSource.API, "f-11")

    manager.subscribe(on_notice)
    record = manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.STOPPED
    assert event_types(sink).count("RECOVERY_STARTED") == 1
    assert "RECOVERY_EXHAUSTED" not in event_types(sink)


def test_f12_recovery_exhaustion_ends_the_session(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    fake.fail_observe = [inconsistent_error()] * 20
    manager, _fake, sink = manager_for(
        tmp_path,
        overrides={"recovery.max_attempts": 1},
        source=fake,
    )
    record = manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.ERROR
    assert "RECOVERY_EXHAUSTED" in event_types(sink)
    assert record.error_info is not None
    assert record.error_info.code is ErrorCode.RECOVERY_EXHAUSTED


def test_recovery_wait_honors_stop_and_the_time_budget() -> None:
    from tft_automation.config.schema_session import RecoveryConfig
    from tft_automation.safety_guard.stop_signal import StopSignal
    from tft_automation.session_manager.recovery import RecoveryCoordinator

    budget = RecoveryConfig(
        max_attempts=1,
        transient_retries=0,
        backoff_ms=100,
        max_total_seconds=1,
    )
    quiet = StopSignal()
    slept: list[float] = []
    coordinator = RecoveryCoordinator(budget, quiet, sleeper=slept.append)
    assert coordinator.consume_transient() is False
    assert coordinator.exhausted(0.0) is False
    stop_error = TftError(ErrorCode.STOP_REQUESTED, ErrorClass.FATAL, {}, message="stop")
    assert coordinator.classify(stop_error) is ErrorClass.FATAL
    coordinator.begin(0.0)
    assert coordinator.exhausted(1.5) is True
    assert slept == []

    finished = StopSignal()
    full_wait = RecoveryCoordinator(
        RecoveryConfig(
            max_attempts=3,
            transient_retries=1,
            backoff_ms=100,
            max_total_seconds=60,
        ),
        finished,
        sleeper=slept.append,
    )
    assert full_wait.consume_transient() is True
    assert slept == [0.05, 0.05]

    live = StopSignal()

    def sleep_then_stop(delay: float) -> None:
        live.set()
        del delay

    paused = RecoveryCoordinator(
        RecoveryConfig(
            max_attempts=3,
            transient_retries=2,
            backoff_ms=100,
            max_total_seconds=60,
        ),
        live,
        sleeper=sleep_then_stop,
    )
    assert paused.consume_transient() is False


def _codes(sink: object) -> set[str]:
    from tft_automation.app_logging.sinks import InMemorySink

    assert isinstance(sink, InMemorySink)
    found: set[str] = set()
    for event in sink.snapshot():
        code = event.payload.get("error_code")
        if isinstance(code, str):
            found.add(code)
    return found

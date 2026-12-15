"""Init failure, illegal start, observe timeout, seeds, and a missing match result."""

from pathlib import Path

import pytest
from tests.fakes.adapter import FakeExecutableAdapter
from tests.fakes.harness import manager_for

from tft_automation.shared.contracts.observation import Frame, FrameObservation
from tft_automation.shared.contracts.wiring import AdapterContext, StartSessionRequest
from tft_automation.shared.enums import (
    ErrorClass,
    ErrorCode,
    Phase,
    SessionEndReason,
    SessionState,
    StateMachineMode,
)
from tft_automation.shared.errors import TftError

pytestmark = pytest.mark.unit


def test_init_failure_ends_in_error(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()

    def fail_open(ctx: AdapterContext) -> None:
        raise TftError(ErrorCode.SAFETY_VIOLATION, ErrorClass.FATAL, {}, message=ctx.session_id)

    fake.open = fail_open  # type: ignore[method-assign]
    manager, _fake, sink = manager_for(tmp_path, source=fake)
    record = manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.ERROR
    assert record.state is SessionState.ERROR
    assert ErrorCode.SAFETY_VIOLATION.value in _codes(sink)


def test_unexpected_open_error_is_fatal(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()

    def fail_open(ctx: AdapterContext) -> None:
        del ctx
        raise RuntimeError("adapter down")

    fake.open = fail_open  # type: ignore[method-assign]
    manager, _fake, _sink = manager_for(tmp_path, source=fake)
    record = manager.start(StartSessionRequest())
    assert record.error_info is not None
    assert record.error_info.code is ErrorCode.SAFETY_VIOLATION


def test_start_rejects_a_busy_or_non_idle_machine(tmp_path: Path) -> None:
    manager, fake, sink = manager_for(tmp_path)
    manager.adopt_state(SessionState.PLANNING, match_id="m-busy")
    manager.adopt_state(SessionState.PLANNING, match_id="m-busy")
    with pytest.raises(TftError) as caught:
        manager.start(StartSessionRequest())
    assert caught.value.code is ErrorCode.ILLEGAL_TRANSITION
    manager.machine.state = SessionState.IDLE

    def again(notice: dict[str, object]) -> None:
        if notice.get("type") == "SESSION_STARTED":
            with pytest.raises(TftError) as running:
                manager.start(StartSessionRequest())
            assert running.value.code is ErrorCode.SAFETY_VIOLATION

    def boom(notice: dict[str, object]) -> None:
        del notice
        raise RuntimeError("subscriber")

    unsubscribe = manager.subscribe(lambda _notice: None)
    unsubscribe()
    unsubscribe()
    manager.subscribe(boom)
    manager.subscribe(again)
    fake.on_start = lambda current: current.signals.extend(
        ("MATCH_FOUND", "MATCH_LOADED", "MATCH_ENDED")
    )
    fake.phase = Phase.GAME_OVER
    record = manager.start(StartSessionRequest(seeds=(42,)))
    assert fake.started[0] == 42
    assert record.matches_done == 3
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    assert "subscriber_failed" in _codes(sink)


def test_configured_seeds_and_a_missing_result(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    fake.match_result = lambda: "not-a-result"  # type: ignore[method-assign]
    fake.tick = None  # type: ignore[method-assign]

    def arm(current: FakeExecutableAdapter) -> None:
        current.signals.extend(("MATCH_FOUND", "MATCH_LOADED", "MATCH_ENDED"))
        current.phase = Phase.PLANNING

    fake.on_start = arm
    manager, _fake, _sink = manager_for(
        tmp_path,
        overrides={"session.max_matches_per_session": 1, "session.seeds": [9]},
        source=fake,
    )
    record = manager.start(StartSessionRequest())
    assert fake.started == [9]
    assert record.matches_done == 1
    _stored, matches = manager.repository.load_session(record.session_id)
    assert matches[0].status == "COMPLETE"
    assert matches[0].match_end_reason.value == "ELIMINATED"


def test_frame_observation_is_recoverable(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()

    def frame(plan: object | None = None) -> FrameObservation:
        del plan
        return FrameObservation(
            kind="frame",
            frame=Frame(
                frame_id="f1",
                ts="2026-01-01T00:00:00+00:00",
                width=8,
                height=8,
            ),
        )

    fake.observe = frame  # type: ignore[method-assign]
    manager, _fake, sink = manager_for(
        tmp_path,
        overrides={"recovery.max_attempts": 1},
        source=fake,
    )
    record = manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.ERROR
    assert ErrorCode.NO_VALID_STATE.value in _codes(sink)


def test_observe_timeout_stops_at_the_step_budget(tmp_path: Path) -> None:
    manager, fake, sink = manager_for(
        tmp_path,
        overrides={
            "simulator.tick_rate_hz": 1,
            "timeouts.queue_seconds": 1,
        },
        mode=StateMachineMode.OBSERVE,
        max_steps=3,
    )

    def fail_close() -> None:
        raise RuntimeError("close")

    fake.close = fail_close  # type: ignore[method-assign]
    record = manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.ERROR
    assert record.error_info is not None
    assert record.error_info.code is ErrorCode.RECOVERY_EXHAUSTED
    assert ErrorCode.QUEUE_TIMEOUT.value in _codes(sink)
    assert fake.started == []


def test_load_timeout_retries_the_match(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()

    def arm(current: FakeExecutableAdapter) -> None:
        if len(current.started) == 1:
            current.signals.append("MATCH_FOUND")
            return
        current.signals.extend(("MATCH_FOUND", "MATCH_LOADED", "MATCH_ENDED"))
        current.phase = Phase.GAME_OVER

    fake.on_start = arm
    manager, _fake, sink = manager_for(
        tmp_path,
        overrides={
            "session.max_matches_per_session": 1,
            "simulator.tick_rate_hz": 1,
            "timeouts.load_seconds": 1,
        },
        source=fake,
    )
    record = manager.start(StartSessionRequest())
    assert len(fake.started) >= 2
    assert ErrorCode.MATCH_LOAD_TIMEOUT.value in _codes(sink)
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED


def _codes(sink: object) -> set[str]:
    from tft_automation.app_logging.sinks import InMemorySink

    assert isinstance(sink, InMemorySink)
    found: set[str] = set()
    for event in sink.snapshot():
        code = event.payload.get("error_code")
        if isinstance(code, str):
            found.add(code)
        reason = event.payload.get("reason_code")
        if isinstance(reason, str):
            found.add(reason)
    return found

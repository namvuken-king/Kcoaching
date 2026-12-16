"""E-04: STOP through a live session loop (no adopt_state), including terminals."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from tests.fakes.adapter import FakeExecutableAdapter, inconsistent_error
from tests.fakes.harness import event_types, manager_for

from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import (
    Phase,
    SessionEndReason,
    SessionState,
    StopSource,
)

pytestmark = pytest.mark.unit

_HOLD = {
    SessionState.QUEUEING: Phase.LOBBY,
    SessionState.LOADING: Phase.LOADING,
    SessionState.PLANNING: Phase.PLANNING,
    SessionState.AUGMENT_SELECT: Phase.AUGMENT_SELECT,
    SessionState.COMBAT: Phase.COMBAT,
    SessionState.CAROUSEL: Phase.CAROUSEL,
}


def _budget_ms(manager: object) -> float:
    loop = manager._loop
    return float(loop._config.safety.stop_latency_budget_ms)


def _run_until_stop(
    tmp_path: Path,
    *,
    target: SessionState,
    overrides: dict[str, object] | None = None,
    fake: FakeExecutableAdapter | None = None,
) -> tuple[object, list[str], float]:
    adapter = fake or FakeExecutableAdapter()
    box: dict[str, object] = {}
    latency_box: list[float] = []

    def on_tick(current: FakeExecutableAdapter) -> None:
        manager = box.get("manager")
        if manager is None:
            return
        if current.ticks == 1 and target is not SessionState.QUEUEING:
            current.signals.append("MATCH_FOUND")
        if current.ticks == 2 and target not in {SessionState.QUEUEING, SessionState.LOADING}:
            current.signals.append("MATCH_LOADED")
            current.phase = _HOLD.get(target, Phase.PLANNING)
        if target is SessionState.LOADING and current.ticks >= 1:
            current.phase = Phase.LOADING
        if manager.machine.state is target and "stopped" not in box:
            box["stopped"] = True
            started = time.perf_counter()
            manager.stop(StopSource.API, "e-04-live")
            latency_box.append((time.perf_counter() - started) * 1000.0)

    adapter.on_tick = on_tick
    merged = {
        "session.max_matches_per_session": 1,
        "simulator.tick_rate_hz": 1,
        "monitoring.stale_state_seconds": 600,
        "simulator.planning_seconds": 600,
        "simulator.combat_seconds": 600,
        "simulator.carousel_seconds": 600,
        "simulator.augment_select_seconds": 600,
        "timeouts.queue_seconds": 600,
        "timeouts.load_seconds": 600,
        "recovery.backoff_ms": 0,
        "recovery.max_attempts": 5,
    }
    if overrides:
        merged.update(overrides)
    manager, _fake, sink = manager_for(tmp_path, overrides=merged, source=adapter, max_steps=50_000)
    box["manager"] = manager
    record = manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.STOPPED, record.error_info
    assert latency_box, "stop was not triggered from the live loop"
    assert latency_box[0] <= _budget_ms(manager)
    return manager, event_types(sink), latency_box[0]


@pytest.mark.parametrize("state", list(_HOLD))
def test_stop_live_loop_from_in_progress(tmp_path: Path, state: SessionState) -> None:
    _manager, types, _latency = _run_until_stop(tmp_path, target=state)
    assert "STOP_COMPLETED" in types
    assert "STATE_TRANSITION" in types


def test_stop_live_loop_from_recovering(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    fake.fail_observe = [inconsistent_error()]
    latency: list[float] = []

    def on_tick(current: FakeExecutableAdapter) -> None:
        if current.ticks == 1:
            current.signals.append("MATCH_FOUND")
        elif current.ticks == 2:
            current.signals.append("MATCH_LOADED")
            current.phase = Phase.PLANNING

    fake.on_tick = on_tick
    manager, _fake, sink = manager_for(
        tmp_path,
        overrides={
            "session.max_matches_per_session": 1,
            "recovery.max_attempts": 5,
            "monitoring.stale_state_seconds": 600,
            "simulator.planning_seconds": 600,
        },
        source=fake,
    )

    def on_notice(notice: dict[str, object]) -> None:
        payload = notice.get("payload")
        to_state = payload.get("to") if isinstance(payload, dict) else None
        if notice.get("type") == "STATE_TRANSITION" and to_state == "RECOVERING" and not latency:
            start = time.perf_counter()
            manager.stop(StopSource.API, "e-04-recovering")
            latency.append((time.perf_counter() - start) * 1000.0)

    manager.subscribe(on_notice)
    record = manager.start(StartSessionRequest())
    assert latency
    assert latency[0] <= _budget_ms(manager)
    assert record.session_end_reason is SessionEndReason.STOPPED
    assert "RECOVERY_STARTED" in event_types(sink)


def test_stop_from_session_end_and_error(tmp_path: Path) -> None:
    fake = FakeExecutableAdapter()
    latency: list[float] = []

    def finish(current: FakeExecutableAdapter) -> None:
        if current.ticks == 1:
            current.signals.append("MATCH_FOUND")
        elif current.ticks == 2:
            current.signals.append("MATCH_LOADED")
            current.phase = Phase.PLANNING
        elif current.ticks == 3:
            current.phase = Phase.GAME_OVER
            current.signals.append("MATCH_ENDED")

    fake.on_tick = finish
    manager, _fake, _sink = manager_for(
        tmp_path,
        overrides={
            "session.max_matches_per_session": 1,
            "monitoring.stale_state_seconds": 600,
            "simulator.planning_seconds": 600,
        },
        source=fake,
    )

    def on_end(notice: dict[str, object]) -> None:
        payload = notice.get("payload")
        to_state = payload.get("to") if isinstance(payload, dict) else None
        if notice.get("type") == "STATE_TRANSITION" and to_state == "SESSION_END" and not latency:
            start = time.perf_counter()
            manager.stop(StopSource.API, "terminal-session-end")
            latency.append((time.perf_counter() - start) * 1000.0)

    manager.subscribe(on_end)
    record = manager.start(StartSessionRequest())
    assert latency
    assert latency[0] <= _budget_ms(manager)
    assert record.session_end_reason is SessionEndReason.STOPPED

    bad = FakeExecutableAdapter()
    err_latency: list[float] = []
    bad.fail_observe = [inconsistent_error(), inconsistent_error(), inconsistent_error()]

    def enter(current: FakeExecutableAdapter) -> None:
        if current.ticks == 1:
            current.signals.append("MATCH_FOUND")
        elif current.ticks == 2:
            current.signals.append("MATCH_LOADED")
            current.phase = Phase.PLANNING

    bad.on_tick = enter
    err_mgr, _b, err_sink = manager_for(
        tmp_path / "err",
        overrides={"session.max_matches_per_session": 1, "recovery.max_attempts": 1},
        source=bad,
    )

    def on_error(notice: dict[str, object]) -> None:
        payload = notice.get("payload")
        to_state = payload.get("to") if isinstance(payload, dict) else None
        if notice.get("type") == "STATE_TRANSITION" and to_state == "ERROR" and not err_latency:
            start = time.perf_counter()
            err_mgr.stop(StopSource.API, "terminal-error")
            err_latency.append((time.perf_counter() - start) * 1000.0)

    err_mgr.subscribe(on_error)
    err_record = err_mgr.start(StartSessionRequest())
    assert err_latency
    assert err_latency[0] <= _budget_ms(err_mgr)
    assert err_record.session_end_reason is SessionEndReason.STOPPED
    assert "STOP_COMPLETED" in event_types(err_sink)


def test_idle_stop_leaves_the_machine_idle(tmp_path: Path) -> None:
    manager, _fake, _sink = manager_for(tmp_path)
    manager.stop(StopSource.API, "idle")
    manager.stop(StopSource.HOTKEY, "idle-again")
    assert manager.machine.state is SessionState.IDLE
    assert manager.running is False
    assert manager.status().session_id is None

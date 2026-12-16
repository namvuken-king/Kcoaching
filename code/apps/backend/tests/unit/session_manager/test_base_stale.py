"""Base-config phases must not trip stale; real freeze still raises STATE_STALE (F-04)."""

from pathlib import Path

import pytest
from tests.fakes.adapter import FakeExecutableAdapter
from tests.fakes.controller import make_controller
from tests.fakes.harness import event_types
from tests.support import CONFIG_DIR, load

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.reporting.repository import ResultRepository
from tft_automation.session_manager.manager import SessionManager
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import (
    ErrorCode,
    ExecutionMode,
    Phase,
    SessionEndReason,
    StateMachineMode,
)

pytestmark = pytest.mark.unit


def _base_runtime_overrides(tmp_path: Path, *, matches: int) -> dict[str, object]:
    return {
        "session.max_matches_per_session": matches,
        "simulator.clock_mode": "accelerated",
        "simulator.speed_multiplier": 100,
        "simulator.action_latency_ticks": 0,
        "recovery.backoff_ms": 0,
        "logging.dir": str(tmp_path / "logs"),
        "logging.console": False,
    }


@pytest.mark.parametrize("matches", [1, 3, 20])
def test_base_phase_lengths_reach_limit_without_short(tmp_path: Path, matches: int) -> None:
    """Default planning/combat/stale from base.yaml — no harness SHORT overrides."""
    base = load("test").config
    assert base.monitoring.stale_state_seconds == 15
    assert base.simulator.planning_seconds == 30
    assert base.simulator.combat_seconds == 25
    sink = InMemorySink()
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=_base_runtime_overrides(tmp_path, matches=matches),
        sinks=[sink],
    )
    assert ready.loaded.config.monitoring.stale_state_seconds == 15
    assert ready.loaded.config.simulator.planning_seconds == 30
    runtime = build_simulator_runtime(ready, results_dir=tmp_path / "results", sleeper=None)
    seeds = tuple(range(1, matches + 1))
    record = runtime.manager.start(StartSessionRequest(seeds=seeds))
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    assert record.matches_done == matches
    assert ErrorCode.STATE_STALE.value not in {
        event.payload.get("error_code") for event in sink.snapshot()
    }
    assert "RECOVERY_EXHAUSTED" not in event_types(sink)


def test_f04_default_config_detects_freeze_within_stale_budget(tmp_path: Path) -> None:
    """F-04: true freeze trips STATE_STALE within stale_state_seconds (+ one tick)."""
    base = load("test").config
    stale = float(base.monitoring.stale_state_seconds)
    tick_hz = float(base.simulator.tick_rate_hz)
    margin = 1.0 / tick_hz
    assert stale == 15
    assert base.simulator.planning_seconds == 30

    sink = InMemorySink()
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides={
            "session.max_matches_per_session": 1,
            "simulator.clock_mode": "accelerated",
            "simulator.speed_multiplier": 100,
            "recovery.max_attempts": 1,
            "recovery.backoff_ms": 0,
            "logging.dir": str(tmp_path / "logs"),
            "logging.console": False,
        },
        sinks=[sink],
    )
    assert ready.loaded.config.monitoring.stale_state_seconds == 15
    assert ready.loaded.config.simulator.planning_seconds == 30

    fake = FakeExecutableAdapter()
    fake.freeze = True

    def on_tick(current: FakeExecutableAdapter) -> None:
        if current.ticks == 1:
            current.signals.append("MATCH_FOUND")
        elif current.ticks == 2:
            current.signals.append("MATCH_LOADED")
            current.phase = Phase.PLANNING

    fake.on_tick = on_tick
    controller = make_controller(
        ExecutionMode.EXECUTE,
        executor=fake,
        config=ready.loaded.config,
        guard=ready.guard,
        policy=ready.policy,
        log=ready.logger,
    )
    manager = SessionManager(
        config=ready.loaded.config,
        config_hash=ready.loaded.config_hash,
        guard=ready.guard,
        logger=ready.logger,
        source=fake,
        repository=ResultRepository(
            tmp_path / "results",
            write_retries=ready.loaded.config.storage.write_retries,
        ),
        pipeline=DecisionPipeline(),
        controller=controller,
        mode=StateMachineMode.DRIVE,
        enabled_features=ready.policy.enabled(),
    )
    record = manager.start(StartSessionRequest())
    stale_events = [
        event
        for event in sink.snapshot()
        if event.payload.get("error_code") == ErrorCode.STATE_STALE.value
    ]
    assert stale_events, "STATE_STALE was not raised"
    seconds = float(stale_events[0].payload.get("seconds", 0))
    assert seconds <= stale + margin
    assert record.session_end_reason is SessionEndReason.ERROR


def test_f04_true_freeze_still_raises_state_stale(tmp_path: Path) -> None:
    from tests.fakes.harness import manager_for

    fake = FakeExecutableAdapter()
    fake.freeze = True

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
            "simulator.tick_rate_hz": 1,
            "simulator.planning_seconds": 1,
            "monitoring.stale_state_seconds": 1,
            "recovery.max_attempts": 1,
        },
        source=fake,
    )
    record = manager.start(StartSessionRequest())
    assert ErrorCode.STATE_STALE.value in {
        event.payload.get("error_code") for event in sink.snapshot()
    }
    assert record.session_end_reason is SessionEndReason.ERROR

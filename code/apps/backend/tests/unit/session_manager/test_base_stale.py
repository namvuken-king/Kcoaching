"""Base-config phases must not trip stale; real freeze still raises STATE_STALE (F-04)."""

from pathlib import Path

import pytest
from tests.fakes.adapter import FakeExecutableAdapter
from tests.fakes.harness import event_types, manager_for
from tests.support import CONFIG_DIR, load

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import ErrorCode, Phase, SessionEndReason

pytestmark = pytest.mark.unit


def test_base_phase_lengths_reach_limit_without_short(tmp_path: Path) -> None:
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
        overrides={
            "session.max_matches_per_session": 1,
            "simulator.clock_mode": "accelerated",
            "simulator.speed_multiplier": 100,
            "simulator.action_latency_ticks": 0,
            "recovery.backoff_ms": 0,
            "logging.dir": str(tmp_path / "logs"),
            "logging.console": False,
        },
        sinks=[sink],
    )
    assert ready.loaded.config.monitoring.stale_state_seconds == 15
    assert ready.loaded.config.simulator.planning_seconds == 30
    runtime = build_simulator_runtime(ready, results_dir=tmp_path / "results", sleeper=None)
    record = runtime.manager.start(StartSessionRequest(seeds=(1,)))
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    assert record.matches_done == 1
    assert ErrorCode.STATE_STALE.value not in {
        event.payload.get("error_code") for event in sink.snapshot()
    }
    assert "RECOVERY_EXHAUSTED" not in event_types(sink)


def test_f04_true_freeze_still_raises_state_stale(tmp_path: Path) -> None:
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

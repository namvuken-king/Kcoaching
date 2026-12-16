"""RV-02: Session Manager is the sole emitter of lifecycle transition events."""

from pathlib import Path

import pytest
from tests.support import CONFIG_DIR, load

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.event_types import EventType

pytestmark = pytest.mark.unit

_OWNED = {
    EventType.STATE_TRANSITION,
    EventType.MATCH_STARTED,
    EventType.MATCH_ENDED,
    EventType.RESULT_RECORDED,
    EventType.ROUND_MILESTONE,
    EventType.SCENARIO_MILESTONE_REACHED,
    EventType.SURRENDER_TRIGGERED,
}


def test_session_manager_is_sole_source_of_lifecycle_events(tmp_path: Path) -> None:
    sink = InMemorySink()
    matches = 3
    base = load("test").config
    assert base.monitoring.stale_state_seconds == 15
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides={
            "session.max_matches_per_session": matches,
            "simulator.clock_mode": "accelerated",
            "simulator.speed_multiplier": 100,
            "simulator.action_latency_ticks": 0,
            "recovery.backoff_ms": 0,
            "logging.dir": str(tmp_path / "logs"),
            "logging.console": False,
        },
        sinks=[sink],
    )
    runtime = build_simulator_runtime(ready, results_dir=tmp_path / "results", sleeper=None)
    record = runtime.manager.start(StartSessionRequest(seeds=tuple(range(1, matches + 1))))
    assert record.matches_done == matches
    owned = [event for event in sink.snapshot() if event.type in _OWNED]
    assert owned
    assert all(event.module == "session_manager" for event in owned)
    assert {event.type for event in owned} >= {
        EventType.STATE_TRANSITION,
        EventType.MATCH_STARTED,
        EventType.MATCH_ENDED,
        EventType.RESULT_RECORDED,
        EventType.ROUND_MILESTONE,
    }
    milestones = [event for event in owned if event.type is EventType.ROUND_MILESTONE]
    assert milestones
    keys = [
        (
            event.payload.get("match_id"),
            event.payload.get("stage"),
            event.payload.get("kind"),
            event.payload.get("tick"),
        )
        for event in milestones
    ]
    assert len(keys) == len(set(keys)), "ROUND_MILESTONE must not duplicate timeline rows"
    for event in milestones:
        assert "kind" in event.payload
        assert "tick" in event.payload
        assert "stage" in event.payload
        assert "phase" not in event.payload
    per_match: dict[str, int] = {}
    for event in milestones:
        match_id = str(event.payload.get("match_id"))
        per_match[match_id] = per_match.get(match_id, 0) + 1
    assert len(per_match) == matches
    assert all(count >= 1 for count in per_match.values())


def test_scenario_milestone_emitted_once_per_milestone_per_match(tmp_path: Path) -> None:
    """SM owns SCENARIO_MILESTONE_REACHED; default.yaml milestones = 2-1, 3-1, 3-5."""
    from tests.decision_factory import mini_scenario

    sink = InMemorySink()
    matches = load("test").config.session.max_matches_per_session
    expected_names = mini_scenario().milestones
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides={
            "simulator.clock_mode": "accelerated",
            "simulator.speed_multiplier": 100,
            "simulator.action_latency_ticks": 0,
            "recovery.backoff_ms": 0,
            "logging.dir": str(tmp_path / "logs"),
            "logging.console": False,
        },
        sinks=[sink],
    )
    runtime = build_simulator_runtime(ready, results_dir=tmp_path / "results", sleeper=None)
    record = runtime.manager.start(StartSessionRequest(seeds=tuple(range(1, matches + 1))))
    assert record.matches_done == matches
    events = [
        event for event in sink.snapshot() if event.type is EventType.SCENARIO_MILESTONE_REACHED
    ]
    assert all(event.module == "session_manager" for event in events)
    per_match: dict[str, list[str]] = {}
    for event in events:
        assert "stage" in event.payload
        assert "milestone" in event.payload
        match_id = str(event.payload["match_id"])
        name = str(event.payload["milestone"])
        per_match.setdefault(match_id, []).append(name)
    assert len(per_match) == matches
    for names in per_match.values():
        assert names == list(expected_names)
        assert len(names) == len(set(names))
    assert len(events) == matches * len(expected_names)

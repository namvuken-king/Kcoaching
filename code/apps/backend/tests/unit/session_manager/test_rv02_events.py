"""RV-02: Session Manager is the sole emitter of lifecycle transition events."""

from pathlib import Path

import pytest
from tests.fakes.harness import SHORT
from tests.support import CONFIG_DIR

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
    EventType.SURRENDER_TRIGGERED,
}


def test_session_manager_is_sole_source_of_lifecycle_events(tmp_path: Path) -> None:
    sink = InMemorySink()
    overrides = dict(SHORT)
    overrides["session.max_matches_per_session"] = 1
    overrides["logging.dir"] = str(tmp_path / "logs")
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=overrides,
        sinks=[sink],
    )
    runtime = build_simulator_runtime(ready, results_dir=tmp_path / "results", sleeper=None)
    record = runtime.manager.start(StartSessionRequest(seeds=(1,)))
    assert record.matches_done == 1
    owned = [event for event in sink.snapshot() if event.type in _OWNED]
    assert owned
    assert {event.type for event in owned} >= {
        EventType.STATE_TRANSITION,
        EventType.MATCH_STARTED,
        EventType.MATCH_ENDED,
        EventType.RESULT_RECORDED,
    }
    assert all(event.module == "session_manager" for event in owned)
    # SURRENDER may be absent if eliminated early; ROUND_MILESTONE expected with timeline.
    assert any(event.type is EventType.ROUND_MILESTONE for event in owned) or any(
        event.type is EventType.SURRENDER_TRIGGERED for event in owned
    )

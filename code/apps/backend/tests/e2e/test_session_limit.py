"""E-06 at 20 matches. Kept out of the unit marker so the short suite stays fast."""

from pathlib import Path

import pytest
from tests.fakes.adapter import FakeExecutableAdapter
from tests.fakes.controller import make_controller
from tests.fakes.harness import SHORT
from tests.support import CONFIG_DIR

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import ExecutionMode, MatchEndReason, SessionEndReason

pytestmark = pytest.mark.e2e


def test_twenty_empty_matches_hit_the_limit(tmp_path: Path) -> None:
    sink = InMemorySink()
    overrides = dict(SHORT)
    overrides["session.max_matches_per_session"] = 20
    overrides["logging.dir"] = str(tmp_path / "logs")
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=overrides,
        sinks=[sink],
    )
    controller = make_controller(
        ExecutionMode.EXECUTE,
        executor=FakeExecutableAdapter(),
        config=ready.loaded.config,
        guard=ready.guard,
        policy=ready.policy,
        log=ready.logger,
    )
    runtime = build_simulator_runtime(
        ready,
        results_dir=tmp_path / "results",
        pipeline=DecisionPipeline(),
        controller=controller,
        sleeper=None,
    )
    record = runtime.manager.start(StartSessionRequest())
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    assert record.matches_done == 20
    assert controller.routed == []
    types = [event.type.value for event in sink.snapshot()]
    assert types.count("MATCH_STARTED") == 20
    ended_at = types.index("SESSION_ENDED")
    assert "MATCH_STARTED" not in types[ended_at:]
    _stored, matches = runtime.repository.load_session(record.session_id)
    assert len(matches) == 20
    assert {item.match_end_reason for item in matches} == {MatchEndReason.ELIMINATED}

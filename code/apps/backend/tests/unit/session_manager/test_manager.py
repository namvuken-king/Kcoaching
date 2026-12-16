"""Empty-decision sessions record N matches and then stop at the limit."""

from pathlib import Path

import pytest
from tests.fakes.adapter import FakeExecutableAdapter, sample_result
from tests.fakes.controller import make_controller
from tests.fakes.harness import SHORT, boot
from tests.support import CONFIG_DIR

from tft_automation.action_controller.controller import ActionController
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.session_manager.manager import SessionManager
from tft_automation.session_manager.notes import LiveFlags, note_observation
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import (
    ExecutionMode,
    MatchEndReason,
    Phase,
    SessionEndReason,
    StateMachineMode,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.results import MatchResult
from tft_automation.shared.models.session import SessionRecord

pytestmark = pytest.mark.unit


def _play(tmp_path: Path, matches: int) -> tuple[SessionRecord, ActionController, InMemorySink]:
    sink = InMemorySink()
    overrides = dict(SHORT)
    overrides["session.max_matches_per_session"] = matches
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
    assert runtime.manager.spectating is False
    assert runtime.manager.started_mid_match is False
    return record, controller, sink


@pytest.mark.parametrize("matches", [1, 3])
def test_empty_decisions_reach_the_match_limit(tmp_path: Path, matches: int) -> None:
    record, controller, sink = _play(tmp_path, matches)
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    assert record.matches_done == matches
    assert len(record.match_ids) == matches
    assert controller.routed == []
    assert controller.cancelled is False
    types = [event.type.value for event in sink.snapshot()]
    assert types.count("MATCH_STARTED") == matches
    assert "SESSION_ENDED" in types
    stored, rows = _load(tmp_path, record.session_id)
    assert stored.matches_done == matches
    assert len(rows) == matches
    assert {row.match_end_reason for row in rows} == {MatchEndReason.ELIMINATED}
    assert {row.status for row in rows} == {"COMPLETE"}


def test_second_save_of_a_match_is_idempotent(tmp_path: Path) -> None:
    record, _controller, _sink = _play(tmp_path, 1)
    from tft_automation.reporting.repository import ResultRepository

    repository = ResultRepository(tmp_path / "results", write_retries=1)
    _stored, rows = repository.load_session(record.session_id)
    repository.save_match_result(rows[0])
    again, rows_again = repository.load_session(record.session_id)
    assert again.matches_done == 1
    assert rows_again[0].match_id == rows[0].match_id


def test_observe_mode_never_calls_start_match(tmp_path: Path) -> None:
    from tests.fakes.harness import manager_for

    fake = FakeExecutableAdapter()
    fake.result = sample_result("m-obs", "s")
    calls = {"n": 0}

    def scripted_poll() -> tuple[str, ...]:
        calls["n"] += 1
        if calls["n"] == 1:
            return ("MATCH_FOUND",)
        if calls["n"] == 2:
            return ("MATCH_LOADED",)
        if calls["n"] == 3:
            fake.phase = Phase.GAME_OVER
            return ("MATCH_ENDED",)
        return ()

    fake.poll = scripted_poll  # type: ignore[method-assign]
    manager, _fake, _sink = manager_for(
        tmp_path,
        overrides={"session.max_matches_per_session": 1},
        source=fake,
        mode=StateMachineMode.OBSERVE,
    )
    record = manager.start(StartSessionRequest())
    assert fake.started == []
    assert record.matches_done == 1
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED


def test_live_flags_do_not_invent_a_stage() -> None:
    flags = LiveFlags()
    state = GameState(
        source="simulator",
        session_id="s",
        match_id="m",
        tick=1,
        ts="2026-01-01T00:00:00+00:00",
        phase=Phase.PLANNING,
        spectating=True,
    )
    note_observation(flags, state, StateMachineMode.OBSERVE)
    assert flags.spectating is True
    assert flags.started_mid_match is True
    explicit = GameState(
        source="simulator",
        session_id="s",
        match_id="m",
        tick=2,
        ts="2026-01-01T00:00:00+00:00",
        phase=Phase.COMBAT,
        started_mid_match=True,
    )
    marked = LiveFlags()
    note_observation(marked, explicit, StateMachineMode.DRIVE)
    assert marked.started_mid_match is True
    assert state.stage is None
    loading = state.model_copy(update={"phase": Phase.LOADING, "spectating": False})
    followed = LiveFlags()
    note_observation(followed, loading, StateMachineMode.DRIVE)
    assert followed.saw_loading is True
    assert followed.started_mid_match is False


def test_empty_enabled_features_builds_no_modules() -> None:
    """R-14: zero enabled features ⇒ no decision modules (not a catalog stub)."""
    pipeline = DecisionPipeline(())
    assert pipeline.modules == ()
    state = GameState(
        source="simulator",
        session_id="s",
        match_id="m",
        tick=1,
        ts="2026-01-01T00:00:00+00:00",
        phase=Phase.PLANNING,
    )
    from tft_automation.session_manager.pipeline import empty_directive

    result = pipeline.run(state, empty_directive(Phase.PLANNING, "1-1"))
    assert result.intents == ()


def _load(tmp_path: Path, session_id: str) -> tuple[SessionRecord, tuple[MatchResult, ...]]:
    from tft_automation.reporting.repository import ResultRepository

    return ResultRepository(tmp_path / "results", write_retries=1).load_session(session_id)


def test_advise_limit_ends_a_live_observe_session(tmp_path: Path) -> None:
    from datetime import UTC, datetime
    from io import StringIO

    from tests.support import load

    from tft_automation.app_logging.logger import EventLogger
    from tft_automation.app_logging.options import LoggerOptions
    from tft_automation.app_logging.sinks import ConsoleSink, InMemorySink
    from tft_automation.reporting.repository import ResultRepository
    from tft_automation.safety_guard.feature_policy import FeaturePolicy
    from tft_automation.safety_guard.guard import SafetyGuard

    loaded = load(
        "live-advisor",
        {
            "safety.riot_policy_acknowledged": True,
            "live.max_matches_advised": 1,
            "recovery.backoff_ms": 0,
            "logging.console": False,
        },
    )
    sink = InMemorySink()

    def moment() -> datetime:
        return datetime.now(UTC)

    logger = EventLogger(
        [sink],
        LoggerOptions.from_section(loaded.config.logging),
        module="session_manager",
        console=ConsoleSink(StringIO()),
        clock=moment,
    )
    guard = SafetyGuard(loaded.config, logger=logger, clock=moment)
    fake = FakeExecutableAdapter()
    fake.result = sample_result("m-live", "s")
    calls = {"n": 0}

    def scripted_poll() -> tuple[str, ...]:
        calls["n"] += 1
        if calls["n"] == 1:
            return ("MATCH_FOUND",)
        if calls["n"] == 2:
            return ("MATCH_LOADED",)
        if calls["n"] == 3:
            fake.phase = Phase.GAME_OVER
            return ("MATCH_ENDED",)
        return ()

    fake.poll = scripted_poll  # type: ignore[method-assign]
    manager = SessionManager(
        config=loaded.config,
        config_hash=loaded.config_hash,
        guard=guard,
        logger=logger,
        source=fake,
        repository=ResultRepository(tmp_path / "results", write_retries=1),
        pipeline=DecisionPipeline(),
        controller=make_controller(
            ExecutionMode.SUGGEST_ONLY,
            executor=None,
            config=loaded.config,
            guard=guard,
            policy=FeaturePolicy.from_config(loaded.config),
            log=logger,
        ),
        mode=StateMachineMode.OBSERVE,
        enabled_features=FeaturePolicy.from_config(loaded.config).enabled(),
    )
    record = manager.start(StartSessionRequest())
    assert fake.started == []
    assert record.max_matches is None
    assert record.advise_limit == 1
    assert record.advised_matches == 1
    assert record.session_end_reason is SessionEndReason.ADVISE_LIMIT


def test_boot_helper_accepts_short_clock(tmp_path: Path) -> None:
    ready, _sink = boot({"session.max_matches_per_session": 1})
    assert ready.loaded.config.simulator.clock_mode == "accelerated"
    assert tmp_path is not None

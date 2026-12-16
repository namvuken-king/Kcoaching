"""Mid-batch stale on a real SimulatorAdapter (design kept 17/12/2026)."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.fakes.harness import SHORT
from tests.support import CODE_ROOT, CONFIG_DIR, load
from tests.unit.action_controller.conftest import action_config, buy, intent

from tft_automation.action_controller.controller import ActionController
from tft_automation.advisor_output import NullAdvisorOutput
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.contracts.wiring import AdapterContext, StartSessionRequest
from tft_automation.shared.enums import (
    ErrorCode,
    ExecutionMode,
    Phase,
    PolicyProfile,
    SessionEndReason,
)
from tft_automation.shared.models.actions import ActionResult
from tft_automation.shared.models.game_state import GameState
from tft_automation.simulator.adapter import SimulatorAdapter

pytestmark = pytest.mark.unit

_SHORT = {
    "simulator.planning_seconds": 1,
    "simulator.combat_seconds": 1,
    "simulator.carousel_seconds": 1,
    "simulator.augment_select_seconds": 1,
    "simulator.queue_ticks": 1,
    "simulator.load_ticks": 1,
    "simulator.action_latency_ticks": 0,
    "simulator.fault_injection.enabled": False,
}


def _boot() -> tuple[SimulatorAdapter, object]:
    loaded = load("test", dict(_SHORT))
    catalog = load_catalog(loaded.config.data_catalog, CODE_ROOT)
    adapter = SimulatorAdapter(loaded.config, catalog, sleeper=None)
    adapter.open(AdapterContext(session_id="ses_mid_batch_stale", config_hash=loaded.config_hash))
    adapter.start_match(7)
    return adapter, loaded


def _until(adapter: SimulatorAdapter, pred) -> GameState:  # type: ignore[no-untyped-def]
    for _ in range(800):
        state = adapter.observe().state
        if pred(state):
            return state
        adapter.tick()
    raise AssertionError("timed out waiting for a phase")


def _sm_rejection_streak(results: tuple[ActionResult, ...], prior: int = 0) -> int:
    """Mirror SessionManager._count_rejections streak rules without entering recovery."""
    if any(item.status in {"EXECUTED", "SUGGESTED"} for item in results):
        return 0
    streak = prior
    for item in results:
        streak = streak + 1 if item.status == "REJECTED" else 0
    return streak


def test_mid_batch_stale_on_real_simulator_adapter() -> None:
    adapter, loaded = _boot()
    state = _until(
        adapter,
        lambda row: (
            row.phase is Phase.PLANNING
            and sum(1 for slot in row.shop if slot is not None) >= 2
            and row.gold >= 2
            and sum(1 for slot in row.bench if slot is None) >= 2
        ),
    )
    batch = (
        intent(state, buy(0), seq=0, priority=40),
        intent(state, buy(1), seq=1, priority=30),
    )
    ctl = ActionController(
        mode=ExecutionMode.EXECUTE,
        executor=adapter,
        output=NullAdvisorOutput(),
        gate=SafetyGate(StopSignal()),
        features=FeaturePolicy(PolicyProfile.STUDY_ONLY, frozenset()),
        cfg=action_config(max_intents_per_tick=5),
    )
    results = ctl.submit(batch, state)
    assert results[0].status == "EXECUTED"
    assert results[1].status == "REJECTED"
    assert results[1].error_code is ErrorCode.INTENT_REJECTED_STALE
    assert results[1].detail == "intent is stale"
    assert _sm_rejection_streak(results) == 0

    # Re-plan on a later tick with the fresh state_hash.
    later = adapter.observe().state
    assert later.state_hash != state.state_hash
    open_slots = [slot.slot for slot in later.shop if slot is not None]
    free_bench = sum(1 for slot in later.bench if slot is None)
    if open_slots and free_bench >= 1 and later.gold >= 1:
        retry = intent(later, buy(open_slots[0]), seq=2, priority=40)
        again = ctl.submit((retry,), later)
        assert again[0].status == "EXECUTED"
    else:
        # Advance until a buyable shop returns, then prove re-plan executes.
        refreshed = _until(
            adapter,
            lambda row: (
                row.phase is Phase.PLANNING
                and any(slot is not None for slot in row.shop)
                and row.gold >= 1
                and any(slot is None for slot in row.bench)
            ),
        )
        slot = next(s.slot for s in refreshed.shop if s is not None)
        again = ctl.submit((intent(refreshed, buy(slot), seq=3),), refreshed)
        assert again[0].status == "EXECUTED"
    del loaded


def test_mid_batch_stale_session_reaches_limit_without_recovery(tmp_path: Path) -> None:
    sink = InMemorySink()
    overrides = dict(SHORT)
    overrides.update(
        {
            "session.max_matches_per_session": 1,
            "simulator.fault_injection.enabled": False,
            "logging.dir": str(tmp_path / "logs"),
        }
    )
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=overrides,
        sinks=[sink],
    )
    runtime = build_simulator_runtime(ready, results_dir=tmp_path / "results", sleeper=None)
    record = runtime.manager.start(StartSessionRequest(seeds=(1,)))
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    types = [event.type.value for event in sink.snapshot()]
    assert "RECOVERY_EXHAUSTED" not in types
    _stored, matches = runtime.repository.load_session(record.session_id)
    assert matches[0].status == "COMPLETE"

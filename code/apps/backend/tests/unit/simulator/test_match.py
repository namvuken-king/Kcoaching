"""Full matches, faults, determinism, and post-tick invariants."""

import json

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from tests.support import CODE_ROOT, load

from tft_automation.data_catalog.loader import load_catalog, load_local
from tft_automation.shared.contracts.wiring import AdapterContext
from tft_automation.shared.enums import (
    ActionType,
    ErrorCode,
    MatchEndReason,
    Phase,
    SourceModule,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.actions import (
    ActionIntent,
    BuyChampionParams,
    NoopParams,
    PickCarouselParams,
    PlaceUnitParams,
    SelectAugmentParams,
    SurrenderParams,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.results import MatchResult
from tft_automation.shared.models.units import BoardPos
from tft_automation.simulator.adapter import SimulatorAdapter
from tft_automation.simulator.invariants import collect_problems
from tft_automation.simulator.scripted import run_scripted_match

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
_ALIAS = CODE_ROOT / "data" / "catalog_aliases.yaml"
_MINI = CODE_ROOT / "apps" / "backend" / "tests" / "fixtures" / "catalog" / "fixture_mini"


def test_scripted_match_surrenders_with_living_placement() -> None:
    adapter, loaded, catalog = _boot()
    result = run_scripted_match(adapter, loaded.config, catalog)
    assert result.match_end_reason is MatchEndReason.SURRENDERED
    assert (
        result.placement == result.hp_final and result.placement is not None
    ) or result.placement is not None
    assert result.placement is not None and 1 <= result.placement <= 8
    assert result.status == "COMPLETE"
    assert ActionType.BUY_CHAMPION in result.actions
    assert ActionType.PLACE_UNIT in result.actions
    assert ActionType.SELECT_AUGMENT in result.actions
    assert ActionType.PICK_CAROUSEL in result.actions
    assert ActionType.PICK_ITEM_CHOICE in result.actions
    assert ActionType.SURRENDER in result.actions
    assert result.augments_chosen
    state = adapter.observe().state
    GameState.model_validate(state.model_dump())
    assert state.phase is Phase.GAME_OVER
    _assert_strong_readings(state)


def test_same_seed_full_match_result_and_final_state() -> None:
    left_result, left_state = _scripted_pair(21)
    right_result, right_state = _scripted_pair(21)
    assert _comparable(left_result) == _comparable(right_result)
    assert _state_fingerprint(left_state) == _state_fingerprint(right_state)


def test_different_seeds_produce_divergent_results() -> None:
    fingerprints = [_comparable(_scripted(seed)) for seed in range(1, 9)]
    unique = {json.dumps(row, sort_keys=True) for row in fingerprints}
    assert len(unique) >= 2


def test_surrender_placement_counts_the_living() -> None:
    adapter, _loaded, _catalog = _boot({"scenario.surrender_at_stage": "1-1"})
    _until(adapter, lambda row: row.phase is Phase.PLANNING and row.stage is not None)
    alive = adapter.observe().state.players_alive
    result = adapter.execute(
        _intent(
            adapter.observe().state,
            SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone"),
        )
    )
    assert result.status == "EXECUTED"
    finished = adapter.match_result()
    assert isinstance(finished, MatchResult)
    assert finished.match_end_reason is MatchEndReason.SURRENDERED
    assert finished.placement == alive


def test_elimination_when_damage_exceeds_hp() -> None:
    adapter, _loaded, _catalog = _boot({"simulator.combat.base_damage_by_stage": {"1": 200}})
    _until(adapter, lambda row: row.phase is Phase.GAME_OVER)
    finished = adapter.match_result()
    assert isinstance(finished, MatchResult)
    assert finished.match_end_reason is MatchEndReason.ELIMINATED
    assert finished.placement is not None


def test_schedule_end_ranks_the_agent_first_on_a_tie(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import shutil

    root = tmp_path / "fixture_mini"
    shutil.copytree(_MINI, root)
    (root / "round_schedule.yaml").write_text(
        'rounds:\n  - {stage: "1-1", kind: CAROUSEL}\n',
        encoding="utf-8",
    )
    catalog = load_local(
        root, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=False
    )
    loaded = load("test", _SHORT)
    adapter = SimulatorAdapter(loaded.config, catalog)
    adapter.open(AdapterContext(session_id="ses_20260101000000_win", config_hash="h"))
    adapter.start_match(3)
    _until(adapter, lambda row: row.phase is Phase.GAME_OVER)
    finished = adapter.match_result()
    assert isinstance(finished, MatchResult)
    assert finished.match_end_reason is MatchEndReason.VICTORY
    assert finished.placement == 1


def test_fault_profiles() -> None:
    frozen, _loaded, _catalog = _boot(
        {
            "simulator.fault_injection.enabled": True,
            "simulator.fault_injection.profile": "frozen_state",
        }
    )
    before = frozen.observe().state.state_hash
    frozen.tick(5)
    assert frozen.observe().state.state_hash == before
    weak, _b, _c = _boot(
        {
            "simulator.fault_injection.enabled": True,
            "simulator.fault_injection.profile": "weak_fields",
        }
    )
    state = weak.observe().state
    assert state.gold is None and state.hp is None and state.level is None
    assert state.readings["gold"].weak is True
    assert state.readings["gold"].confidence == 0.0
    reject, _d, _e = _boot(
        {
            "simulator.fault_injection.enabled": True,
            "simulator.fault_injection.profile": "reject_actions",
        }
    )
    outcome = reject.execute(
        _intent(reject.observe().state, NoopParams(type=ActionType.NOOP, reason_code="x"))
    )
    assert outcome.status == "REJECTED"
    broken, _f, _g = _boot(
        {
            "simulator.fault_injection.enabled": True,
            "simulator.fault_injection.profile": "break_invariant",
        }
    )
    with pytest.raises(TftError) as caught:
        broken.tick()
    assert caught.value.code is ErrorCode.SIM_INVARIANT_BROKEN


def test_fault_profile_ignored_outside_test_environment() -> None:
    from tft_automation.shared.enums import EnvironmentName
    from tft_automation.simulator.faults import fault_profile

    assert (
        fault_profile(environment=EnvironmentName.SIM, enabled=True, profile="reject_actions")
        is None
    )
    assert fault_profile(environment=EnvironmentName.TEST, enabled=True, profile=None) is None
    assert fault_profile(environment=EnvironmentName.TEST, enabled=True, profile="nope") is None
    assert (
        fault_profile(environment=EnvironmentName.TEST, enabled=False, profile="frozen_state")
        is None
    )


@given(actions=st.lists(st.integers(min_value=0, max_value=7), min_size=1, max_size=24))
@settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
def test_property_invariants_hold_after_random_actions(actions: list[int]) -> None:
    adapter, _loaded, _catalog = _boot()
    engine = adapter._engine  # property probe of match invariants
    assert engine is not None
    assert collect_problems(engine.state, engine.context) == []
    for kind in actions:
        state = adapter.observe().state
        _assert_visible(state)
        assert collect_problems(engine.state, engine.context) == []
        if state.phase is Phase.GAME_OVER:
            break
        if kind == 0:
            adapter.tick()
        elif kind == 1:
            adapter.execute(
                _intent(
                    state,
                    BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=kind % 5),
                )
            )
        elif kind == 2:
            adapter.execute(
                _intent(
                    state,
                    PlaceUnitParams(
                        type=ActionType.PLACE_UNIT,
                        unit_id="missing",
                        to=BoardPos(zone="board", row="A", col=1),
                    ),
                )
            )
        elif kind == 3:
            adapter.execute(
                _intent(
                    state,
                    SelectAugmentParams(type=ActionType.SELECT_AUGMENT, index=kind % 3),
                )
            )
        elif kind == 4:
            adapter.execute(
                _intent(
                    state,
                    PickCarouselParams(type=ActionType.PICK_CAROUSEL, option_index=kind % 4),
                )
            )
        elif kind == 5:
            adapter.execute(
                _intent(
                    state, SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone")
                )
            )
        elif kind == 6:
            adapter.execute(
                _intent(state, NoopParams(type=ActionType.NOOP, reason_code="property"))
            )
        else:
            adapter.tick()
        assert collect_problems(engine.state, engine.context) == []
        _assert_visible(adapter.observe().state)


def _assert_visible(state: GameState) -> None:
    GameState.model_validate(state.model_dump())
    ids = [unit.unit_id for unit in state.board]
    ids.extend(unit.unit_id for unit in state.bench if unit is not None)
    assert len(ids) == len(set(ids))
    if state.gold is not None:
        assert state.gold >= 0
    if state.level is not None:
        assert len(state.board) <= state.level
    if state.readings and "gold" in state.readings and not state.readings["gold"].weak:
        _assert_strong_readings(state)


def _assert_strong_readings(state: GameState) -> None:
    assert state.readings
    for key in ("gold", "hp", "level", "phase"):
        reading = state.readings[key]
        assert reading.confidence == 1.0
        assert reading.weak is False


def _comparable(result: MatchResult) -> dict[str, object]:
    payload = result.model_dump(mode="json")
    payload.pop("started_at")
    payload.pop("ended_at")
    for row in payload["timeline"]:
        row.pop("ts")
    return payload


def _state_fingerprint(state: GameState) -> dict[str, object]:
    payload = state.model_dump(mode="json")
    payload.pop("ts")
    payload.pop("session_id")
    payload.pop("match_id")
    return payload


def _scripted(seed: int) -> MatchResult:
    return _scripted_pair(seed)[0]


def _scripted_pair(seed: int) -> tuple[MatchResult, GameState]:
    adapter, loaded, catalog = _boot()
    adapter.start_match(seed)
    result = run_scripted_match(adapter, loaded.config, catalog)
    return result, adapter.observe().state


def _boot(extra: dict[str, object] | None = None) -> tuple[SimulatorAdapter, object, object]:
    overrides = dict(_SHORT)
    if extra:
        overrides.update(extra)
    loaded = load("test", overrides)
    catalog = load_catalog(loaded.config.data_catalog, CODE_ROOT)
    adapter = SimulatorAdapter(loaded.config, catalog)
    adapter.open(
        AdapterContext(session_id="ses_20260101000000_mat", config_hash=loaded.config_hash)
    )
    adapter.start_match(4)
    return adapter, loaded, catalog


def _until(adapter: SimulatorAdapter, pred) -> GameState:  # type: ignore[no-untyped-def]
    for _ in range(800):
        state = adapter.observe().state
        if pred(state):
            return state
        adapter.tick()
    raise AssertionError("timed out")


_SEQ = 0


def _intent(state: GameState, params) -> ActionIntent:  # type: ignore[no-untyped-def]
    global _SEQ
    _SEQ += 1
    return ActionIntent(
        intent_id=f"{state.match_id}_i{_SEQ:04d}",
        params=params,
        source_module=SourceModule.GAMEPLAY_SCENARIO,
        priority=40,
        created_tick=state.tick,
        expires_tick=state.tick + 30,
        based_on_state_hash=state.state_hash,
        reason_code="match",
    )

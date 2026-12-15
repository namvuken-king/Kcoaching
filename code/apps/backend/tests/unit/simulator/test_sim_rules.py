"""Shop, economy, items, combat formula, carousel, and invalid actions."""

import pytest
from tests.support import CODE_ROOT, load

from tft_automation.app_logging.logger import EventLogger
from tft_automation.app_logging.options import LoggerOptions
from tft_automation.app_logging.sinks.memory import InMemorySink
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.shared.contracts.wiring import AdapterContext
from tft_automation.shared.enums import ActionType, ErrorCode, Phase, SourceModule
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.actions import (
    ActionIntent,
    BuyChampionParams,
    BuyXpParams,
    EquipItemParams,
    PickCarouselParams,
    PickItemChoiceParams,
    PlaceUnitParams,
    RerollShopParams,
    SelectAugmentParams,
    SellChampionParams,
    SurrenderParams,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.units import BoardPos
from tft_automation.simulator.adapter import SimulatorAdapter
from tft_automation.simulator.clock import Clock
from tft_automation.simulator.rules.combat import effective_item_count, raw_unit_power
from tft_automation.simulator.rules.economy import grant_xp, income_amount
from tft_automation.simulator.rules.units import merge_player, spawn_unit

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


def test_interest_and_level_use_catalog_numbers() -> None:
    adapter, _loaded, catalog = _boot()
    rules = catalog.economy_rules()
    assert income_amount(0, 0, rules) - rules.base_income == 0
    assert income_amount(9, 0, rules) - rules.base_income == 0
    assert income_amount(10, 0, rules) - rules.base_income == 1
    assert income_amount(50, 0, rules) - rules.base_income == 5
    assert income_amount(60, 0, rules) - rules.base_income == 5
    assert income_amount(0, 2, rules) - rules.base_income == rules.streak_gold[1]
    engine = adapter._engine
    assert engine is not None
    player = engine.state.players[0]
    before = player.level
    grant_xp(engine.state, engine.context, player, rules.xp_per_buy)
    assert player.level == before + 1
    assert player.xp == 0


def test_combat_formula_and_effect_groups() -> None:
    _adapter, _loaded, catalog = _boot()
    assert raw_unit_power(10, 1.8, 0.08, 2, 1.25) == pytest.approx(26.1)
    assert effective_item_count(["i_rage", "i_shiv"], catalog) == 1
    assert effective_item_count(["i_rage", "i_rod"], catalog) == 2
    assert effective_item_count([], catalog) == 0


def test_buy_place_sell_reroll_and_xp() -> None:
    adapter, loaded, catalog = _boot()
    state = _until(adapter, lambda row: row.phase is Phase.PLANNING and row.stage is not None)
    assert state.players_alive == loaded.config.simulator.bot_count + 1
    assert state.readings
    assert state.readings["gold"].confidence == 1.0
    assert state.readings["gold"].weak is False
    assert state.readings["hp"].weak is False
    assert state.readings["level"].weak is False
    assert len(state.shop) == catalog.economy_rules().shop_size
    assert len(state.bench) == catalog.economy_rules().bench_size
    bought = _exec(adapter, BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0))
    assert bought.status == "EXECUTED"
    assert bought.effect is not None and bought.effect.gold_delta is not None
    assert bought.effect.gold_delta < 0
    placed = _until(adapter, lambda row: any(slot is not None for slot in row.bench))
    unit = next(slot for slot in placed.bench if slot is not None)
    _exec(
        adapter,
        PlaceUnitParams(
            type=ActionType.PLACE_UNIT,
            unit_id=unit.unit_id,
            to=BoardPos(zone="board", row="A", col=1),
        ),
    )
    on_board = adapter.observe().state
    assert len(on_board.board) == 1
    assert on_board.board[0].position.zone == "board"
    rerolled = _exec(adapter, RerollShopParams(type=ActionType.REROLL_SHOP))
    assert rerolled.status == "EXECUTED"
    leveled = _exec(adapter, BuyXpParams(type=ActionType.BUY_XP))
    assert leveled.status == "EXECUTED"
    assert adapter.observe().state.level == 4
    sold = _exec(adapter, SellChampionParams(type=ActionType.SELL_CHAMPION, unit_id=unit.unit_id))
    assert sold.status == "EXECUTED"
    assert adapter.observe().state.board == ()


def test_merge_three_copies_into_two_star() -> None:
    adapter, _loaded, _catalog = _boot()
    _until(adapter, lambda row: row.phase is Phase.PLANNING)
    engine = adapter._engine
    assert engine is not None
    for index in range(3):
        spawn_unit(engine.state, "c_bramble", zone="bench", bench_index=index)
    merge_player(engine.state, engine.context)
    stars = [unit.star for unit in engine.state.players[0].units if unit.champion_id == "c_bramble"]
    assert stars == [2]


def test_board_full_and_unknown_actions_are_rejected() -> None:
    adapter, _loaded, _catalog = _boot()
    state = _until(adapter, lambda row: row.phase is Phase.PLANNING and row.stage is not None)
    engine = adapter._engine
    assert engine is not None
    for _index, row in enumerate("ABC"):
        spawn_unit(engine.state, "c_flint", zone="board", row=row, col=1)
    spawned = spawn_unit(engine.state, "c_oak", zone="bench", bench_index=0)
    rejected = _exec(
        adapter,
        PlaceUnitParams(
            type=ActionType.PLACE_UNIT,
            unit_id=spawned.unit_id,
            to=BoardPos(zone="board", row="D", col=1),
        ),
    )
    assert rejected.status == "REJECTED"
    assert rejected.error_code is ErrorCode.INTENT_REJECTED_PRECONDITION
    missing = _exec(adapter, SellChampionParams(type=ActionType.SELL_CHAMPION, unit_id="missing"))
    assert missing.status == "REJECTED"
    early = _exec(adapter, SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone"))
    assert early.status == "REJECTED"
    stale = _intent(state, BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0))
    stale = stale.model_copy(update={"based_on_state_hash": "0" * 64, "intent_id": "stale"})
    assert adapter.execute(stale).error_code is ErrorCode.INTENT_REJECTED_STALE
    assert state.stage is not None


def test_carousel_item_select_and_augment_offer() -> None:
    adapter, _loaded, _catalog = _boot()
    item_state = _until(adapter, lambda row: len(row.item_choices) > 0)
    picked = _exec(
        adapter,
        PickItemChoiceParams(type=ActionType.PICK_ITEM_CHOICE, option_index=0),
    )
    assert picked.status == "EXECUTED"
    assert any(
        item.item_id == item_state.item_choices[0].item_id for item in adapter.observe().state.items
    )
    carousel = _until(
        adapter, lambda row: row.phase is Phase.CAROUSEL and len(row.carousel_options) > 0
    )
    assert len(carousel.carousel_options) == 4
    assert (
        _exec(adapter, PickCarouselParams(type=ActionType.PICK_CAROUSEL, option_index=0)).status
        == "EXECUTED"
    )
    offered = _until(adapter, lambda row: row.phase is Phase.AUGMENT_SELECT)
    assert len(offered.offered_augments) == 3
    chosen = _exec(adapter, SelectAugmentParams(type=ActionType.SELECT_AUGMENT, index=0))
    assert chosen.status == "EXECUTED"
    assert adapter.observe().state.chosen_augments == (offered.offered_augments[0].augment_id,)


def test_augment_timeout_is_deterministic() -> None:
    first = _chosen_by_timeout(11)
    second = _chosen_by_timeout(11)
    assert first == second
    assert first


def test_equip_crafts_recipe() -> None:
    adapter, _loaded, _catalog = _boot()
    _until(
        adapter,
        lambda row: (
            row.phase is Phase.PLANNING and row.stage is not None and row.stage.label == "1-1"
        ),
    )
    _exec(adapter, BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0))
    holding = adapter.observe().state
    unit = next(slot for slot in holding.bench if slot is not None)
    tray = next(item for item in holding.items if item.holder_unit_id is None)
    _exec(
        adapter,
        PlaceUnitParams(
            type=ActionType.PLACE_UNIT,
            unit_id=unit.unit_id,
            to=BoardPos(zone="board", row="B", col=2),
        ),
    )
    _exec(
        adapter,
        EquipItemParams(
            type=ActionType.EQUIP_ITEM,
            item_instance_id=tray.item_instance_id,
            unit_id=unit.unit_id,
        ),
    )
    _until(
        adapter,
        lambda row: (
            row.stage is not None and row.stage.label == "1-2" and row.phase is Phase.PLANNING
        ),
    )
    bow = next(
        item
        for item in adapter.observe().state.items
        if item.holder_unit_id is None and item.item_id == "i_bow"
    )
    _exec(
        adapter,
        EquipItemParams(
            type=ActionType.EQUIP_ITEM, item_instance_id=bow.item_instance_id, unit_id=unit.unit_id
        ),
    )
    assert any(item.item_id == "i_rage" for item in adapter.observe().state.items)


def test_pool_exhaustion_is_logged_and_non_negative() -> None:
    sink = InMemorySink()
    adapter, loaded, _catalog = _boot(logger_sink=sink, loaded_out=True)
    engine = adapter._engine
    assert engine is not None
    for champion_id in engine.state.pool:
        engine.state.pool[champion_id] = 0
    _until(adapter, lambda row: row.phase is Phase.PLANNING)
    assert all(slot is None for slot in adapter.observe().state.shop)
    assert all(left >= 0 for left in engine.state.pool.values())
    assert any(event.type is EventType.POOL_EXHAUSTED for event in sink.snapshot())
    assert loaded.config.simulator.fault_injection.enabled is False


def test_clock_intervals_follow_mode() -> None:
    slept: list[float] = []
    realtime = Clock(
        tick_rate_hz=10, clock_mode="realtime", speed_multiplier=1.0, sleeper=slept.append
    )
    realtime.advance()
    accelerated = Clock(
        tick_rate_hz=10, clock_mode="accelerated", speed_multiplier=100.0, sleeper=slept.append
    )
    accelerated.advance()
    assert slept == pytest.approx([0.1, 0.001])
    quiet = Clock(tick_rate_hz=10, clock_mode="accelerated", speed_multiplier=100.0, sleeper=None)
    quiet.advance()
    assert quiet.iso_at(0).endswith("+00:00")


def test_lifecycle_signals() -> None:
    adapter, _loaded, _catalog = _boot()
    assert adapter.observe().state.phase is Phase.LOBBY
    assert adapter.match_lifecycle().poll() == ()
    adapter.tick()
    assert adapter.match_lifecycle().poll() == ("MATCH_FOUND",)
    adapter.tick()
    assert "MATCH_LOADED" in adapter.match_lifecycle().poll()


def _boot(
    extra: dict[str, object] | None = None,
    *,
    logger_sink: InMemorySink | None = None,
    loaded_out: bool = False,
) -> tuple[SimulatorAdapter, object, object]:
    overrides = dict(_SHORT)
    if extra:
        overrides.update(extra)
    loaded = load("test", overrides)
    catalog = load_catalog(loaded.config.data_catalog, CODE_ROOT)
    logger = None
    if logger_sink is not None:
        logger = EventLogger(
            [logger_sink],
            LoggerOptions.from_section(loaded.config.logging),
            module="simulator",
            console=logger_sink,
        )
    adapter = SimulatorAdapter(loaded.config, catalog, logger=logger)
    adapter.open(
        AdapterContext(session_id="ses_20260101000000_unit", config_hash=loaded.config_hash)
    )
    adapter.start_match(7)
    if loaded_out:
        return adapter, loaded, catalog
    return adapter, loaded, catalog


def _until(adapter: SimulatorAdapter, pred) -> GameState:  # type: ignore[no-untyped-def]
    for _ in range(800):
        state = adapter.observe().state
        if pred(state):
            return state
        adapter.tick()
    raise AssertionError("timed out waiting for a phase")


def _exec(adapter: SimulatorAdapter, params) -> object:  # type: ignore[no-untyped-def]
    state = adapter.observe().state
    result = adapter.execute(_intent(state, params))
    return result


_SEQ = 0


def _intent(state: GameState, params) -> ActionIntent:  # type: ignore[no-untyped-def]
    global _SEQ
    _SEQ += 1
    return ActionIntent(
        intent_id=f"{state.match_id}_i{_SEQ:04d}",
        params=params,
        source_module=SourceModule.RESOURCE_MANAGEMENT,
        priority=40,
        created_tick=state.tick,
        expires_tick=state.tick + 30,
        based_on_state_hash=state.state_hash,
        reason_code="unit",
    )


def _chosen_by_timeout(seed: int) -> str:
    overrides = dict(_SHORT)
    overrides["session.seed_start"] = seed
    loaded = load("test", overrides)
    catalog = load_catalog(loaded.config.data_catalog, CODE_ROOT)
    adapter = SimulatorAdapter(loaded.config, catalog)
    adapter.open(
        AdapterContext(session_id="ses_20260101000000_aug", config_hash=loaded.config_hash)
    )
    adapter.start_match(seed)
    _until(adapter, lambda row: row.phase is Phase.AUGMENT_SELECT)
    _until(adapter, lambda row: row.phase is not Phase.AUGMENT_SELECT)
    chosen = adapter.observe().state.chosen_augments
    assert chosen
    return chosen[0]

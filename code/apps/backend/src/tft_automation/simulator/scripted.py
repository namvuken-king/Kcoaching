"""One hand-scripted match: buy, place, augment, carousel, item-select, surrender.

Priorities are the DATA_FLOW §2.2 defaults. TODO(OQ-03): scenario files own them in P3.
"""

from typing import Literal

from tft_automation.config.schema_app import AppConfig
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.enums import ActionType, ErrorCode, Phase, SourceModule
from tft_automation.shared.errors import TftError, error_class_for
from tft_automation.shared.models.actions import (
    ActionIntent,
    BuyChampionParams,
    EquipItemParams,
    IntentParams,
    PickCarouselParams,
    PickItemChoiceParams,
    PlaceUnitParams,
    SelectAugmentParams,
    SurrenderParams,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.results import MatchResult
from tft_automation.shared.models.units import BoardPos
from tft_automation.shared.stage import compare_stage_labels
from tft_automation.simulator.adapter import SimulatorAdapter

_PRIORITY: dict[ActionType, int] = {
    ActionType.SURRENDER: 100,
    ActionType.SELECT_AUGMENT: 90,
    ActionType.PICK_CAROUSEL: 60,
    ActionType.PICK_ITEM_CHOICE: 60,
    ActionType.EQUIP_ITEM: 50,
    ActionType.BUY_CHAMPION: 40,
    ActionType.PLACE_UNIT: 40,
}
_SOURCE: dict[ActionType, SourceModule] = {
    ActionType.SURRENDER: SourceModule.GAMEPLAY_SCENARIO,
    ActionType.SELECT_AUGMENT: SourceModule.AUGMENT_SELECTION,
    ActionType.PICK_CAROUSEL: SourceModule.ITEM_MANAGEMENT,
    ActionType.PICK_ITEM_CHOICE: SourceModule.ITEM_MANAGEMENT,
    ActionType.EQUIP_ITEM: SourceModule.ITEM_MANAGEMENT,
    ActionType.BUY_CHAMPION: SourceModule.RESOURCE_MANAGEMENT,
    ActionType.PLACE_UNIT: SourceModule.RESOURCE_MANAGEMENT,
}
_Row = Literal["A", "B", "C", "D"]
_Col = Literal[1, 2, 3, 4, 5, 6, 7]
_ROWS: tuple[_Row, ...] = ("A", "B", "C", "D")
_COLS: tuple[_Col, ...] = (1, 2, 3, 4, 5, 6, 7)


def tick_budget(config: AppConfig, catalog: LocalCatalog) -> int:
    """Upper bound on ticks for one pass through the loaded round schedule."""
    sim = config.simulator
    rules = catalog.economy_rules()
    per_round = (
        sim.planning_seconds
        + sim.combat_seconds
        + sim.carousel_seconds
        + sim.augment_select_seconds
        + rules.item_select_seconds
    ) * sim.tick_rate_hz
    rounds = len(catalog.round_schedule())
    return sim.queue_ticks + sim.load_ticks + rounds * per_round + per_round


def run_scripted_match(
    adapter: SimulatorAdapter,
    config: AppConfig,
    catalog: LocalCatalog,
) -> MatchResult:
    """Play until the match ends. The script never calls the system random module."""
    limit = tick_budget(config, catalog)
    rules = catalog.economy_rules()
    ttl = config.action.intent_ttl_ticks
    seq = 0
    for _ in range(limit):
        state = adapter.observe().state
        if state.phase is Phase.GAME_OVER:
            break
        params = choose_action(state, config.scenario.surrender_at_stage, rules.max_items_per_unit)
        if params is None:
            adapter.tick()
            continue
        seq += 1
        intent = _intent(state, seq, params, ttl)
        result = adapter.execute(intent)
        if result.status != "EXECUTED":
            adapter.tick()
    finished = adapter.match_result()
    if not isinstance(finished, MatchResult):
        code = ErrorCode.SIM_INVARIANT_BROKEN
        raise TftError(
            code,
            error_class_for(code),
            {"ticks": limit},
            message="scripted match did not finish",
        )
    return finished


def choose_action(
    state: GameState,
    surrender_at: str | None,
    max_items: int,
) -> IntentParams | None:
    if state.phase is Phase.AUGMENT_SELECT and state.offered_augments:
        return SelectAugmentParams(type=ActionType.SELECT_AUGMENT, index=0)
    if state.phase is Phase.CAROUSEL and state.carousel_options:
        return PickCarouselParams(type=ActionType.PICK_CAROUSEL, option_index=0)
    if state.item_choices:
        return PickItemChoiceParams(type=ActionType.PICK_ITEM_CHOICE, option_index=0)
    if _ready_to_surrender(state, surrender_at):
        return SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone")
    if state.phase is not Phase.PLANNING:
        return None
    equipped = _equip(state, max_items)
    if equipped is not None:
        return equipped
    placed = _place(state)
    if placed is not None:
        return placed
    return _buy(state)


def _ready_to_surrender(state: GameState, surrender_at: str | None) -> bool:
    if surrender_at is None or state.stage is None:
        return False
    return compare_stage_labels(state.stage.label, surrender_at) >= 0


def _equip(state: GameState, max_items: int) -> EquipItemParams | None:
    tray = next((item for item in state.items if item.holder_unit_id is None), None)
    if tray is None:
        return None
    for unit in state.board:
        if len(unit.item_ids) < max_items:
            return EquipItemParams(
                type=ActionType.EQUIP_ITEM,
                item_instance_id=tray.item_instance_id,
                unit_id=unit.unit_id,
            )
    return None


def _place(state: GameState) -> PlaceUnitParams | None:
    if state.level is None or len(state.board) >= state.level:
        return None
    unit = next((slot for slot in state.bench if slot is not None), None)
    if unit is None:
        return None
    occupied = set()
    for placed in state.board:
        if placed.position.zone == "board":
            occupied.add((placed.position.row, placed.position.col))
    for row in _ROWS:
        for col in _COLS:
            if (row, col) not in occupied:
                return PlaceUnitParams(
                    type=ActionType.PLACE_UNIT,
                    unit_id=unit.unit_id,
                    to=BoardPos(zone="board", row=row, col=col),
                )
    return None


def _buy(state: GameState) -> BuyChampionParams | None:
    if state.gold is None or not any(slot is None for slot in state.bench):
        return None
    for slot in state.shop:
        if slot is not None and slot.cost <= state.gold:
            return BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=slot.slot)
    return None


def _intent(state: GameState, seq: int, params: IntentParams, ttl: int) -> ActionIntent:
    kind = params.type
    return ActionIntent(
        intent_id=f"{state.match_id}_i{seq:04d}",
        params=params,
        source_module=_SOURCE[kind],
        priority=_PRIORITY[kind],
        created_tick=state.tick,
        expires_tick=state.tick + ttl,
        based_on_state_hash=state.state_hash,
        reason_code="scripted_match",
        reason_text="",
    )


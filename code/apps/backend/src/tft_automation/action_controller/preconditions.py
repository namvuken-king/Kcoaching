"""Gold and slot projection. Costs come from the shop or from intent.scores."""

from dataclasses import dataclass

from tft_automation.action_controller.conflicts import cell_key
from tft_automation.shared.enums import Phase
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
from tft_automation.shared.models.units import BenchSlot, BoardPos, ShopSlot, UnitInstance


@dataclass
class Budget:
    """Projected resources for one submit, walked in priority order."""

    gold: int | None
    bench_free: int | None
    board_count: int
    level: int | None
    cells: set[str]
    used_units: set[str]

    @staticmethod
    def from_state(state: GameState) -> "Budget":
        occupied = [unit for unit in state.bench if unit is not None]
        free = None if not state.bench else len(state.bench) - len(occupied)
        cells = {cell_key(unit.position) for unit in state.board}
        return Budget(
            gold=state.gold,
            bench_free=free,
            board_count=len(state.board),
            level=state.level,
            cells=cells,
            used_units=set(),
        )


def rejection(intent: ActionIntent, state: GameState, budget: Budget) -> str | None:
    """Return a precondition detail, or None when the intent can be committed."""
    params = intent.params
    if isinstance(params, BuyChampionParams):
        return _buy(state, budget, params.shop_slot)
    if isinstance(params, BuyXpParams | RerollShopParams):
        return _spend(intent, budget)
    if isinstance(params, SellChampionParams):
        return _sell(state, params.unit_id, budget)
    if isinstance(params, PlaceUnitParams):
        return _place(state, budget, params)
    if isinstance(params, EquipItemParams):
        return _equip(state, params)
    if isinstance(params, SelectAugmentParams):
        return _index(tuple(offer.index for offer in state.offered_augments), params.index)
    if isinstance(params, PickCarouselParams):
        return _index(tuple(option.index for option in state.carousel_options), params.option_index)
    if isinstance(params, PickItemChoiceParams):
        return _index(tuple(choice.index for choice in state.item_choices), params.option_index)
    if isinstance(params, SurrenderParams):
        return _surrender(state)
    return None


def commit(intent: ActionIntent, state: GameState, budget: Budget) -> None:
    """Apply a projected effect so the next intent sees the remaining gold and slots."""
    params = intent.params
    if isinstance(params, BuyChampionParams):
        _take_gold(budget, _shop_cost(state, params.shop_slot))
        if budget.bench_free is not None:
            budget.bench_free -= 1
        return
    if isinstance(params, BuyXpParams | RerollShopParams):
        _take_gold(budget, _score_cost(intent))
        return
    if isinstance(params, SellChampionParams):
        _free_unit(state, budget, params.unit_id)
        _add_gold(budget, _score_cost(intent))
        return
    if isinstance(params, PlaceUnitParams):
        _commit_place(state, budget, params)
        return
    if isinstance(params, EquipItemParams):
        budget.used_units.add(params.item_instance_id)


def _buy(state: GameState, budget: Budget, slot: int) -> str | None:
    if _shop(state, slot) is None:
        return "shop_slot"
    cost = _shop_cost(state, slot)
    if budget.gold is not None and cost is not None and budget.gold < cost:
        return "gold"
    if budget.bench_free is not None and budget.bench_free <= 0:
        return "bench"
    return None


def _spend(intent: ActionIntent, budget: Budget) -> str | None:
    cost = _score_cost(intent)
    if cost is None:
        return None if budget.gold is None else "gold_cost"
    if budget.gold is not None and budget.gold < cost:
        return "gold"
    return None


def _sell(state: GameState, unit_id: str, budget: Budget) -> str | None:
    if unit_id in budget.used_units or _unit(state, unit_id) is None:
        return "unit"
    return None


def _place(state: GameState, budget: Budget, params: PlaceUnitParams) -> str | None:
    unit = _unit(state, params.unit_id)
    if unit is None or params.unit_id in budget.used_units:
        return "unit"
    key = cell_key(params.to)
    if key in budget.cells and not _same_cell(unit, params.to):
        return "cell"
    from_bench = isinstance(unit.position, BenchSlot)
    to_board = isinstance(params.to, BoardPos)
    if from_bench and to_board and budget.level is not None and budget.board_count >= budget.level:
        return "board"
    return None


def _equip(state: GameState, params: EquipItemParams) -> str | None:
    owned = any(item.item_instance_id == params.item_instance_id for item in state.items)
    if not owned or _unit(state, params.unit_id) is None:
        return "item"
    return None


def _index(indexes: tuple[int, ...], chosen: int) -> str | None:
    if not indexes or chosen not in indexes:
        return "index"
    return None


def _surrender(state: GameState) -> str | None:
    if state.phase is Phase.GAME_OVER:
        return "ended"
    if state.hp is not None and state.hp <= 0:
        return "eliminated"
    return None


def _commit_place(state: GameState, budget: Budget, params: PlaceUnitParams) -> None:
    unit = _unit(state, params.unit_id)
    budget.used_units.add(params.unit_id)
    budget.cells.add(cell_key(params.to))
    if unit is None or not isinstance(unit.position, BenchSlot):
        return
    if isinstance(params.to, BoardPos):
        budget.board_count += 1
        if budget.bench_free is not None:
            budget.bench_free += 1


def _free_unit(state: GameState, budget: Budget, unit_id: str) -> None:
    unit = _unit(state, unit_id)
    budget.used_units.add(unit_id)
    if unit is None:
        return
    if isinstance(unit.position, BenchSlot) and budget.bench_free is not None:
        budget.bench_free += 1
    if isinstance(unit.position, BoardPos):
        budget.board_count = max(0, budget.board_count - 1)
        budget.cells.discard(cell_key(unit.position))


def _shop(state: GameState, slot: int) -> ShopSlot | None:
    for entry in state.shop:
        if entry is not None and entry.slot == slot:
            return entry
    return None


def _shop_cost(state: GameState, slot: int) -> int | None:
    found = _shop(state, slot)
    if found is None:
        return None
    return found.cost


def _score_cost(intent: ActionIntent) -> int | None:
    if intent.scores is None or "gold_cost" not in intent.scores:
        return None
    return int(intent.scores["gold_cost"])


def _take_gold(budget: Budget, cost: int | None) -> None:
    if budget.gold is not None and cost is not None:
        budget.gold -= cost


def _add_gold(budget: Budget, gain: int | None) -> None:
    if budget.gold is not None and gain is not None:
        budget.gold += gain


def _unit(state: GameState, unit_id: str) -> UnitInstance | None:
    for board_unit in state.board:
        if board_unit.unit_id == unit_id:
            return board_unit
    for bench_unit in state.bench:
        if bench_unit is not None and bench_unit.unit_id == unit_id:
            return bench_unit
    return None


def _same_cell(unit: UnitInstance, target: BoardPos | BenchSlot) -> bool:
    return cell_key(unit.position) == cell_key(target)

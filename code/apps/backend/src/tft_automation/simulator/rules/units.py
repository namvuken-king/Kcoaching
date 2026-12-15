"""Bench, board, star merge, and sell.

Board geometry (rows A-D, columns 1-7) is fixed TFT law — see MODULE_SPEC §11.4.
"""

from tft_automation.shared.enums import ActionType
from tft_automation.shared.models.units import BenchSlot, BoardPos
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.outcome import Attempt, accept, reject, require_phase
from tft_automation.simulator.state import MatchState, PlayerState, UnitState
from tft_automation.simulator.support import (
    agent,
    board_units,
    find_unit,
    fresh_unit_id,
    held_items,
    note_action,
)

_ROWS = frozenset({"A", "B", "C", "D"})
_COLS = frozenset({1, 2, 3, 4, 5, 6, 7})


def free_bench(state: MatchState, bench_size: int) -> int | None:
    used = {unit.bench_index for unit in agent(state).units if unit.zone == "bench"}
    for index in range(bench_size):
        if index not in used:
            return index
    return None


def spawn_unit(
    state: MatchState,
    champion_id: str,
    *,
    zone: str,
    bench_index: int = -1,
    row: str = "",
    col: int = 0,
    star: int = 1,
) -> UnitState:
    unit = UnitState(fresh_unit_id(state), champion_id, star, zone, row, col, bench_index)
    agent(state).units.append(unit)
    return unit


def merge_player(state: MatchState, ctx: SimContext) -> None:
    """Three copies of the same champion and star become the next star. Stops at ★3."""
    rules = ctx.catalog.economy_rules()
    player = agent(state)
    while True:
        groups: dict[tuple[str, int], list[UnitState]] = {}
        for unit in player.units:
            if unit.star >= 3:
                continue
            groups.setdefault((unit.champion_id, unit.star), []).append(unit)
        progressed = False
        for (champion_id, star), group in groups.items():
            if len(group) < rules.copies_per_star:
                continue
            chunk = group[: rules.copies_per_star]
            carried = [item for unit in chunk for item in held_items(state, unit.unit_id)]
            for unit in chunk:
                player.units.remove(unit)
            primary = chunk[0]
            created = spawn_unit(
                state,
                champion_id,
                zone=primary.zone,
                bench_index=primary.bench_index,
                row=primary.row,
                col=primary.col,
                star=star + 1,
            )
            for index, item in enumerate(carried):
                item.holder_unit_id = created.unit_id if index < rules.max_items_per_unit else None
            progressed = True
            break
        if not progressed:
            return


def place_unit(
    state: MatchState,
    ctx: SimContext,
    unit_id: str,
    target: BoardPos | BenchSlot,
) -> Attempt:
    blocked = require_phase(state, "PLAN")
    if blocked is not None:
        return blocked
    player = agent(state)
    unit = find_unit(player, unit_id)
    if unit is None:
        return reject("unit is missing")
    if target.zone == "board":
        return _to_board(state, unit, target)
    return _to_bench(state, ctx, unit, target)


def sell_unit(state: MatchState, ctx: SimContext, unit_id: str) -> Attempt:
    blocked = require_phase(state, "PLAN")
    if blocked is not None:
        return blocked
    player = agent(state)
    unit = find_unit(player, unit_id)
    if unit is None:
        return reject("unit is missing")
    champ = ctx.catalog.champion(unit.champion_id)
    if champ is None:
        return reject("champion is missing from the catalog")
    rules = ctx.catalog.economy_rules()
    copies = rules.copies_per_star ** (unit.star - 1)
    refund = rules.sell_gold_by_cost[champ.cost] * copies
    state.pool[unit.champion_id] = state.pool.get(unit.champion_id, 0) + copies
    for item in held_items(state, unit.unit_id):
        item.holder_unit_id = None
    player.units.remove(unit)
    player.gold += refund
    note_action(state, ActionType.SELL_CHAMPION)
    return accept(refund)


def _to_board(state: MatchState, unit: UnitState, target: BoardPos) -> Attempt:
    if target.row not in _ROWS or target.col not in _COLS:
        return reject("board cell is outside rows A-D and columns 1-7")
    player = agent(state)
    occupant = _occupant_board(player, target.row, target.col)
    from_bench = unit.zone == "bench"
    if from_bench and occupant is None and len(board_units(player)) >= player.level:
        return reject("board is full for this level")
    if occupant is not None and occupant.unit_id != unit.unit_id:
        occupant.zone = unit.zone
        occupant.row = unit.row
        occupant.col = unit.col
        occupant.bench_index = unit.bench_index
    unit.zone = "board"
    unit.row = target.row
    unit.col = target.col
    unit.bench_index = -1
    note_action(state, ActionType.PLACE_UNIT)
    return accept()


def _to_bench(state: MatchState, ctx: SimContext, unit: UnitState, target: BenchSlot) -> Attempt:
    rules = ctx.catalog.economy_rules()
    if target.index >= rules.bench_size:
        return reject("bench index is outside the bench")
    player = agent(state)
    occupant = _occupant_bench(player, target.index)
    if occupant is not None and occupant.unit_id != unit.unit_id:
        occupant.zone = unit.zone
        occupant.row = unit.row
        occupant.col = unit.col
        occupant.bench_index = unit.bench_index
    unit.zone = "bench"
    unit.bench_index = target.index
    unit.row = ""
    unit.col = 0
    note_action(state, ActionType.PLACE_UNIT)
    return accept()


def _occupant_board(player: PlayerState, row: str, col: int) -> UnitState | None:
    for unit in player.units:
        if unit.zone == "board" and unit.row == row and unit.col == col:
            return unit
    return None


def _occupant_bench(player: PlayerState, index: int) -> UnitState | None:
    for unit in player.units:
        if unit.zone == "bench" and unit.bench_index == index:
            return unit
    return None

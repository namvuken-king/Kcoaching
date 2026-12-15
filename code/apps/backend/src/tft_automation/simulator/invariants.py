"""Invariants checked after every tick and every executed action."""

from tft_automation.simulator.context import SimContext
from tft_automation.simulator.state import MatchState
from tft_automation.simulator.support import agent, board_units


def collect_problems(state: MatchState, ctx: SimContext) -> list[str]:
    rules = ctx.catalog.economy_rules()
    problems: list[str] = []
    seen: set[str] = set()
    for player in state.players:
        if player.gold < 0:
            problems.append(f"player {player.index} gold is negative")
        if player.hp < 0 or player.hp > rules.hp_max:
            problems.append(f"player {player.index} hp is outside 0..hp_max")
        if player.index == 0 and len(board_units(player)) > player.level:
            problems.append("board length exceeds level")
        cells: list[tuple[str, int]] = []
        benches: list[int] = []
        for unit in player.units:
            if unit.unit_id in seen:
                problems.append(f"duplicate unit_id {unit.unit_id}")
            seen.add(unit.unit_id)
            if unit.star not in {1, 2, 3}:
                problems.append(f"unit {unit.unit_id} star is outside 1..3")
            if unit.zone == "board":
                cells.append((unit.row, unit.col))
            elif unit.zone == "bench":
                benches.append(unit.bench_index)
                if unit.bench_index < 0 or unit.bench_index >= rules.bench_size:
                    problems.append(f"unit {unit.unit_id} bench index is outside the bench")
        if len(cells) != len(set(cells)):
            problems.append(f"player {player.index} has two units on one cell")
        if len(benches) != len(set(benches)):
            problems.append(f"player {player.index} has two units in one bench slot")
    for champion_id, left in state.pool.items():
        if left < 0:
            problems.append(f"pool {champion_id} is negative")
    if len(state.shop) != rules.shop_size:
        problems.append("shop length does not match shop_size")
    if len(state.offers) > ctx.offer_count:
        problems.append("offered augments exceed augment_offer_count")
    for item in state.items:
        if item.holder_unit_id is not None and item.holder_unit_id not in seen:
            problems.append(f"item {item.instance_id} holder is missing")
    if agent(state).gold < 0:
        problems.append("agent gold is negative")
    return problems

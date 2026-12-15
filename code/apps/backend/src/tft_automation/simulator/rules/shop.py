"""Shop rolls, buys, rerolls, and XP purchases. The pool never goes negative."""

from tft_automation.shared.contracts.catalog import EconomyRules
from tft_automation.shared.enums import ActionType, Level
from tft_automation.shared.event_types import EventType
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.outcome import Attempt, accept, reject, require_phase
from tft_automation.simulator.rules.economy import grant_xp
from tft_automation.simulator.rules.units import free_bench, merge_player, spawn_unit
from tft_automation.simulator.state import MatchState, ShopEntry
from tft_automation.simulator.support import agent, note_action


def buy_champion(state: MatchState, ctx: SimContext, slot: int) -> Attempt:
    blocked = require_phase(state, "PLAN")
    if blocked is not None:
        return blocked
    if slot < 0 or slot >= len(state.shop):
        return reject("shop slot is outside the shop")
    entry = state.shop[slot]
    if entry.champion_id is None:
        return reject("shop slot is empty")
    rules = ctx.catalog.economy_rules()
    player = agent(state)
    if player.gold < entry.cost:
        return reject("not enough gold")
    bench_index = free_bench(state, rules.bench_size)
    if bench_index is None:
        return reject("bench is full")
    cost = entry.cost
    champion_id = entry.champion_id
    player.gold -= cost
    state.gold_spent += cost
    spawn_unit(state, champion_id, zone="bench", bench_index=bench_index)
    drawn = draw_champion(state, ctx)
    state.shop[slot] = ShopEntry(None, 0) if drawn is None else ShopEntry(drawn[0], drawn[1])
    merge_player(state, ctx)
    note_action(state, ActionType.BUY_CHAMPION)
    return accept(-cost)


def reroll_shop(state: MatchState, ctx: SimContext) -> Attempt:
    blocked = require_phase(state, "PLAN")
    if blocked is not None:
        return blocked
    rules = ctx.catalog.economy_rules()
    player = agent(state)
    if player.gold < rules.reroll_cost:
        return reject("not enough gold")
    player.gold -= rules.reroll_cost
    state.gold_spent += rules.reroll_cost
    open_shop(state, ctx)
    note_action(state, ActionType.REROLL_SHOP)
    return accept(-rules.reroll_cost)


def buy_xp(state: MatchState, ctx: SimContext) -> Attempt:
    blocked = require_phase(state, "PLAN")
    if blocked is not None:
        return blocked
    rules = ctx.catalog.economy_rules()
    player = agent(state)
    if player.gold < rules.xp_buy_cost:
        return reject("not enough gold")
    player.gold -= rules.xp_buy_cost
    state.gold_spent += rules.xp_buy_cost
    grant_xp(state, ctx, player, rules.xp_per_buy)
    note_action(state, ActionType.BUY_XP)
    return accept(-rules.xp_buy_cost)


def open_shop(state: MatchState, ctx: SimContext) -> None:
    _return_shop(state)
    rules = ctx.catalog.economy_rules()
    state.shop = []
    for _ in range(rules.shop_size):
        drawn = draw_champion(state, ctx)
        state.shop.append(ShopEntry(None, 0) if drawn is None else ShopEntry(drawn[0], drawn[1]))


def draw_champion(state: MatchState, ctx: SimContext) -> tuple[str, int] | None:
    """Weighted cost from the level row, then a champion of that cost that still has copies."""
    rules = ctx.catalog.economy_rules()
    odds = _odds_for(rules, agent(state).level)
    weights = {cost: odds[cost - 1] for cost in range(1, len(odds) + 1)}
    while True:
        available = [
            cost for cost, weight in weights.items() if weight > 0 and _has_cost(state, cost)
        ]
        if not available:
            ctx.log.emit(
                EventType.POOL_EXHAUSTED,
                {"level": agent(state).level},
                level=Level.WARN,
                tick=state.tick,
            )
            return None
        chosen = _weighted(ctx, available, weights)
        options = sorted(
            cid for cid, left in state.pool.items() if left > 0 and state.costs.get(cid) == chosen
        )
        if not options:
            weights[chosen] = 0.0
            continue
        champion_id = ctx.rng.choice(options)
        state.pool[champion_id] -= 1
        return champion_id, chosen


def _return_shop(state: MatchState) -> None:
    for entry in state.shop:
        if entry.champion_id is not None:
            state.pool[entry.champion_id] = state.pool.get(entry.champion_id, 0) + 1
            entry.champion_id = None


def _odds_for(rules: EconomyRules, level: int) -> tuple[float, ...]:
    if level in rules.cost_odds:
        return rules.cost_odds[level]
    lower = [key for key in rules.cost_odds if key <= level]
    if lower:
        return rules.cost_odds[max(lower)]
    return rules.cost_odds[min(rules.cost_odds)]


def _has_cost(state: MatchState, cost: int) -> bool:
    return any(left > 0 and state.costs.get(cid) == cost for cid, left in state.pool.items())


def _weighted(ctx: SimContext, available: list[int], weights: dict[int, float]) -> int:
    total = sum(weights[cost] for cost in available)
    roll = ctx.rng.random() * total
    cursor = 0.0
    chosen = available[-1]
    for cost in available:
        cursor += weights[cost]
        if roll < cursor:
            return cost
    return chosen

"""Board fill and gold spends. Every threshold comes from the scenario.

TODO(OQ-03): level-up, roll, interest, and cheapest-fallback rules are illustrative.
TODO(OQ-10): PLACE_UNIT stays in this module.
"""

from dataclasses import dataclass

from tft_automation.shared.contracts.protocols import DecisionContext
from tft_automation.shared.decisions import as_int, dict_list, section, string_list, target_units
from tft_automation.shared.enums import ActionType
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.units import ShopSlot, UnitInstance
from tft_automation.shared.stage import compare_stage_labels


@dataclass(frozen=True)
class Planned:
    action: ActionType
    reason: str
    shop_slot: int | None = None
    unit_id: str | None = None
    cell: str | None = None
    gold_cost: int | None = None


def plan_resource(state: GameState, ctx: DecisionContext) -> list[Planned]:
    gold = state.gold
    level = state.level
    if gold is None or level is None:
        return []
    economy = section(ctx, "economy")
    board = section(ctx, "board")
    reserve = as_int(economy.get("min_gold_reserve"))
    roles = _str_map(board.get("roles"))
    formation = _formation(board.get("formation"))
    priority = string_list(board.get("placement_priority"))
    targets = target_units(ctx)
    cap = as_int(board.get("fill_max_actions_per_round"))
    sell_flag = economy.get("sell_when_bench_full") is True
    fallback = economy.get("fill_board_fallback")
    points = _ints(economy.get("interest_breakpoints"))
    catalog_economy = ctx.catalog.economy_rules()
    planned: list[Planned] = []
    remaining = gold
    bench = [unit for unit in state.bench if unit is not None]
    taken: set[str] = set()
    for unit in state.board:
        label = _board_cell(unit)
        if label is not None:
            taken.add(label)
    slots = level - len(state.board)
    pending_buys = 0
    used_shop: set[int] = set()

    def room_for(count: int) -> bool:
        return cap is None or len(planned) + count <= cap

    def occupied() -> int:
        return len(bench) + pending_buys

    ordered = sorted(
        bench,
        key=lambda unit: (_role_rank(unit.champion_id, roles, priority), _bench_index(unit)),
    )
    for unit in ordered:
        if slots <= 0 or not room_for(1):
            break
        cell = _free_cell(unit.champion_id, roles, formation, taken)
        if cell is None:
            continue
        planned.append(
            Planned(ActionType.PLACE_UNIT, "PLACE_FORMATION", unit_id=unit.unit_id, cell=cell)
        )
        taken.add(cell)
        bench.remove(unit)
        slots -= 1

    while slots > 0 and room_for(1) and reserve is not None:
        slot = _pick_shop(state.shop, targets, fallback, used_shop)
        if slot is None:
            # TESTING_PLAN: empty / all-None shop → NOOP. Do not treat slots already
            # bought this decide() as "pool exhausted" (used_shop is for pick only).
            if _shop_exhausted(state.shop):
                planned.append(Planned(ActionType.NOOP, "POOL_EXHAUSTED"))
            break
        floor = _buy_floor(gold, reserve, points)
        if not _can_spend(remaining, slot.cost, floor):
            break
        if occupied() >= catalog_economy.bench_size:
            if not sell_flag or not room_for(2):
                break
            victim = _sell_target(bench, targets, roles, priority)
            if victim is None:
                break
            planned.append(Planned(ActionType.SELL_CHAMPION, "BENCH_FULL", unit_id=victim.unit_id))
            bench.remove(victim)
        reason = "BUY_TARGET" if slot.champion_id in targets else "BUY_FALLBACK"
        planned.append(Planned(ActionType.BUY_CHAMPION, reason, shop_slot=slot.slot))
        remaining -= slot.cost
        used_shop.add(slot.slot)
        pending_buys += 1
        slots -= 1

    stage_label = _stage_label(state)
    if stage_label is not None and reserve is not None and room_for(1):
        remaining = _maybe_xp(ctx, planned, remaining, reserve, level, stage_label, economy)
    if stage_label is not None and reserve is not None and room_for(1):
        remaining = _maybe_roll(ctx, planned, remaining, reserve, stage_label, economy)
    already_sold = any(step.action is ActionType.SELL_CHAMPION for step in planned)
    bench_full = occupied() >= catalog_economy.bench_size
    if sell_flag and bench_full and room_for(1) and not already_sold:
        victim = _sell_target(bench, targets, roles, priority)
        if victim is not None:
            planned.append(Planned(ActionType.SELL_CHAMPION, "BENCH_FULL", unit_id=victim.unit_id))
    return planned


def _maybe_xp(
    ctx: DecisionContext,
    planned: list[Planned],
    remaining: int,
    reserve: int,
    level: int,
    stage_label: str,
    economy: dict[str, object],
) -> int:
    rule = _level_rule(stage_label, dict_list(economy.get("level_up_rules")))
    if rule is None:
        return remaining
    target = as_int(rule.get("target_level"))
    gold_min = as_int(rule.get("gold_min"))
    if target is None or gold_min is None or level >= target:
        return remaining
    cost = _spend_cost(ctx.catalog.economy_rules().xp_buy_cost, economy.get("xp_cost"))
    if cost is None or not _can_spend(remaining, cost, max(reserve, gold_min)):
        return remaining
    planned.append(Planned(ActionType.BUY_XP, "LEVEL_RULE", gold_cost=cost))
    return remaining - cost


def _maybe_roll(
    ctx: DecisionContext,
    planned: list[Planned],
    remaining: int,
    reserve: int,
    stage_label: str,
    economy: dict[str, object],
) -> int:
    rule = _roll_rule(stage_label, dict_list(economy.get("roll_rules")))
    if rule is None:
        return remaining
    above = as_int(rule.get("roll_if_gold_above"))
    keep = as_int(rule.get("keep_at_least"))
    if above is None or keep is None or remaining <= above:
        return remaining
    cost = _spend_cost(ctx.catalog.economy_rules().reroll_cost, economy.get("reroll_cost"))
    if cost is None or not _can_spend(remaining, cost, max(reserve, keep)):
        return remaining
    planned.append(Planned(ActionType.REROLL_SHOP, "ROLL_RULE", gold_cost=cost))
    return remaining - cost


def _stage_label(state: GameState) -> str | None:
    if state.stage is None or "stage" in state.derived_fields:
        return None
    return state.stage.label


def _level_rule(stage: str, rules: tuple[dict[str, object], ...]) -> dict[str, object] | None:
    best: dict[str, object] | None = None
    best_label = ""
    for rule in rules:
        label = rule.get("from_stage")
        if not isinstance(label, str) or not _at_least(stage, label):
            continue
        if best is None or _at_least(label, best_label):
            best = rule
            best_label = label
    return best


def _roll_rule(stage: str, rules: tuple[dict[str, object], ...]) -> dict[str, object] | None:
    for rule in rules:
        start = rule.get("from_stage")
        end = rule.get("to_stage")
        if not isinstance(start, str) or not isinstance(end, str):
            continue
        if _at_least(stage, start) and _at_least(end, stage):
            return rule
    return None


def _at_least(current: str, target: str) -> bool:
    try:
        return compare_stage_labels(current, target) >= 0
    except ValueError:
        return False


def _pick_shop(
    shop: tuple[ShopSlot | None, ...],
    targets: tuple[str, ...],
    fallback: object,
    used: set[int],
) -> ShopSlot | None:
    slots = [slot for slot in shop if slot is not None and slot.slot not in used]
    for champion_id in targets:
        for slot in slots:
            if slot.champion_id == champion_id:
                return slot
    if fallback != "cheapest" or not slots:
        return None
    return min(slots, key=lambda slot: (slot.cost, slot.slot))


def _shop_exhausted(shop: tuple[ShopSlot | None, ...]) -> bool:
    """True when the shop offers nothing (empty tuple or every slot is None)."""
    if not shop:
        return True
    return all(slot is None for slot in shop)


def _sell_target(
    units: list[UnitInstance],
    targets: tuple[str, ...],
    roles: dict[str, str],
    priority: tuple[str, ...],
) -> UnitInstance | None:
    if not units:
        return None
    outsiders = [unit for unit in units if unit.champion_id not in targets]
    pool = outsiders or list(units)
    pool.sort(key=lambda unit: (_role_rank(unit.champion_id, roles, priority), _bench_index(unit)))
    return pool[-1]


def _free_cell(
    champion_id: str,
    roles: dict[str, str],
    formation: dict[str, tuple[str, ...]],
    taken: set[str],
) -> str | None:
    role = roles.get(champion_id)
    if role is None:
        return None
    for cell in formation.get(role, ()):
        if cell not in taken:
            return cell
    return None


def _buy_floor(gold: int, reserve: int, points: tuple[int, ...]) -> int:
    held: int | None = None
    for point in sorted(points):
        if point <= gold:
            held = point
    if held is None:
        return reserve
    return max(reserve, held)


def _can_spend(remaining: int, cost: int, floor: int) -> bool:
    return remaining >= cost and remaining - cost >= floor


def _spend_cost(catalog_cost: int, raw: object) -> int | None:
    if catalog_cost > 0:
        return catalog_cost
    return as_int(raw)


def _role_rank(champion_id: str, roles: dict[str, str], priority: tuple[str, ...]) -> int:
    role = roles.get(champion_id)
    if role is not None and role in priority:
        return priority.index(role)
    return len(priority)


def _board_cell(unit: UnitInstance) -> str | None:
    if unit.position.zone != "board":
        return None
    return f"{unit.position.row}{unit.position.col}"


def _bench_index(unit: UnitInstance) -> int:
    if unit.position.zone == "bench":
        return unit.position.index
    return 0


def _str_map(value: object) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {
        key: item for key, item in value.items() if isinstance(key, str) and isinstance(item, str)
    }


def _formation(value: object) -> dict[str, tuple[str, ...]]:
    if not isinstance(value, dict):
        return {}
    found: dict[str, tuple[str, ...]] = {}
    for key, cells in value.items():
        if isinstance(key, str):
            found[key] = string_list(cells)
    return found


def _ints(value: object) -> tuple[int, ...]:
    if not isinstance(value, list | tuple):
        return ()
    return tuple(item for item in value if isinstance(item, int) and not isinstance(item, bool))

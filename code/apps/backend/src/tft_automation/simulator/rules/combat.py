"""Simplified combat. Power uses simulator.combat.* and catalog unit/trait numbers."""

from tft_automation.config.schema_simulator import CombatConfig
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.contracts.catalog import Champion
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.state import MatchState, PlayerState
from tft_automation.simulator.support import agent, board_units, held_items, nearest, stage_number


def raw_unit_power(
    base: float,
    star_mult: float,
    item_bonus_per_item: float,
    effective_items: int,
    trait_mult: float,
) -> float:
    """base * star_mult * (1 + item_bonus) * trait_mult from SYSTEM_ARCHITECTURE section 7."""
    return base * star_mult * (1.0 + item_bonus_per_item * effective_items) * trait_mult


def effective_item_count(item_ids: list[str], catalog: LocalCatalog) -> int:
    """Items that share an effect group contribute once."""
    seen: set[str] = set()
    count = 0
    for item_id in item_ids:
        names = [group.id for group in catalog.effect_groups() if item_id in group.item_ids]
        if not names:
            count += 1
            continue
        fresh = False
        for name in names:
            if name not in seen:
                seen.add(name)
                fresh = True
        if fresh:
            count += 1
    return count


def resolve_round(state: MatchState, ctx: SimContext) -> bool:
    """Apply damage and streaks. Return whether the agent won the round."""
    stage_num = stage_number(state, ctx)
    powers = {
        player.index: player_power(state, ctx, player, stage_num)
        for player in state.players
        if player.alive
    }
    rnd = ctx.catalog.round_schedule()[state.round_index]
    if rnd.kind == "PVE":
        return _pve(state, ctx, powers, stage_num)
    return _pvp(state, ctx, powers, stage_num)


def player_power(state: MatchState, ctx: SimContext, player: PlayerState, stage_num: int) -> float:
    rules = ctx.catalog.economy_rules()
    if player.index == 0:
        raw = board_power(state, ctx, player) * (1.0 + player.power_bonus)
    else:
        raw = rules.bot_power_base + rules.bot_power_per_stage * stage_num
    noise = ctx.rng.uniform(-ctx.noise_pct, ctx.noise_pct)
    return max(0.0, raw * (1.0 + noise))


def board_power(state: MatchState, ctx: SimContext, player: PlayerState) -> float:
    rules = ctx.catalog.economy_rules()
    mults = _trait_mults(state, ctx, player)
    total = 0.0
    for unit in board_units(player):
        champ = ctx.catalog.champion(unit.champion_id)
        if champ is None:
            continue
        base = rules.unit_power_by_cost.get(champ.cost, 0.0)
        items = [item.item_id for item in held_items(state, unit.unit_id)]
        total += raw_unit_power(
            base,
            _star(ctx.combat, unit.star),
            ctx.combat.item_bonus_per_item,
            effective_item_count(items, ctx.catalog),
            _unit_trait(champ, mults),
        )
    return total


def stage_damage(table: dict[int, int], stage_num: int, living_units: int) -> int:
    return nearest(table, stage_num) + living_units


def _pve(state: MatchState, ctx: SimContext, powers: dict[int, float], stage_num: int) -> bool:
    enemy = nearest(ctx.catalog.economy_rules().pve_power_by_stage, stage_num)
    agent_won = True
    for player in state.players:
        if not player.alive:
            continue
        if _higher(ctx, powers[player.index], enemy):
            _streak(player, won=True)
            continue
        _hurt_pve(state, ctx, player, stage_num)
        if player.index == 0:
            agent_won = False
    return agent_won


def _pvp(state: MatchState, ctx: SimContext, powers: dict[int, float], stage_num: int) -> bool:
    alive = [player for player in state.players if player.alive]
    agent_won = True
    agent_fought = False
    index = 0
    while index + 1 < len(alive):
        won = _duel(state, ctx, alive[index], alive[index + 1], powers, stage_num)
        if won is not None:
            agent_won = won
            agent_fought = True
        index += 2
    if len(alive) % 2 == 1:
        bye = alive[-1]
        if not _higher(ctx, powers[bye.index], _pve_power(ctx, stage_num)):
            _hurt_pve(state, ctx, bye, stage_num)
            if bye.index == 0:
                agent_won = False
                agent_fought = True
        else:
            _streak(bye, won=True)
            if bye.index == 0:
                agent_won = True
                agent_fought = True
    return agent_won if agent_fought else True


def _duel(
    state: MatchState,
    ctx: SimContext,
    left: PlayerState,
    right: PlayerState,
    powers: dict[int, float],
    stage_num: int,
) -> bool | None:
    left_wins = _higher(ctx, powers[left.index], powers[right.index])
    winner, loser = (left, right) if left_wins else (right, left)
    _hurt_player(state, ctx, loser, winner, stage_num)
    if loser.index == 0:
        return False
    if winner.index == 0:
        return True
    return None


def _hurt_player(
    state: MatchState,
    ctx: SimContext,
    loser: PlayerState,
    winner: PlayerState,
    stage_num: int,
) -> None:
    del state
    living = _living(ctx, winner, stage_num)
    damage = stage_damage(ctx.combat.base_damage_by_stage, stage_num, living)
    _apply_hit(loser, winner, damage)


def _hurt_pve(state: MatchState, ctx: SimContext, player: PlayerState, stage_num: int) -> None:
    del state
    rules = ctx.catalog.economy_rules()
    units = nearest(rules.bot_units_by_stage, stage_num)
    damage = stage_damage(ctx.combat.base_damage_by_stage, stage_num, units)
    player.hp = max(0, player.hp - damage)
    _streak(player, won=False)
    if player.hp <= 0:
        player.alive = False


def _apply_hit(loser: PlayerState, winner: PlayerState, damage: int) -> None:
    loser.hp = max(0, loser.hp - damage)
    _streak(winner, won=True)
    _streak(loser, won=False)
    if loser.hp <= 0:
        loser.alive = False


def _living(ctx: SimContext, winner: PlayerState, stage_num: int) -> int:
    if winner.index == 0:
        return len(board_units(winner))
    return nearest(ctx.catalog.economy_rules().bot_units_by_stage, stage_num)


def _pve_power(ctx: SimContext, stage_num: int) -> float:
    return nearest(ctx.catalog.economy_rules().pve_power_by_stage, stage_num)


def _higher(ctx: SimContext, left: float, right: float) -> bool:
    if left > right:
        return True
    if left < right:
        return False
    return ctx.rng.random() < 0.5


def _streak(player: PlayerState, *, won: bool) -> None:
    if won:
        player.streak = player.streak + 1 if player.streak > 0 else 1
    else:
        player.streak = player.streak - 1 if player.streak < 0 else -1


def _trait_mults(state: MatchState, ctx: SimContext, player: PlayerState) -> dict[str, float]:
    counts: dict[str, int] = {}
    for unit in board_units(player):
        champ = ctx.catalog.champion(unit.champion_id)
        if champ is None:
            continue
        for trait_id in champ.traits:
            counts[trait_id] = counts.get(trait_id, 0) + 1
    mults: dict[str, float] = {}
    for definition in ctx.catalog.traits():
        owned = counts.get(definition.id, 0)
        met = [point.multiplier for point in definition.breakpoints if owned >= point.count]
        mults[definition.id] = max(met) if met else 1.0
    return mults


def _unit_trait(champ: Champion, mults: dict[str, float]) -> float:
    value = 1.0
    for trait in champ.traits:
        value *= mults.get(trait, 1.0)
    return value


def _star(combat: CombatConfig, star: int) -> float:
    index = min(star, len(combat.star_multiplier)) - 1
    return combat.star_multiplier[index]


def agent_board_power(state: MatchState, ctx: SimContext) -> float:
    return board_power(state, ctx, agent(state))

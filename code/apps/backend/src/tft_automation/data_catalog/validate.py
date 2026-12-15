"""Cross-file checks. A bad reference fails the load with CATALOG_MISSING."""

from collections.abc import Sequence

from tft_automation.data_catalog.documents import AliasRow
from tft_automation.data_catalog.errors import catalog_missing
from tft_automation.shared.contracts.catalog import (
    AugmentDef,
    Champion,
    EconomyRules,
    EffectGroup,
    ItemDef,
    RecipeDef,
    RoundDef,
    TraitDef,
)
from tft_automation.shared.stage import StagePoint

_KINDS = frozenset({"PVE", "PVP", "CAROUSEL"})
_COMPLETED = frozenset({"completed", "emblem", "radiant"})
_ODDS_TOLERANCE = 1e-6


def validate_catalog(
    *,
    tft_set: str,
    champions: Sequence[Champion],
    items: Sequence[ItemDef],
    recipes: Sequence[RecipeDef],
    groups: Sequence[EffectGroup],
    augments: Sequence[AugmentDef],
    traits: Sequence[TraitDef],
    rounds: Sequence[RoundDef],
    economy: EconomyRules,
    aliases: Sequence[AliasRow],
    old_season: Sequence[str],
) -> None:
    """Collect every problem, then raise once."""
    problems: list[str] = []
    champ_ids = _unique_ids(problems, "champion", [row.id for row in champions])
    item_ids = _unique_ids(problems, "item", [row.id for row in items])
    trait_ids = _unique_ids(problems, "trait", [row.id for row in traits])
    aug_ids = _unique_ids(problems, "augment", [row.id for row in augments])
    _refs(problems, "champion trait", trait_ids, [(c.id, c.traits) for c in champions])
    _recipes(problems, items, recipes, item_ids)
    _groups(problems, groups, item_ids)
    _augments(problems, augments, item_ids, aug_ids)
    _aliases(problems, aliases, aug_ids)
    _rounds(problems, rounds, item_ids, {row.tier for row in augments})
    _economy(problems, economy, champions)
    _old(problems, old_season, champ_ids | item_ids | aug_ids)
    if problems:
        raise catalog_missing(
            f"catalog {tft_set} failed validation",
            tft_set=tft_set,
            problems=tuple(problems),
        )


def _unique_ids(problems: list[str], label: str, ids: list[str]) -> set[str]:
    seen: set[str] = set()
    for item_id in ids:
        if item_id in seen:
            problems.append(f"duplicate {label} id {item_id}")
        seen.add(item_id)
    if not seen:
        problems.append(f"{label} list is empty")
    return seen


def _refs(
    problems: list[str],
    label: str,
    targets: set[str],
    rows: list[tuple[str, tuple[str, ...]]],
) -> None:
    for owner, refs in rows:
        for ref in refs:
            if ref not in targets:
                problems.append(f"{label} {owner} references missing {ref}")


def _recipes(
    problems: list[str],
    items: Sequence[ItemDef],
    recipes: Sequence[RecipeDef],
    item_ids: set[str],
) -> None:
    kinds = {row.id: row.kind for row in items}
    if not recipes:
        problems.append("recipes list is empty")
    for recipe in recipes:
        if len(recipe.components) < 2:
            problems.append(f"recipe {recipe.result} needs two components")
        for component in recipe.components:
            if component not in item_ids:
                problems.append(f"recipe component {component} is not an item")
            elif kinds.get(component) != "component":
                problems.append(f"recipe component {component} is not kind component")
        if recipe.result not in item_ids:
            problems.append(f"recipe result {recipe.result} is not an item")
        elif kinds.get(recipe.result) not in _COMPLETED:
            problems.append(f"recipe result {recipe.result} is not a completed item")


def _groups(problems: list[str], groups: Sequence[EffectGroup], item_ids: set[str]) -> None:
    seen: set[str] = set()
    for group in groups:
        if group.id in seen:
            problems.append(f"duplicate effect group {group.id}")
        seen.add(group.id)
        for item_id in group.item_ids:
            if item_id not in item_ids:
                problems.append(f"effect group {group.id} references missing {item_id}")


def _augments(
    problems: list[str],
    augments: Sequence[AugmentDef],
    item_ids: set[str],
    aug_ids: set[str],
) -> None:
    del aug_ids
    for augment in augments:
        if augment.item_id is not None and augment.item_id not in item_ids:
            problems.append(f"augment {augment.id} references missing item {augment.item_id}")


def _aliases(problems: list[str], aliases: Sequence[AliasRow], aug_ids: set[str]) -> None:
    seen: dict[str, str] = {}
    for row in aliases:
        if row.augment_id not in aug_ids:
            problems.append(f"alias {row.alias} references missing augment {row.augment_id}")
        previous = seen.get(row.alias)
        if previous is not None and previous != row.augment_id:
            problems.append(f"alias {row.alias} maps to both {previous} and {row.augment_id}")
        seen[row.alias] = row.augment_id
        if row.alias in aug_ids and row.alias != row.augment_id:
            problems.append(f"alias {row.alias} collides with an augment id")


def _rounds(
    problems: list[str],
    rounds: Sequence[RoundDef],
    item_ids: set[str],
    tiers: set[str],
) -> None:
    if not rounds:
        problems.append("round_schedule is empty")
    seen: set[str] = set()
    for rnd in rounds:
        try:
            StagePoint.parse(rnd.stage)
        except ValueError:
            problems.append(f"round stage {rnd.stage} is not <stage>-<round>")
        if rnd.stage in seen:
            problems.append(f"duplicate round {rnd.stage}")
        seen.add(rnd.stage)
        if rnd.kind not in _KINDS:
            problems.append(f"round {rnd.stage} kind {rnd.kind} is not PVE, PVP, or CAROUSEL")
        if rnd.augment and rnd.augment_tier not in tiers:
            problems.append(f"round {rnd.stage} augment tier {rnd.augment_tier} is missing")
        for item_id in rnd.component_drops:
            if item_id not in item_ids:
                problems.append(f"round {rnd.stage} drops missing item {item_id}")


def _economy(problems: list[str], economy: EconomyRules, champions: Sequence[Champion]) -> None:
    if economy.bench_size < 1 or economy.shop_size < 1 or economy.hp_max < 1:
        problems.append("bench_size, shop_size, and hp_max must be positive")
    if economy.level_max < 1 or len(economy.xp_to_next) != economy.level_max + 1:
        problems.append("xp_to_next length must be level_max + 1")
    elif economy.xp_to_next[0] != 0 or any(value <= 0 for value in economy.xp_to_next[1:-1]):
        problems.append("xp_to_next must be 0 at index 0 and positive before level_max")
    if economy.copies_per_star < 2 or economy.max_items_per_unit < 1:
        problems.append("copies_per_star must be >= 2 and max_items_per_unit >= 1")
    if economy.start_level < 1 or economy.start_level > economy.level_max:
        problems.append("start_level is outside 1..level_max")
    if economy.start_hp < 1 or economy.start_hp > economy.hp_max:
        problems.append("start_hp must be inside 1..hp_max")
    counts_ok = economy.carousel_option_count >= 1 and economy.item_choice_count >= 1
    if economy.interest_step < 1 or not counts_ok:
        problems.append("interest_step, carousel_option_count, and item_choice_count must be >= 1")
    if economy.item_select_seconds < 1:
        problems.append("item_select_seconds must be >= 1")
    costs = tuple(sorted(economy.pool_by_cost))
    if not costs or costs != tuple(range(1, len(costs) + 1)):
        problems.append("pool_by_cost keys must be 1..N")
        return
    _odds(problems, economy, costs)
    _cost_maps(problems, economy, costs, champions)


def _odds(problems: list[str], economy: EconomyRules, costs: tuple[int, ...]) -> None:
    for level in range(1, economy.level_max + 1):
        odds = economy.cost_odds.get(level)
        if odds is None or len(odds) != len(costs):
            problems.append(f"cost_odds for level {level} must have {len(costs)} weights")
            continue
        if abs(sum(odds) - 1.0) > _ODDS_TOLERANCE:
            problems.append(f"cost_odds for level {level} must sum to 1")
        if any(weight < 0 for weight in odds):
            problems.append(f"cost_odds for level {level} has a negative weight")


def _cost_maps(
    problems: list[str],
    economy: EconomyRules,
    costs: tuple[int, ...],
    champions: Sequence[Champion],
) -> None:
    present = {champ.cost for champ in champions}
    for cost in costs:
        if economy.pool_by_cost.get(cost, 0) < 1:
            problems.append(f"pool_by_cost {cost} must be >= 1")
        if cost not in economy.unit_power_by_cost or economy.unit_power_by_cost[cost] <= 0:
            problems.append(f"unit_power_by_cost {cost} must be > 0")
        if cost not in economy.sell_gold_by_cost or economy.sell_gold_by_cost[cost] < 0:
            problems.append(f"sell_gold_by_cost {cost} must be >= 0")
        if cost not in present:
            problems.append(f"no champion has cost {cost}")
    if not economy.bot_units_by_stage or not economy.pve_power_by_stage:
        problems.append("bot_units_by_stage and pve_power_by_stage are required")
    for champ in champions:
        if champ.cost not in economy.pool_by_cost:
            problems.append(f"champion {champ.id} cost {champ.cost} has no pool")


def _old(problems: list[str], old_season: Sequence[str], known: set[str]) -> None:
    for name in old_season:
        if name in known:
            problems.append(f"old_season class {name} is also in this set")

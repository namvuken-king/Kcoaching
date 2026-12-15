"""Augment offers, carousel options, and item-select choices."""

from tft_automation.shared.enums import ActionType, MilestoneKind
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.outcome import Attempt, accept, reject
from tft_automation.simulator.rules.items import try_craft
from tft_automation.simulator.rules.shop import draw_champion
from tft_automation.simulator.rules.units import free_bench, merge_player, spawn_unit
from tft_automation.simulator.state import CarouselEntry, ItemState, MatchState
from tft_automation.simulator.support import add_milestone, agent, fresh_item_id, note_action


def prepare_augments(state: MatchState, ctx: SimContext, tier: str | None) -> bool:
    ids = _ids_for_tier(ctx, tier)
    if not ids:
        return False
    ctx.rng.shuffle(ids)
    state.offers = ids[: ctx.offer_count]
    return bool(state.offers)


def prepare_carousel(state: MatchState, ctx: SimContext) -> None:
    rules = ctx.catalog.economy_rules()
    components = list(ctx.catalog.component_ids())
    entries: list[CarouselEntry] = []
    for _ in range(rules.carousel_option_count):
        drawn = draw_champion(state, ctx)
        item_id = ctx.rng.choice(components) if components else None
        champion_id = None if drawn is None else drawn[0]
        entries.append(CarouselEntry(champion_id, item_id))
    state.carousel = entries


def prepare_items(state: MatchState, ctx: SimContext) -> bool:
    components = list(ctx.catalog.component_ids())
    if not components:
        return False
    ctx.rng.shuffle(components)
    count = ctx.catalog.economy_rules().item_choice_count
    state.item_choices = [components[index % len(components)] for index in range(count)]
    return True


def apply_augment(state: MatchState, ctx: SimContext, index: int) -> Attempt:
    if index < 0 or index >= len(state.offers):
        return reject("augment index is outside the offer")
    augment_id = state.offers[index]
    augment = ctx.catalog.augment(augment_id)
    if augment is None:
        return reject("augment is missing from the catalog")
    player = agent(state)
    if augment.gold:
        player.gold += augment.gold
    if augment.item_id is not None:
        state.items.append(ItemState(fresh_item_id(state), augment.item_id, None))
    player.power_bonus += augment.power_bonus
    player.augments.append(augment_id)
    state.offers.clear()
    add_milestone(state, ctx, MilestoneKind.AUGMENT_CHOSEN, {"augment_id": augment_id})
    note_action(state, ActionType.SELECT_AUGMENT)
    return accept(augment.gold)


def apply_carousel(state: MatchState, ctx: SimContext, index: int) -> Attempt:
    if index < 0 or index >= len(state.carousel):
        return reject("carousel index is outside the options")
    entry = state.carousel[index]
    _release_carousel(state, index)
    _grant_carousel(state, ctx, entry)
    state.carousel.clear()
    note_action(state, ActionType.PICK_CAROUSEL)
    return accept()


def apply_item(state: MatchState, ctx: SimContext, index: int) -> Attempt:
    del ctx
    if index < 0 or index >= len(state.item_choices):
        return reject("item choice index is outside the options")
    item_id = state.item_choices[index]
    state.items.append(ItemState(fresh_item_id(state), item_id, None))
    state.item_choices.clear()
    note_action(state, ActionType.PICK_ITEM_CHOICE)
    return accept()


def _ids_for_tier(ctx: SimContext, tier: str | None) -> list[str]:
    ids: list[str] = []
    for augment_id in ctx.catalog.augment_ids():
        row = ctx.catalog.augment(augment_id)
        if row is not None and (tier is None or row.tier == tier):
            ids.append(augment_id)
    return ids


def _release_carousel(state: MatchState, keep: int) -> None:
    for index, entry in enumerate(state.carousel):
        if index == keep or entry.champion_id is None:
            continue
        state.pool[entry.champion_id] = state.pool.get(entry.champion_id, 0) + 1


def _grant_carousel(state: MatchState, ctx: SimContext, entry: CarouselEntry) -> None:
    rules = ctx.catalog.economy_rules()
    if entry.champion_id is None:
        if entry.item_id is not None:
            state.items.append(ItemState(fresh_item_id(state), entry.item_id, None))
        return
    bench_index = free_bench(state, rules.bench_size)
    if bench_index is None:
        state.pool[entry.champion_id] = state.pool.get(entry.champion_id, 0) + 1
        if entry.item_id is not None:
            state.items.append(ItemState(fresh_item_id(state), entry.item_id, None))
        return
    unit = spawn_unit(state, entry.champion_id, zone="bench", bench_index=bench_index)
    if entry.item_id is not None:
        state.items.append(ItemState(fresh_item_id(state), entry.item_id, unit.unit_id))
        try_craft(state, ctx, unit.unit_id)
    merge_player(state, ctx)

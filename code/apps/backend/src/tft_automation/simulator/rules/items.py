"""Equip components and complete the first matching catalog recipe."""

from tft_automation.shared.contracts.catalog import RecipeDef
from tft_automation.shared.enums import ActionType
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.outcome import Attempt, accept, reject, require_phase
from tft_automation.simulator.state import ItemState, MatchState
from tft_automation.simulator.support import (
    agent,
    find_unit,
    fresh_item_id,
    held_items,
    note_action,
)


def equip_item(state: MatchState, ctx: SimContext, item_instance_id: str, unit_id: str) -> Attempt:
    blocked = require_phase(state, "PLAN")
    if blocked is not None:
        return blocked
    item = _tray_item(state, item_instance_id)
    if item is None:
        return reject("item is not in the tray")
    if find_unit(agent(state), unit_id) is None:
        return reject("unit is missing")
    rules = ctx.catalog.economy_rules()
    if len(held_items(state, unit_id)) >= rules.max_items_per_unit:
        return reject("unit item cap reached")
    item.holder_unit_id = unit_id
    try_craft(state, ctx, unit_id)
    note_action(state, ActionType.EQUIP_ITEM)
    return accept()


def try_craft(state: MatchState, ctx: SimContext, unit_id: str) -> None:
    """Replace a matching component pair with the completed item. Catalog order wins."""
    while True:
        components = [
            item for item in held_items(state, unit_id) if _kind(ctx, item.item_id) == "component"
        ]
        recipe = _first_recipe(ctx, components)
        if recipe is None:
            return
        used = _take(components, recipe)
        if used is None:
            return
        for item in used:
            state.items.remove(item)
        state.items.append(ItemState(fresh_item_id(state), recipe.result, unit_id))


def _tray_item(state: MatchState, item_instance_id: str) -> ItemState | None:
    for item in state.items:
        if item.instance_id == item_instance_id and item.holder_unit_id is None:
            return item
    return None


def _kind(ctx: SimContext, item_id: str) -> str | None:
    found = ctx.catalog.item(item_id)
    if found is None:
        return None
    return found.kind


def _first_recipe(ctx: SimContext, components: list[ItemState]) -> RecipeDef | None:
    counts: dict[str, int] = {}
    for item in components:
        counts[item.item_id] = counts.get(item.item_id, 0) + 1
    for recipe in ctx.catalog.recipes():
        needed: dict[str, int] = {}
        for component in recipe.components:
            needed[component] = needed.get(component, 0) + 1
        if all(counts.get(component, 0) >= count for component, count in needed.items()):
            return recipe
    return None


def _take(components: list[ItemState], recipe: RecipeDef) -> list[ItemState] | None:
    remaining = list(components)
    used: list[ItemState] = []
    for component_id in recipe.components:
        found = next((item for item in remaining if item.item_id == component_id), None)
        if found is None:
            return None
        remaining.remove(found)
        used.append(found)
    return used

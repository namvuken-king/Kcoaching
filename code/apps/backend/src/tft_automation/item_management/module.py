"""Pure item decisions. Strategy is read from the scenario bags.

TODO(OQ-03): equip, hold, and carousel order are illustrative.
TODO(OQ-15): carousel and item-choice belong to this module until that question closes.
"""

from tft_automation.shared.contracts.catalog import RecipeDef
from tft_automation.shared.contracts.protocols import CatalogReader, DecisionContext
from tft_automation.shared.contracts.wiring import DecisionResult, Diagnostic
from tft_automation.shared.decisions import (
    IntentSeq,
    as_int,
    intent_ttl,
    make_intent,
    noop_result,
    priority_table,
    section,
    string_list,
    target_units,
    weak_keys,
)
from tft_automation.shared.enums import ActionType, SourceModule
from tft_automation.shared.models.actions import (
    ActionIntent,
    EquipItemParams,
    PickCarouselParams,
    PickItemChoiceParams,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.units import (
    CarouselOption,
    ItemChoice,
    ItemInstance,
    UnitInstance,
)

_MODULE = SourceModule.ITEM_MANAGEMENT


class ItemManagement:
    """EQUIP_ITEM, PICK_CAROUSEL, and PICK_ITEM_CHOICE. No I/O."""

    @property
    def id(self) -> SourceModule:
        return _MODULE

    def decide(self, state: GameState, ctx: DecisionContext) -> DecisionResult:
        carousel_fields = _carousel_weak(state)
        if state.carousel_options and carousel_fields:
            return noop_result(state, self.id, ctx, "FIELD_WEAK", fields=carousel_fields)
        choice_fields = _choice_weak(state)
        if state.item_choices and choice_fields:
            return noop_result(state, self.id, ctx, "FIELD_WEAK", fields=choice_fields)
        item_fields = weak_keys(state, "items", "board")
        if item_fields and (state.items or state.board):
            return noop_result(state, self.id, ctx, "FIELD_WEAK", fields=item_fields)
        rules = section(ctx, "items")
        seq = IntentSeq()
        intents = []
        diagnostics: list[Diagnostic] = []
        intents.extend(_picks(state, ctx, rules, seq))
        equipped, notes = _equips(state, ctx, rules, seq)
        intents.extend(equipped)
        diagnostics.extend(notes)
        return DecisionResult(intents=tuple(intents), diagnostics=tuple(diagnostics))


def _picks(
    state: GameState,
    ctx: DecisionContext,
    rules: dict[str, object],
    seq: IntentSeq,
) -> list[ActionIntent]:
    found: list[ActionIntent] = []
    table = priority_table(ctx)
    ttl = intent_ttl(ctx)
    if state.carousel_options:
        chosen = _carousel_index(state, ctx, rules)
        found.append(
            make_intent(
                state,
                _MODULE,
                PickCarouselParams(type=ActionType.PICK_CAROUSEL, option_index=chosen),
                "CAROUSEL_PRIORITY",
                table,
                ttl,
                seq.next(),
            )
        )
    if state.item_choices:
        chosen = _choice_index(state.item_choices, string_list(rules.get("choice_priority")))
        found.append(
            make_intent(
                state,
                _MODULE,
                PickItemChoiceParams(type=ActionType.PICK_ITEM_CHOICE, option_index=chosen),
                "ITEM_CHOICE",
                table,
                ttl,
                seq.next(),
            )
        )
    return found


def _equips(
    state: GameState,
    ctx: DecisionContext,
    rules: dict[str, object],
    seq: IntentSeq,
) -> tuple[list[ActionIntent], list[Diagnostic]]:
    wanted = string_list(rules.get("recipes_wanted"))
    priority = string_list(rules.get("priority"))
    limit = as_int(rules.get("max_per_unit"))
    hold = rules.get("hold_components") is True
    if limit is None:
        return [], []
    groups = _group_index(ctx.catalog)
    counts = {unit.unit_id: len(unit.item_ids) for unit in state.board}
    owned = {unit.unit_id: _unit_groups(unit, groups) for unit in state.board}
    units = sorted(state.board, key=lambda unit: (_rank(unit.champion_id, priority), unit.unit_id))
    free = [item for item in state.items if item.holder_unit_id is None]
    ordered = sorted(free, key=lambda item: _item_rank(item, ctx.catalog, wanted))
    table = priority_table(ctx)
    ttl = intent_ttl(ctx)
    intents: list[ActionIntent] = []
    notes: list[Diagnostic] = []
    for item in ordered:
        info = ctx.catalog.item(item.item_id)
        if info is None:
            notes.append(
                Diagnostic(
                    code="UNKNOWN_CATALOG_KEY",
                    level="WARN",
                    detail={"item_id": item.item_id},
                )
            )
            continue
        ready = _recipe_ready(item.item_id, free, ctx.catalog, set(wanted))
        if hold and info.kind == "component" and not ready:
            continue
        item_groups = groups.get(item.item_id, set())
        for unit in units:
            if counts[unit.unit_id] >= limit:
                continue
            if item_groups & owned[unit.unit_id]:
                continue
            intents.append(
                make_intent(
                    state,
                    _MODULE,
                    EquipItemParams(
                        type=ActionType.EQUIP_ITEM,
                        item_instance_id=item.item_instance_id,
                        unit_id=unit.unit_id,
                    ),
                    "EQUIP_PRIORITY",
                    table,
                    ttl,
                    seq.next(),
                )
            )
            counts[unit.unit_id] += 1
            owned[unit.unit_id] = owned[unit.unit_id] | item_groups
            break
    return intents, notes


def _carousel_index(state: GameState, ctx: DecisionContext, rules: dict[str, object]) -> int:
    wanted = set(string_list(rules.get("recipes_wanted")))
    needed = _recipe_components(ctx.catalog, wanted)
    held = {item.item_id for item in state.items}
    missing = needed - held
    priority = string_list(rules.get("carousel_priority"))
    targets = target_units(ctx)
    best = max(
        state.carousel_options,
        key=lambda option: (
            _carousel_flags(option, priority, missing, needed, targets),
            -option.index,
        ),
    )
    return best.index


def _carousel_flags(
    option: CarouselOption,
    priority: tuple[str, ...],
    missing: set[str],
    needed: set[str],
    targets: tuple[str, ...],
) -> tuple[int, ...]:
    index = {champion_id: pos for pos, champion_id in enumerate(targets)}
    flags: list[int] = []
    for token in priority:
        if token == "component_for_recipes_wanted":
            if any(item_id in missing for item_id in option.item_ids):
                flags.append(2)
            elif any(item_id in needed for item_id in option.item_ids):
                flags.append(1)
            else:
                flags.append(0)
        elif token == "target_unit" and option.champion_id in index:
            flags.append(len(targets) - index[option.champion_id])
        elif token in option.item_ids or token == option.champion_id:
            flags.append(1)
        else:
            flags.append(0)
    return tuple(flags)


def _choice_index(choices: tuple[ItemChoice, ...], priority: tuple[str, ...]) -> int:
    for item_id in priority:
        for choice in sorted(choices, key=lambda item: item.index):
            if choice.item_id == item_id:
                return choice.index
    return min(choices, key=lambda item: item.index).index


def _item_rank(
    item: ItemInstance,
    catalog: CatalogReader,
    wanted: tuple[str, ...],
) -> tuple[int, int, str]:
    info = catalog.item(item.item_id)
    kind = "" if info is None else info.kind
    if item.item_id in wanted and kind == "completed":
        return (0, wanted.index(item.item_id), item.item_instance_id)
    if kind == "completed":
        return (1, 0, item.item_instance_id)
    return (2, 0, item.item_instance_id)


def _recipe_ready(
    item_id: str,
    free: list[ItemInstance],
    catalog: CatalogReader,
    wanted: set[str],
) -> bool:
    counts: dict[str, int] = {}
    for item in free:
        info = catalog.item(item.item_id)
        if info is not None and info.kind == "component":
            counts[item.item_id] = counts.get(item.item_id, 0) + 1
    for recipe in catalog.recipes():
        if recipe.result not in wanted or item_id not in recipe.components:
            continue
        if _satisfied(recipe, counts):
            return True
    return False


def _satisfied(recipe: RecipeDef, counts: dict[str, int]) -> bool:
    needed: dict[str, int] = {}
    for component in recipe.components:
        needed[component] = needed.get(component, 0) + 1
    return all(counts.get(component, 0) >= count for component, count in needed.items())


def _recipe_components(catalog: CatalogReader, wanted: set[str]) -> set[str]:
    found: set[str] = set()
    for recipe in catalog.recipes():
        if recipe.result in wanted:
            found.update(recipe.components)
    return found


def _group_index(catalog: CatalogReader) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for group in catalog.effect_groups():
        for item_id in group.item_ids:
            found.setdefault(item_id, set()).add(group.id)
    return found


def _unit_groups(unit: UnitInstance, groups: dict[str, set[str]]) -> set[str]:
    owned: set[str] = set()
    for item_id in unit.item_ids:
        owned.update(groups.get(item_id, set()))
    return owned


def _rank(champion_id: str, priority: tuple[str, ...]) -> int:
    if champion_id in priority:
        return priority.index(champion_id)
    return len(priority)


def _carousel_weak(state: GameState) -> tuple[str, ...]:
    found = weak_keys(state, "carousel", "carousel_options")
    if found:
        return found
    for option in state.carousel_options:
        per = weak_keys(state, f"carousel_options.{option.index}")
        if per:
            return per
        if option.champion_id is None and not option.item_ids:
            return (f"carousel_options.{option.index}",)
    return ()


def _choice_weak(state: GameState) -> tuple[str, ...]:
    found = weak_keys(state, "item_choices", "item_choice")
    if found:
        return found
    for choice in state.item_choices:
        per = weak_keys(state, f"item_choices.{choice.index}")
        if per:
            return per
        if choice.item_id is None:
            return (f"item_choices.{choice.index}",)
    return ()

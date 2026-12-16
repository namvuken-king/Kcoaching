"""Table-driven item decisions."""

import pytest
from tests.decision_factory import board_unit, context, game, item, mini_scenario, weak

from tft_automation.item_management import ItemManagement
from tft_automation.shared.contracts.catalog import RecipeDef
from tft_automation.shared.contracts.protocols import DecisionContext
from tft_automation.shared.contracts.wiring import Capabilities
from tft_automation.shared.enums import ActionType
from tft_automation.shared.models.units import CarouselOption, ItemChoice

pytestmark = pytest.mark.unit


def _types(state: object) -> tuple[str, ...]:
    return _types_for(state, None)


def _types_for(state: object, scenario: object | None) -> tuple[str, ...]:
    result = ItemManagement().decide(state, context(state, scenario))  # type: ignore[arg-type]
    return tuple(intent.params.type.value for intent in result.intents)


def test_equips_wanted_completed_item_on_the_priority_unit() -> None:
    state = game(
        board=(board_unit("u_moss", "c_moss", "A", 2), board_unit("u_bramble", "c_bramble")),
        items=(item("inst_rage", "i_rage"),),
    )
    result = ItemManagement().decide(state, context(state))
    assert len(result.intents) == 1
    params = result.intents[0].params
    assert params.type is ActionType.EQUIP_ITEM
    assert params.unit_id == "u_bramble"
    assert params.item_instance_id == "inst_rage"
    assert result.intents[0].priority == 50
    assert result.intents[0].expires_tick == state.tick + 5
    assert result.intents[0].based_on_state_hash == state.state_hash
    again = ItemManagement().decide(state, context(state))
    assert again.model_dump() == result.model_dump()


def test_holds_a_component_until_the_catalog_recipe_is_ready() -> None:
    lone = game(board=(board_unit("u1", "c_bramble"),), items=(item("rod", "i_rod"),))
    assert _types(lone) == ()
    ready = game(
        board=(board_unit("u1", "c_bramble"),),
        items=(item("bow", "i_bow"), item("rod", "i_rod")),
    )
    equipped = _types(ready)
    assert equipped == ("EQUIP_ITEM", "EQUIP_ITEM")
    held = game(
        board=(board_unit("u1", "c_bramble"),),
        items=(item("bow", "i_bow"), item("tear", "i_tear")),
    )
    recipes = (RecipeDef(components=("i_bow", "i_rod"), result="i_rage"),)
    wrapped = _RecipeSwap(context(held).catalog, recipes)
    swapped = DecisionContext(
        catalog=wrapped,
        directive=context(held).directive,
        params=context(held).params,
        capabilities=Capabilities(can_surrender=True),
    )
    assert ItemManagement().decide(held, swapped).intents == ()
    assert _types(held) == ("EQUIP_ITEM", "EQUIP_ITEM")


def test_equips_components_when_hold_is_off_and_skips_effect_group_and_cap() -> None:
    scenario = mini_scenario().model_copy(
        update={"items": mini_scenario().items.model_copy(update={"hold_components": False})}
    )
    state = game(board=(board_unit("u1", "c_bramble"),), items=(item("rod", "i_rod"),))
    result = ItemManagement().decide(state, context(state, scenario))
    assert result.intents[0].params.type is ActionType.EQUIP_ITEM
    clash = game(
        board=(
            board_unit("u1", "c_bramble", items=("i_rage",)),
            board_unit("u2", "c_moss", "A", 2),
        ),
        items=(item("shiv", "i_shiv"),),
    )
    equipped = ItemManagement().decide(clash, context(clash))
    assert equipped.intents[0].params.unit_id == "u2"
    capped = game(
        board=(board_unit("u1", "c_bramble", items=("i_rod", "i_bow", "i_tear")),),
        items=(item("rage", "i_rage"),),
    )
    assert ItemManagement().decide(capped, context(capped)).intents == ()


def test_carousel_and_item_choice_follow_scenario_priority() -> None:
    carousel = game(
        phase="CAROUSEL",
        carousel_options=(
            CarouselOption(index=0, champion_id="c_oak"),
            CarouselOption(index=1, item_ids=("i_rod",)),
        ),
    )
    picked = ItemManagement().decide(carousel, context(carousel))
    assert picked.intents[0].params.type is ActionType.PICK_CAROUSEL
    assert picked.intents[0].params.option_index == 1
    target = game(
        phase="CAROUSEL",
        carousel_options=(
            CarouselOption(index=0, champion_id="c_oak"),
            CarouselOption(index=1, champion_id="c_flint"),
        ),
    )
    choice = ItemManagement().decide(target, context(target))
    assert choice.intents[0].params.option_index == 1
    items = game(
        item_choices=(
            ItemChoice(index=0, item_id="i_tear"),
            ItemChoice(index=1, item_id="i_rage"),
        )
    )
    selected = ItemManagement().decide(items, context(items))
    assert selected.intents[0].params.type is ActionType.PICK_ITEM_CHOICE
    assert selected.intents[0].params.option_index == 1


def test_weak_options_and_unknown_items_do_not_guess() -> None:
    blank = game(carousel_options=(CarouselOption(index=0),), items=(item("rage", "i_rage"),))
    weak_carousel = ItemManagement().decide(blank, context(blank))
    assert [intent.params.type for intent in weak_carousel.intents] == [ActionType.NOOP]
    assert weak_carousel.intents[0].params.reason_code == "FIELD_WEAK"
    missing = game(item_choices=(ItemChoice(index=0, item_id=None),))
    missing_result = ItemManagement().decide(missing, context(missing))
    assert missing_result.intents[0].params.type is ActionType.NOOP
    unreadable = game(items=(item("rage", "i_rage"),), readings=weak("items"))
    unreadable_result = ItemManagement().decide(unreadable, context(unreadable))
    assert unreadable_result.intents[0].params.reason_code == "FIELD_WEAK"
    unknown = game(board=(board_unit("u1", "c_bramble"),), items=(item("x", "missing_item"),))
    noted = ItemManagement().decide(unknown, context(unknown))
    assert noted.intents == ()
    assert noted.diagnostics[0].code == "UNKNOWN_CATALOG_KEY"
    assert ItemManagement().decide(game(), context(game())).intents == ()


class _RecipeSwap:
    def __init__(self, inner: object, recipes: tuple[RecipeDef, ...]) -> None:
        self._inner = inner
        self._recipes = recipes

    def recipes(self) -> tuple[RecipeDef, ...]:
        return self._recipes

    def __getattr__(self, name: str) -> object:
        return getattr(self._inner, name)


def test_missing_item_cap_skips_equip_and_unwanted_recipes_stay_out() -> None:
    state = game(board=(board_unit("u", "c_bramble"),), items=(item("rage", "i_rage"),))
    ctx = context(state)
    values = dict(ctx.params.values)
    rules = dict(values["items"])
    del rules["max_per_unit"]
    values["items"] = rules
    paused = ItemManagement().decide(
        state,
        DecisionContext(
            catalog=ctx.catalog,
            directive=ctx.directive,
            params=ctx.params.model_copy(update={"values": values}),
            capabilities=ctx.capabilities,
        ),
    )
    assert paused.intents == ()
    # Catalog has both i_rage (bow+rod) and i_shiv (bow+tear). Want only rage.
    only_rage = mini_scenario().model_copy(
        update={
            "items": mini_scenario().items.model_copy(
                update={"recipes_wanted": ("i_rage",), "hold_components": True}
            )
        }
    )
    # Unwanted recipe components (bow+tear → shiv) must not unlock equip under hold.
    shiv_parts = game(
        board=(board_unit("u", "c_bramble"),),
        items=(item("bow", "i_bow"), item("tear", "i_tear")),
    )
    assert ItemManagement().decide(shiv_parts, context(shiv_parts, only_rage)).intents == ()
    # Wanted recipe components (bow+rod → rage) do unlock equip.
    rage_parts = game(
        board=(board_unit("u", "c_bramble"),),
        items=(item("bow", "i_bow"), item("rod", "i_rod")),
    )
    assert _types_for(rage_parts, only_rage) == ("EQUIP_ITEM", "EQUIP_ITEM")
    # Carousel: tear-only option is for unwanted shiv; rod is for wanted rage.
    carousel = game(
        phase="CAROUSEL",
        carousel_options=(
            CarouselOption(index=0, item_ids=("i_tear",)),
            CarouselOption(index=1, item_ids=("i_rod",)),
        ),
    )
    picked = ItemManagement().decide(carousel, context(carousel, only_rage))
    assert picked.intents[0].params.type is ActionType.PICK_CAROUSEL
    assert picked.intents[0].params.option_index == 1

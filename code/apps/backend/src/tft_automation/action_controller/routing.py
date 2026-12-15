"""Turn a surviving intent into an execution or a suggestion. No adapter imports."""

from typing import Literal

from tft_automation.shared.enums import ActionType, AdvisorFeature, ExecutionMode
from tft_automation.shared.features import feature_for_action
from tft_automation.shared.models.actions import (
    ActionIntent,
    BuyChampionParams,
    EquipItemParams,
    NoopParams,
    PickCarouselParams,
    PickItemChoiceParams,
    PlaceUnitParams,
    SelectAugmentParams,
    SellChampionParams,
    Suggestion,
    SurrenderParams,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.units import BoardPos

_MESSAGE_KEY: dict[ActionType, str] = {
    ActionType.BUY_CHAMPION: "suggest.buy_champion",
    ActionType.SELL_CHAMPION: "suggest.sell_champion",
    ActionType.PLACE_UNIT: "suggest.place_unit",
    ActionType.REROLL_SHOP: "suggest.reroll_shop",
    ActionType.BUY_XP: "suggest.buy_xp",
    ActionType.EQUIP_ITEM: "suggest.equip_item",
    ActionType.SELECT_AUGMENT: "suggest.select_augment",
    ActionType.PICK_CAROUSEL: "suggest.pick_carousel",
    ActionType.PICK_ITEM_CHOICE: "suggest.pick_item_choice",
    ActionType.NOOP: "suggest.noop",
}


def feature_of(intent: ActionIntent) -> AdvisorFeature | None:
    return feature_for_action(intent.params.type)


def to_suggestion(intent: ActionIntent, state: GameState, ttl_ms: int) -> Suggestion:
    """message_key plus params. The dashboard renders vi.json (RV-08)."""
    weak = weak_inputs(intent, state)
    notice = isinstance(intent.params, SurrenderParams)
    feature = AdvisorFeature.MILESTONE_NOTICE if notice else feature_of(intent)
    fallback = _MESSAGE_KEY.get(intent.params.type, "suggest.noop")
    key = "notice.scenario_milestone" if notice else fallback
    return Suggestion(
        suggestion_id=f"sug:{intent.intent_id}",
        intent_id=intent.intent_id,
        feature=feature or AdvisorFeature.STATIC_REFERENCE,
        kind=_kind(bool(weak), notice),
        message_key=key,
        params=_params(intent, state),
        target=("dashboard", "log"),
        ttl_ms=ttl_ms,
        based_on_state_hash=state.state_hash,
        weak_inputs=weak,
    )


def _kind(weak: bool, notice: bool) -> Literal["ACTION", "NOTICE", "WARNING"]:
    if notice:
        return "NOTICE"
    if weak:
        return "WARNING"
    return "ACTION"


def weak_inputs(intent: ActionIntent, state: GameState) -> tuple[str, ...]:
    found: list[str] = []
    for key in _reading_keys(intent):
        reading = state.readings.get(key)
        if reading is not None and reading.weak and key not in found:
            found.append(key)
    return tuple(found)


def priority_adjust(intent: ActionIntent, state: GameState, mode: ExecutionMode) -> int:
    """Suggestions with weak evidence sort behind a confident twin. Execute order stays put."""
    if mode is ExecutionMode.SUGGEST_ONLY and weak_inputs(intent, state):
        return intent.priority - 1
    return intent.priority


def _reading_keys(intent: ActionIntent) -> tuple[str, ...]:
    params = intent.params
    if isinstance(params, BuyChampionParams):
        return ("gold", "shop", f"shop.{params.shop_slot}")
    if isinstance(params, SellChampionParams | PlaceUnitParams):
        return ("board", "level")
    if isinstance(params, EquipItemParams):
        return ("items", "board")
    if isinstance(params, SelectAugmentParams):
        return (f"augment.{params.index}",)
    if isinstance(params, NoopParams):
        return ()
    return ("gold",)


def _params(intent: ActionIntent, state: GameState) -> dict[str, str | int | float]:
    params = intent.params
    if isinstance(params, BuyChampionParams):
        champion = ""
        for slot in state.shop:
            if slot is not None and slot.slot == params.shop_slot:
                champion = slot.champion_id
        return {"slot": params.shop_slot, "champion": champion}
    if isinstance(params, SellChampionParams):
        return {"unit": params.unit_id}
    if isinstance(params, PlaceUnitParams):
        return {"unit": params.unit_id, "cell": _cell_label(params.to)}
    if isinstance(params, EquipItemParams):
        confirmed = _confirmed_component(state, params.item_instance_id)
        return {
            "item": params.item_instance_id,
            "unit": params.unit_id,
            "recommended": 0 if confirmed else 1,
        }
    if isinstance(params, SelectAugmentParams):
        return {"index": params.index}
    if isinstance(params, PickCarouselParams | PickItemChoiceParams):
        return {"index": params.option_index}
    if isinstance(params, NoopParams):
        return {"reason_code": params.reason_code}
    if isinstance(params, SurrenderParams):
        stage = "" if state.stage is None else state.stage.label
        return {"stage": stage}
    return {}


def _confirmed_component(state: GameState, item_instance_id: str) -> bool:
    """A component already in the tray is not labeled as a recommendation (RV-05)."""
    for item in state.items:
        if item.item_instance_id != item_instance_id or item.holder_unit_id is not None:
            continue
        reading = state.readings.get("items")
        return reading is None or not reading.weak
    return False


def _cell_label(position: object) -> str:
    if isinstance(position, BoardPos):
        return f"{position.row}{position.col}"
    index = getattr(position, "index", "")
    return f"bench:{index}"

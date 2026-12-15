"""ActionIntent, ActionResult, and Suggestion (DATA_FLOW §2.2)."""

from typing import Annotated, Literal

from pydantic import Field

from tft_automation.shared.constants import SCHEMA_VERSION
from tft_automation.shared.enums import ActionType, AdvisorFeature, ErrorCode, SourceModule
from tft_automation.shared.models.base import ApiModel
from tft_automation.shared.models.units import Position


class BuyChampionParams(ApiModel):
    type: Literal[ActionType.BUY_CHAMPION]
    shop_slot: int = Field(ge=0)


class SellChampionParams(ApiModel):
    type: Literal[ActionType.SELL_CHAMPION]
    unit_id: str = Field(min_length=1)


class PlaceUnitParams(ApiModel):
    type: Literal[ActionType.PLACE_UNIT]
    unit_id: str = Field(min_length=1)
    to: Position


class RerollShopParams(ApiModel):
    type: Literal[ActionType.REROLL_SHOP]


class BuyXpParams(ApiModel):
    type: Literal[ActionType.BUY_XP]


class EquipItemParams(ApiModel):
    type: Literal[ActionType.EQUIP_ITEM]
    item_instance_id: str = Field(min_length=1)
    unit_id: str = Field(min_length=1)


class SelectAugmentParams(ApiModel):
    type: Literal[ActionType.SELECT_AUGMENT]
    index: int = Field(ge=0)


class PickCarouselParams(ApiModel):
    type: Literal[ActionType.PICK_CAROUSEL]
    option_index: int = Field(ge=0)


class PickItemChoiceParams(ApiModel):
    type: Literal[ActionType.PICK_ITEM_CHOICE]
    option_index: int = Field(ge=0)


class SurrenderParams(ApiModel):
    type: Literal[ActionType.SURRENDER]
    reason: Literal["scenario_milestone"]


class NoopParams(ApiModel):
    type: Literal[ActionType.NOOP]
    reason_code: str = Field(min_length=1)


IntentParams = Annotated[
    BuyChampionParams
    | SellChampionParams
    | PlaceUnitParams
    | RerollShopParams
    | BuyXpParams
    | EquipItemParams
    | SelectAugmentParams
    | PickCarouselParams
    | PickItemChoiceParams
    | SurrenderParams
    | NoopParams,
    Field(discriminator="type"),
]


class ActionIntent(ApiModel):
    schema_version: Literal[2] = SCHEMA_VERSION
    intent_id: str = Field(min_length=1)
    params: IntentParams
    source_module: SourceModule
    priority: int
    created_tick: int = Field(ge=0)
    expires_tick: int = Field(ge=0)
    based_on_state_hash: str = Field(min_length=1)
    reason_code: str = Field(min_length=1)
    reason_text: str = ""
    scores: dict[str, float] | None = None


class ActionEffect(ApiModel):
    gold_delta: int | None = None
    state_hash_after: str | None = None


class ActionResult(ApiModel):
    schema_version: Literal[2] = SCHEMA_VERSION
    intent_id: str = Field(min_length=1)
    status: Literal["EXECUTED", "SUGGESTED", "REJECTED", "FAILED", "CANCELLED"]
    error_code: ErrorCode | None = None
    detail: str | None = None
    executed_tick: int | None = Field(default=None, ge=0)
    effect: ActionEffect | None = None


class Suggestion(ApiModel):
    """Display text is message_key plus params. The UI renders vi.json (RV-08)."""

    schema_version: Literal[2] = SCHEMA_VERSION
    suggestion_id: str = Field(min_length=1)
    intent_id: str = Field(min_length=1)
    feature: AdvisorFeature
    kind: Literal["ACTION", "NOTICE", "WARNING"]
    message_key: str = Field(min_length=1)
    params: dict[str, str | int | float] = Field(default_factory=dict)
    target: tuple[Literal["dashboard", "overlay", "log"], ...]
    ttl_ms: int = Field(ge=0)
    based_on_state_hash: str = Field(min_length=1)
    weak_inputs: tuple[str, ...] = ()

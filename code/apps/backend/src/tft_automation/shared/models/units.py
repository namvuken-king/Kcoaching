"""Board, bench, shop, item, and augment shapes from DATA_FLOW §2.1."""

from typing import Annotated, Literal

from pydantic import Field

from tft_automation.shared.models.base import ApiModel


class BoardPos(ApiModel):
    zone: Literal["board"]
    row: Literal["A", "B", "C", "D"]
    col: Literal[1, 2, 3, 4, 5, 6, 7]


class BenchSlot(ApiModel):
    zone: Literal["bench"]
    index: int = Field(ge=0)


Position = Annotated[BoardPos | BenchSlot, Field(discriminator="zone")]


class UnitInstance(ApiModel):
    unit_id: str = Field(min_length=1)
    champion_id: str = Field(min_length=1)
    star: Literal[1, 2, 3]
    position: Position
    item_ids: tuple[str, ...] = ()


class ShopSlot(ApiModel):
    slot: int = Field(ge=0)
    champion_id: str = Field(min_length=1)
    cost: int = Field(ge=0)


class ItemInstance(ApiModel):
    item_instance_id: str = Field(min_length=1)
    item_id: str = Field(min_length=1)
    holder_unit_id: str | None = None


class AugmentOffer(ApiModel):
    index: int = Field(ge=0)
    augment_id: str | None = None
    name_raw: str | None = None
    tier: str | None = None


class CarouselOption(ApiModel):
    index: int = Field(ge=0)
    champion_id: str | None = None
    item_ids: tuple[str, ...] = ()


class ItemChoice(ApiModel):
    index: int = Field(ge=0)
    item_id: str | None = None

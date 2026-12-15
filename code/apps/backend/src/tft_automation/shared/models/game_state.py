"""GameState schema_version 2. The decision hash is filled when omitted."""

from typing import Any, Literal

from pydantic import Field, model_validator

from tft_automation.shared.constants import SCHEMA_VERSION
from tft_automation.shared.enums import Mode, Phase
from tft_automation.shared.models.base import ApiModel
from tft_automation.shared.models.readings import FieldReading
from tft_automation.shared.models.units import (
    AugmentOffer,
    CarouselOption,
    ItemChoice,
    ItemInstance,
    ShopSlot,
    UnitInstance,
)
from tft_automation.shared.stage import StagePoint
from tft_automation.shared.state_hash import hash_decision_payload


class StageView(ApiModel):
    stage: int = Field(ge=1)
    round: int = Field(ge=1)
    label: str

    @model_validator(mode="after")
    def _label_matches_numbers(self) -> "StageView":
        point = StagePoint.parse(self.label)
        if point.stage != self.stage or point.round != self.round:
            raise ValueError("stage label does not match stage and round")
        return self


class GameState(ApiModel):
    """Accepted top-level values. Weak evidence stays in ``readings`` (R-05)."""

    schema_version: Literal[2] = SCHEMA_VERSION
    source: Mode
    session_id: str = Field(min_length=1)
    match_id: str = Field(min_length=1)
    tick: int = Field(ge=0)
    ts: str = Field(min_length=1)
    stage: StageView | None = None
    phase: Phase
    hp: int | None = Field(default=None, ge=0)
    gold: int | None = Field(default=None, ge=0)
    level: int | None = Field(default=None, ge=1)
    xp: int | None = Field(default=None, ge=0)
    xp_to_next: int | None = Field(default=None, ge=0)
    streak: int | None = None
    players_alive: int | None = Field(default=None, ge=0)
    board: tuple[UnitInstance, ...] = ()
    bench: tuple[UnitInstance | None, ...] = ()
    shop: tuple[ShopSlot | None, ...] = ()
    items: tuple[ItemInstance, ...] = ()
    offered_augments: tuple[AugmentOffer, ...] = ()
    chosen_augments: tuple[str, ...] = ()
    carousel_options: tuple[CarouselOption, ...] = ()
    item_choices: tuple[ItemChoice, ...] = ()
    spectating: bool = False
    started_mid_match: bool = False
    readings: dict[str, FieldReading] = Field(default_factory=dict)
    derived_fields: tuple[str, ...] = ()
    frame_ref: str | None = None
    state_hash: str = ""

    @model_validator(mode="after")
    def _invariants_and_hash(self) -> "GameState":
        self._require_unique_units()
        if self.level is not None and len(self.board) > self.level:
            raise ValueError("board length cannot exceed level")
        digest = hash_decision_payload(self.model_dump(mode="json"))
        if self.state_hash == "":
            object.__setattr__(self, "state_hash", digest)
        elif self.state_hash != digest:
            raise ValueError("state_hash does not match decision content")
        return self

    def _require_unique_units(self) -> None:
        seen: set[str] = set()
        for unit in self.board:
            if unit.unit_id in seen:
                raise ValueError("unit_id values must be unique")
            seen.add(unit.unit_id)
        for bench_unit in self.bench:
            if bench_unit is None:
                continue
            if bench_unit.unit_id in seen:
                raise ValueError("unit_id values must be unique")
            seen.add(bench_unit.unit_id)


def assert_catalog_bounds(
    state: GameState,
    *,
    hp_max: int,
    max_augments: int,
) -> None:
    """Catalog-dependent checks. Limits come from the caller, not from literals in this module."""
    if state.hp is not None and state.hp > hp_max:
        raise ValueError("hp exceeds hp_max")
    if len(state.offered_augments) > max_augments:
        raise ValueError("offered_augments exceeds augment offer count")


def decision_content(state: GameState) -> dict[str, Any]:
    payload: dict[str, Any] = state.model_dump(mode="json")
    payload.pop("state_hash", None)
    payload.pop("ts", None)
    payload.pop("tick", None)
    payload.pop("frame_ref", None)
    payload.pop("readings", None)
    return payload

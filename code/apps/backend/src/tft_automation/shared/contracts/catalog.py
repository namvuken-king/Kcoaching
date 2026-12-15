"""Catalog shapes passed through CatalogReader. Set numbers live in catalog files.

TODO(OQ-06): champion stats, odds, and schedules are illustrative until the set is confirmed.
"""

from typing import Literal

from pydantic import Field, field_validator

from tft_automation.shared.models.base import ApiModel

ItemKind = Literal["component", "completed", "emblem", "radiant", "consumable"]
RoundKind = Literal["PVE", "PVP", "CAROUSEL"]


class Champion(ApiModel):
    id: str = Field(min_length=1)
    cost: int = Field(ge=1)
    traits: tuple[str, ...] = ()


class ItemDef(ApiModel):
    id: str = Field(min_length=1)
    kind: ItemKind = "component"


class AugmentDef(ApiModel):
    id: str = Field(min_length=1)
    tier: str = Field(min_length=1)
    name_en: str = ""
    name_vi: str = ""
    gold: int = 0
    item_id: str | None = None
    power_bonus: float = 0.0


class TraitBreakpoint(ApiModel):
    count: int = Field(ge=1)
    multiplier: float = Field(gt=0)


class TraitDef(ApiModel):
    id: str = Field(min_length=1)
    breakpoints: tuple[TraitBreakpoint, ...] = ()


class RoundDef(ApiModel):
    """One row of ``round_schedule``. Kind and flags come from the set file, not from code."""

    stage: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    augment: bool = False
    augment_tier: str | None = None
    item_select: bool = False
    component_drops: tuple[str, ...] = ()


class EconomyRules(ApiModel):
    """Bench, shop, and economy. Extra fields default empty for partial shared fixtures."""

    bench_size: int
    shop_size: int
    hp_max: int
    base_income: int = 0
    interest_step: int = 0
    interest_cap: int = 0
    interest_gold: int = 0
    streak_gold: tuple[int, ...] = ()
    xp_buy_cost: int = 0
    xp_per_buy: int = 0
    xp_to_next: tuple[int, ...] = ()
    level_max: int = 1
    start_gold: int = 0
    start_level: int = 1
    start_hp: int = 0
    reroll_cost: int = 0
    cost_odds: dict[int, tuple[float, ...]] = Field(default_factory=dict)
    pool_by_cost: dict[int, int] = Field(default_factory=dict)
    unit_power_by_cost: dict[int, float] = Field(default_factory=dict)
    sell_gold_by_cost: dict[int, int] = Field(default_factory=dict)
    bot_power_base: float = 0.0
    bot_power_per_stage: float = 0.0
    bot_units_by_stage: dict[int, int] = Field(default_factory=dict)
    pve_power_by_stage: dict[int, float] = Field(default_factory=dict)
    carousel_option_count: int = 0
    item_choice_count: int = 0
    item_select_seconds: int = 0
    max_items_per_unit: int = 0
    copies_per_star: int = 0

    @field_validator(
        "cost_odds",
        "pool_by_cost",
        "unit_power_by_cost",
        "sell_gold_by_cost",
        "bot_units_by_stage",
        "pve_power_by_stage",
        mode="before",
    )
    @classmethod
    def _int_keys(cls, value: object) -> object:
        if isinstance(value, dict):
            return {int(key): item for key, item in value.items()}
        return value


class RecipeDef(ApiModel):
    components: tuple[str, ...]
    result: str = Field(min_length=1)


class EffectGroup(ApiModel):
    id: str = Field(min_length=1)
    item_ids: tuple[str, ...] = ()

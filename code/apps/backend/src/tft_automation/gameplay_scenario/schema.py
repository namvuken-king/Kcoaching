"""Scenario file schema (CONFIGURATION §7). Numbers in files are illustrative.

TODO(OQ-03): economy, item, and board rules are not a confirmed strategy.
TODO(OQ-04): augment weights, tier scores, and comp tags are not a confirmed strategy.
"""

from typing import Literal

from pydantic import Field

from tft_automation.shared.models.base import ApiModel


class LevelUpRule(ApiModel):
    from_stage: str = Field(min_length=1)
    target_level: int = Field(ge=1)
    gold_min: int = Field(ge=0)


class RollRule(ApiModel):
    from_stage: str = Field(min_length=1)
    to_stage: str = Field(min_length=1)
    roll_if_gold_above: int = Field(ge=0)
    keep_at_least: int = Field(ge=0)


class EconomyPlan(ApiModel):
    """Scenario economy. Catalog EconomyRules stay on the directive separately."""

    min_gold_reserve: int = Field(ge=0)
    interest_breakpoints: tuple[int, ...] = ()
    level_up_rules: tuple[LevelUpRule, ...] = ()
    roll_rules: tuple[RollRule, ...] = ()
    sell_when_bench_full: bool
    fill_board_fallback: Literal["cheapest", "none"]
    # TODO(OQ-03): used only when catalog xp_buy_cost / reroll_cost are 0.
    xp_cost: int = Field(ge=0)
    reroll_cost: int = Field(ge=0)


class BoardPlan(ApiModel):
    placement_priority: tuple[str, ...] = ()
    # TODO(OQ-03): champion → role. The catalog champion row has no role.
    roles: dict[str, str] = Field(default_factory=dict)
    formation: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    fill_max_actions_per_round: int = Field(ge=0)


class ItemPlan(ApiModel):
    priority: tuple[str, ...] = ()
    max_per_unit: int = Field(ge=0)
    recipes_wanted: tuple[str, ...] = ()
    hold_components: bool
    carousel_priority: tuple[str, ...] = ()
    choice_priority: tuple[str, ...] = ()


class AugmentWeights(ApiModel):
    priority: float
    tier: float
    comp_fit: float


class AugmentPlan(ApiModel):
    priority_list: tuple[str, ...] = ()
    tier_scores: dict[str, float] = Field(default_factory=dict)
    weights: AugmentWeights
    tie_break: Literal["lowest_index"]
    # TODO(OQ-04): trait/unit/item tags until augments carry them in the catalog.
    comp_tags: dict[str, tuple[str, ...]] = Field(default_factory=dict)


class Scenario(ApiModel):
    scenario_id: str = Field(min_length=1)
    tft_set: str = Field(min_length=1)
    description: str = ""
    target_units: tuple[str, ...] = ()
    economy: EconomyPlan
    board: BoardPlan
    items: ItemPlan
    augments: AugmentPlan
    intent_priority: dict[str, int] = Field(default_factory=dict)
    milestones: tuple[str, ...] = ()

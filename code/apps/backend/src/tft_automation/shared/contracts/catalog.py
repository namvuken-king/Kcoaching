"""Catalog shapes passed through CatalogReader. Rich data lands in P1. TODO(OQ-06)."""

from tft_automation.shared.models.base import ApiModel


class Champion(ApiModel):
    id: str
    cost: int
    traits: tuple[str, ...] = ()


class ItemDef(ApiModel):
    id: str


class AugmentDef(ApiModel):
    id: str
    tier: str


class TraitDef(ApiModel):
    id: str


class RoundDef(ApiModel):
    stage: str
    kind: str


class EconomyRules(ApiModel):
    bench_size: int
    shop_size: int
    hp_max: int


class RecipeDef(ApiModel):
    components: tuple[str, ...]
    result: str


class EffectGroup(ApiModel):
    id: str
    item_ids: tuple[str, ...] = ()

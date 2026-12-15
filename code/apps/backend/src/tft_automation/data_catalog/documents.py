"""On-disk documents for one tft_set. Field names match the catalog files."""

from pydantic import Field

from tft_automation.shared.contracts.catalog import (
    AugmentDef,
    Champion,
    EffectGroup,
    ItemDef,
    RecipeDef,
    RoundDef,
    TraitDef,
)
from tft_automation.shared.models.base import ApiModel


class ManifestFile(ApiModel):
    tft_set: str = Field(min_length=1)
    version: str = Field(min_length=1)


class ChampionFile(ApiModel):
    champions: tuple[Champion, ...]


class ItemFile(ApiModel):
    items: tuple[ItemDef, ...]


class RecipeFile(ApiModel):
    recipes: tuple[RecipeDef, ...]


class EffectFile(ApiModel):
    effect_groups: tuple[EffectGroup, ...]


class AugmentFile(ApiModel):
    augments: tuple[AugmentDef, ...]


class TraitFile(ApiModel):
    traits: tuple[TraitDef, ...]


class RoundFile(ApiModel):
    rounds: tuple[RoundDef, ...]


class OldSeasonFile(ApiModel):
    old_season_classes: tuple[str, ...] = ()


class AliasRow(ApiModel):
    alias: str = Field(min_length=1)
    augment_id: str = Field(min_length=1)
    lang: str = ""


class AliasFile(ApiModel):
    """ID and VI/EN name aliases. ``tft_set`` null applies to every set."""

    tft_set: str | None = None
    aliases: tuple[AliasRow, ...] = ()

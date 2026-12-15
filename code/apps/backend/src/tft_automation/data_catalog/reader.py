"""Local CatalogReader. Unknown keys return None and are recorded for later events."""

from dataclasses import dataclass

from tft_automation.data_catalog.errors import catalog_missing
from tft_automation.shared.contracts.catalog import (
    AugmentDef,
    Champion,
    EconomyRules,
    EffectGroup,
    ItemDef,
    RecipeDef,
    RoundDef,
    TraitDef,
)
from tft_automation.shared.event_types import EventType


@dataclass(frozen=True)
class UnknownKey:
    """A lookup miss. Recognition emits UNKNOWN_CATALOG_KEY; this package does not."""

    kind: str
    key: str
    old_season: bool


class LocalCatalog:
    """In-memory set. ``fail_on_unknown_key`` turns a miss into CATALOG_MISSING."""

    def __init__(
        self,
        *,
        tft_set: str,
        version: str,
        champions: tuple[Champion, ...],
        items: tuple[ItemDef, ...],
        recipes: tuple[RecipeDef, ...],
        effect_groups: tuple[EffectGroup, ...],
        augments: tuple[AugmentDef, ...],
        traits: tuple[TraitDef, ...],
        rounds: tuple[RoundDef, ...],
        economy: EconomyRules,
        aliases: dict[str, str],
        old_season: tuple[str, ...],
        fail_on_unknown_key: bool,
    ) -> None:
        self.tft_set = tft_set
        self.version = version
        self._champions = {row.id: row for row in champions}
        self._champion_rows = champions
        self._items = {row.id: row for row in items}
        self._item_rows = items
        self._recipes = recipes
        self._groups = effect_groups
        self._augments = {row.id: row for row in augments}
        self._augment_rows = augments
        self._traits = traits
        self._rounds = rounds
        self._economy = economy
        self._aliases = dict(aliases)
        self._old_season = frozenset(old_season)
        self._old_rows = old_season
        self._fail = fail_on_unknown_key
        self._unknown: list[UnknownKey] = []
        self._seen: set[tuple[str, str]] = set()

    def champions(self) -> tuple[Champion, ...]:
        return self._champion_rows

    def champion_ids(self) -> tuple[str, ...]:
        return tuple(self._champions)

    def item_ids(self) -> tuple[str, ...]:
        return tuple(self._items)

    def augment_ids(self) -> tuple[str, ...]:
        return tuple(self._augments)

    def component_ids(self) -> tuple[str, ...]:
        return tuple(row.id for row in self._item_rows if row.kind == "component")

    def old_season_classes(self) -> tuple[str, ...]:
        return self._old_rows

    def is_old_season(self, key: str) -> bool:
        return key in self._old_season

    def unknown_keys(self) -> tuple[UnknownKey, ...]:
        return tuple(self._unknown)

    def champion(self, champion_id: str) -> Champion | None:
        found = self._champions.get(champion_id)
        if found is None:
            self._miss("champion", champion_id)
        return found

    def item(self, item_id: str) -> ItemDef | None:
        found = self._items.get(item_id)
        if found is None:
            self._miss("item", item_id)
        return found

    def augment(self, augment_id: str) -> AugmentDef | None:
        found = self._augments.get(augment_id)
        if found is not None:
            return found
        target = self._aliases.get(augment_id)
        if target is None:
            self._miss("augment", augment_id)
            return None
        resolved = self._augments.get(target)
        if resolved is None:
            self._miss("augment", augment_id)
        return resolved

    def traits(self) -> tuple[TraitDef, ...]:
        return self._traits

    def round_schedule(self) -> tuple[RoundDef, ...]:
        return self._rounds

    def economy_rules(self) -> EconomyRules:
        return self._economy

    def augment_tiers(self) -> tuple[str, ...]:
        seen: list[str] = []
        for row in self._augment_rows:
            if row.tier not in seen:
                seen.append(row.tier)
        return tuple(seen)

    def recipes(self) -> tuple[RecipeDef, ...]:
        return self._recipes

    def effect_groups(self) -> tuple[EffectGroup, ...]:
        return self._groups

    def _miss(self, kind: str, key: str) -> None:
        token = (kind, key)
        if token not in self._seen:
            self._seen.add(token)
            self._unknown.append(UnknownKey(kind=kind, key=key, old_season=key in self._old_season))
        if self._fail:
            raise catalog_missing(
                f"{EventType.UNKNOWN_CATALOG_KEY.value} {kind}:{key}",
                event=EventType.UNKNOWN_CATALOG_KEY.value,
                kind=kind,
                key=key,
                old_season=key in self._old_season,
            )

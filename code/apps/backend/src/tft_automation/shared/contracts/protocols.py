"""Module boundaries. Implementations arrive in later phases; these are the contracts."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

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
from tft_automation.shared.contracts.observation import ClientInfo, Frame, Observation, ScanPlan
from tft_automation.shared.contracts.wiring import (
    AdapterContext,
    Capabilities,
    DecisionParams,
    DecisionResult,
    MatchHandle,
    ScenarioDirective,
)
from tft_automation.shared.enums import AdvisorFeature, Mode, PolicyProfile, SourceModule
from tft_automation.shared.models.actions import ActionIntent, ActionResult, Suggestion
from tft_automation.shared.models.game_state import GameState


class FeaturePolicy(Protocol):
    """Immutable view of profile and enabled features (R-01, R-14)."""

    @property
    def profile(self) -> PolicyProfile: ...

    def allows(self, feature: AdvisorFeature) -> bool: ...

    def enabled(self) -> tuple[AdvisorFeature, ...]: ...


class CatalogReader(Protocol):
    """Decision modules read the catalog through this interface and do not import data_catalog."""

    def champion(self, champion_id: str) -> Champion | None:
        """Return the champion, or None when the key is unknown (tracked, not an event)."""

    def item(self, item_id: str) -> ItemDef | None:
        """Return the item, or None when the key is unknown."""

    def augment(self, augment_id: str) -> AugmentDef | None:
        """Return the augment. Aliases resolve; an unknown key returns None."""

    def traits(self) -> tuple[TraitDef, ...]: ...

    def round_schedule(self) -> tuple[RoundDef, ...]: ...

    def economy_rules(self) -> EconomyRules: ...

    def augment_tiers(self) -> tuple[str, ...]: ...

    def recipes(self) -> tuple[RecipeDef, ...]: ...

    def effect_groups(self) -> tuple[EffectGroup, ...]: ...


@dataclass(frozen=True)
class DecisionContext:
    catalog: CatalogReader
    directive: ScenarioDirective
    params: DecisionParams
    capabilities: Capabilities


class DecisionModule(Protocol):
    """Pure decider. No I/O, no clock, no global random."""

    @property
    def id(self) -> SourceModule: ...

    def decide(self, state: GameState, ctx: DecisionContext) -> DecisionResult: ...


class MatchLifecycleSignals(Protocol):
    def poll(self) -> tuple[str, ...]: ...


class GameSource(Protocol):
    @property
    def adapter_type(self) -> Mode: ...

    def open(self, ctx: AdapterContext) -> None: ...

    def observe(self, plan: ScanPlan | None = None) -> Observation: ...

    def match_lifecycle(self) -> MatchLifecycleSignals: ...

    def close(self) -> None: ...


class ExecutableAdapter(GameSource, Protocol):
    """Only SimulatorAdapter implements this. Live and replay must not."""

    def execute(self, intent: ActionIntent) -> ActionResult: ...

    def start_match(self, seed: int) -> MatchHandle: ...


class ReadOnlyAdapter(GameSource, Protocol):
    """Replay and live. No execute and no start_match."""


class AdvisorOutput(Protocol):
    def publish(self, suggestion: Suggestion) -> None: ...


class WindowLocator(Protocol):
    """TODO(OQ-18): four read-only window queries. The package is a stub until P6."""

    def locate(self, title_pattern: str) -> ClientInfo | None: ...


class FrameSink(Protocol):
    """TODO(OQ-17): clip_recorder plugs in through this sink. Session Manager does not import it."""

    def write_frame(self, frame: Frame) -> None: ...


class StateIngest(Protocol):
    """TODO(OQ-02b): loopback GEP events enter here. The adapter package stays read-only."""

    def ingest_gep(self, event: Mapping[str, Any]) -> None: ...

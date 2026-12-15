"""Phase routing for item, resource, and augment decisions."""

from collections.abc import Sequence

from tft_automation.augment_selection import AugmentSelection
from tft_automation.gameplay_scenario import Scenario, ScenarioEngine
from tft_automation.item_management import ItemManagement
from tft_automation.resource_management import ResourceManagement
from tft_automation.shared.contracts.catalog import EconomyRules
from tft_automation.shared.contracts.protocols import CatalogReader, DecisionContext, DecisionModule
from tft_automation.shared.contracts.wiring import (
    Capabilities,
    DecisionResult,
    Diagnostic,
    ScenarioDirective,
)
from tft_automation.shared.decisions import DEFAULT_INTENT_TTL_TICKS, intent_key
from tft_automation.shared.enums import AdvisorFeature, Phase, SourceModule
from tft_automation.shared.models.actions import ActionIntent
from tft_automation.shared.models.game_state import GameState

# Feature gates stay in Action Controller (P4). study_only keeps realtime flags off,
# and this pipeline still decides for the simulator.
_PLANNING = {Phase.PLANNING, Phase.CAROUSEL}
_AUGMENT = SourceModule.AUGMENT_SELECTION
_FIELD = (SourceModule.ITEM_MANAGEMENT, SourceModule.RESOURCE_MANAGEMENT)


class DecisionPipeline:
    """Merge scenario intents with the phase's decision modules."""

    def __init__(
        self,
        enabled_features: tuple[AdvisorFeature, ...] | str = "ALL",
        catalog: CatalogReader | None = None,
        scenario: Scenario | None = None,
        surrender_at: str | None = None,
        capabilities: Capabilities | None = None,
        modules: Sequence[DecisionModule] | None = None,
        intent_ttl: int | None = None,
        engine: ScenarioEngine | None = None,
    ) -> None:
        self.enabled_features = enabled_features
        self._catalog = catalog
        self._scenario = scenario
        self._surrender_at = surrender_at
        self._capabilities = capabilities or Capabilities(can_surrender=False)
        self._intent_ttl = DEFAULT_INTENT_TTL_TICKS if intent_ttl is None else intent_ttl
        self._engine = engine
        if self._engine is None and catalog is not None:
            self._engine = ScenarioEngine(catalog)
        self._modules = tuple(modules) if modules is not None else _default_modules()
        self._last_directive: ScenarioDirective | None = None

    @property
    def last_directive(self) -> ScenarioDirective | None:
        return self._last_directive

    def run(
        self,
        state: GameState,
        directive: ScenarioDirective | None = None,
    ) -> DecisionResult:
        if self._scenario is None or self._engine is None or self._catalog is None:
            self._last_directive = directive
            return DecisionResult()
        built = self._engine.directive(state, self._scenario, surrender_at=self._surrender_at)
        self._last_directive = built
        params = self._engine.params(self._scenario, self._intent_ttl)
        scenario_intents = self._engine.scenario_intents(
            state,
            self._scenario,
            self._capabilities,
            self._surrender_at,
            self._intent_ttl,
        )
        ctx = DecisionContext(
            catalog=self._catalog,
            directive=built,
            params=params,
            capabilities=self._capabilities,
        )
        intents: list[ActionIntent] = list(scenario_intents)
        diagnostics: list[Diagnostic] = []
        for module in _modules_for(self._modules, state.phase):
            result = module.decide(state, ctx)
            intents.extend(result.intents)
            diagnostics.extend(result.diagnostics)
        return DecisionResult(intents=tuple(_merge(intents)), diagnostics=tuple(diagnostics))


def empty_directive(phase: Phase, stage: str) -> ScenarioDirective:
    """Placeholder used by tests that have not loaded a scenario."""
    return ScenarioDirective(
        stage=stage,
        phase=phase,
        economy=EconomyRules(bench_size=1, shop_size=1, hp_max=1),
    )


def _default_modules() -> tuple[DecisionModule, ...]:
    return (ItemManagement(), ResourceManagement(), AugmentSelection())


def _modules_for(
    self_modules: tuple[DecisionModule, ...],
    phase: Phase,
) -> tuple[DecisionModule, ...]:
    if phase is Phase.AUGMENT_SELECT:
        wanted = {_AUGMENT}
    elif phase in _PLANNING:
        wanted = set(_FIELD)
    else:
        return ()
    return tuple(module for module in self_modules if module.id in wanted)


def _merge(intents: list[ActionIntent]) -> list[ActionIntent]:
    ordered = sorted(intents, key=lambda item: (-item.priority, item.intent_id))
    seen: set[tuple[str, str]] = set()
    unique: list[ActionIntent] = []
    for item in ordered:
        key = intent_key(item)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique

"""Directive and the single SURRENDER intent. Session Manager owns the events."""

from pathlib import Path

from tft_automation.gameplay_scenario.loader import load_scenario, validate_scenario
from tft_automation.gameplay_scenario.schema import Scenario
from tft_automation.shared.contracts.protocols import CatalogReader
from tft_automation.shared.contracts.wiring import Capabilities, DecisionParams, ScenarioDirective
from tft_automation.shared.decisions import DEFAULT_INTENT_PRIORITY, make_intent
from tft_automation.shared.enums import ActionType, SourceModule
from tft_automation.shared.models.actions import ActionIntent, SurrenderParams
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.stage import compare_stage_labels


class ScenarioEngine:
    """Loads a scenario and answers directive / surrender questions for one match."""

    def __init__(self, catalog: CatalogReader) -> None:
        self._catalog = catalog
        self._surrendered: set[str] = set()

    @property
    def catalog(self) -> CatalogReader:
        return self._catalog

    def load(
        self,
        path: str | Path,
        *,
        strict: bool = True,
        tft_set: str | None = None,
    ) -> Scenario:
        return load_scenario(Path(path), self._catalog, strict=strict, tft_set=tft_set)

    def validate(
        self,
        data: object,
        *,
        strict: bool = True,
        tft_set: str | None = None,
        source: str = "memory",
    ) -> Scenario:
        return validate_scenario(data, self._catalog, strict=strict, tft_set=tft_set, source=source)

    def params(self, scenario: Scenario, intent_ttl: int) -> DecisionParams:
        table = dict(DEFAULT_INTENT_PRIORITY)
        table.update({key: value for key, value in scenario.intent_priority.items()})
        return DecisionParams(
            values={
                "economy": scenario.economy.model_dump(),
                "items": scenario.items.model_dump(),
                "augments": scenario.augments.model_dump(),
                "board": scenario.board.model_dump(),
                "target_units": list(scenario.target_units),
                "intent_priority": table,
                "intent_ttl_ticks": intent_ttl,
            }
        )

    def directive(
        self,
        state: GameState,
        scenario: Scenario,
        surrender_at: str | None = None,
    ) -> ScenarioDirective:
        label = "" if state.stage is None else state.stage.label
        return ScenarioDirective(
            stage=label,
            phase=state.phase,
            economy=self._catalog.economy_rules(),
            items=scenario.items.model_dump(),
            augments=scenario.augments.model_dump(),
            board=scenario.board.model_dump(),
            target_units=scenario.target_units,
            milestones_reached=tuple(_milestones(label, scenario.milestones, surrender_at)),
        )

    def scenario_intents(
        self,
        state: GameState,
        scenario: Scenario,
        capabilities: Capabilities,
        surrender_at: str | None,
        intent_ttl: int,
    ) -> tuple[ActionIntent, ...]:
        """Return SURRENDER at most once per match when the stage and capability allow it."""
        if not capabilities.can_surrender or surrender_at is None or state.stage is None:
            return ()
        if not _reached(state.stage.label, surrender_at):
            return ()
        if state.match_id in self._surrendered:
            return ()
        self._surrendered.add(state.match_id)
        table = dict(DEFAULT_INTENT_PRIORITY)
        table.update(scenario.intent_priority)
        intent = make_intent(
            state,
            SourceModule.GAMEPLAY_SCENARIO,
            SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone"),
            "scenario_milestone",
            table,
            intent_ttl,
            0,
        )
        return (intent,)


def _milestones(label: str, configured: tuple[str, ...], surrender_at: str | None) -> list[str]:
    if not label:
        return []
    reached = [item for item in configured if _reached(label, item)]
    if surrender_at and _reached(label, surrender_at) and surrender_at not in reached:
        reached.append(surrender_at)
    return reached


def _reached(current: str, target: str) -> bool:
    try:
        return compare_stage_labels(current, target) >= 0
    except ValueError:
        return False

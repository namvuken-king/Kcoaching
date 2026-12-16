"""Shared builders for scenario and decision tests."""

from functools import lru_cache

from tests.support import CODE_ROOT, load
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.gameplay_scenario import Scenario, ScenarioEngine
from tft_automation.shared.contracts.protocols import DecisionContext
from tft_automation.shared.contracts.wiring import Capabilities
from tft_automation.shared.enums import Mode, Phase
from tft_automation.shared.models.game_state import GameState, StageView
from tft_automation.shared.models.readings import FieldReading
from tft_automation.shared.models.units import (
    BenchSlot,
    BoardPos,
    ItemInstance,
    ShopSlot,
    UnitInstance,
)

SCENARIO_PATH = CODE_ROOT / "scenarios" / "default.yaml"


@lru_cache(maxsize=1)
def mini_catalog() -> LocalCatalog:
    loaded = load("test")
    return load_catalog(loaded.config.data_catalog, CODE_ROOT)


@lru_cache(maxsize=1)
def mini_scenario() -> Scenario:
    engine = ScenarioEngine(mini_catalog())
    return engine.load(SCENARIO_PATH, strict=True, tft_set=mini_catalog().tft_set)


def fresh_engine() -> ScenarioEngine:
    return ScenarioEngine(mini_catalog())


def stage(label: str) -> StageView:
    number, round_number = label.split("-")
    return StageView(stage=int(number), round=int(round_number), label=label)


def board_unit(
    unit_id: str,
    champion_id: str,
    row: str = "A",
    col: int = 1,
    items: tuple[str, ...] = (),
) -> UnitInstance:
    return UnitInstance(
        unit_id=unit_id,
        champion_id=champion_id,
        star=1,
        position=BoardPos(zone="board", row=row, col=col),  # type: ignore[arg-type]
        item_ids=items,
    )


def bench_unit(unit_id: str, champion_id: str, index: int) -> UnitInstance:
    return UnitInstance(
        unit_id=unit_id,
        champion_id=champion_id,
        star=1,
        position=BenchSlot(zone="bench", index=index),
    )


def item(instance_id: str, item_id: str) -> ItemInstance:
    return ItemInstance(item_instance_id=instance_id, item_id=item_id)


def shop(*slots: tuple[str, int]) -> tuple[ShopSlot, ...]:
    return tuple(
        ShopSlot(slot=index, champion_id=champion_id, cost=cost)
        for index, (champion_id, cost) in enumerate(slots)
    )


def game(**overrides: object) -> GameState:
    payload: dict[str, object] = {
        "source": Mode.SIMULATOR,
        "session_id": "s",
        "match_id": "m1",
        "tick": 4,
        "ts": "2026-01-01T00:00:00Z",
        "phase": Phase.PLANNING,
        "gold": 30,
        "level": 3,
        "hp": 80,
        "stage": stage("2-1"),
    }
    payload.update(overrides)
    return GameState(**payload)  # type: ignore[arg-type]


def weak(*names: str) -> dict[str, FieldReading]:
    return {name: FieldReading(value=None, confidence=0.1, margin=0.0, weak=True) for name in names}


def context(
    state: GameState,
    scenario: Scenario | None = None,
    *,
    surrender_at: str | None = None,
    can_surrender: bool = True,
    ttl: int = 5,
    engine: ScenarioEngine | None = None,
) -> DecisionContext:
    from tests.support import load

    active = engine or fresh_engine()
    plan = mini_scenario() if scenario is None else scenario
    stage = (
        surrender_at
        if surrender_at is not None
        else load("test").config.scenario.surrender_at_stage
    )
    return DecisionContext(
        catalog=active.catalog,
        directive=active.directive(state, plan, surrender_at=stage),
        params=active.params(plan, ttl),
        capabilities=Capabilities(can_surrender=can_surrender),
    )

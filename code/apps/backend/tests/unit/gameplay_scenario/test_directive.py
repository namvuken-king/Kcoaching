"""Directive milestones and the single SURRENDER intent."""

import pytest
from tests.decision_factory import fresh_engine, game, mini_scenario, stage

from tft_automation.shared.enums import ActionType, Phase
from tft_automation.shared.stage import compare_stage_labels

pytestmark = pytest.mark.unit


def _labels(result_stage: str) -> tuple[str, ...]:
    engine = fresh_engine()
    state = game(stage=stage(result_stage))
    return engine.directive(state, mini_scenario(), surrender_at="3-5").milestones_reached


def test_milestones_follow_numeric_stage_order() -> None:
    assert compare_stage_labels("3-10", "3-5") == 1
    assert _labels("1-1") == ()
    assert _labels("2-1") == ("2-1",)
    assert _labels("3-5") == ("2-1", "3-1", "3-5")
    state = game(stage=None)
    directive = fresh_engine().directive(state, mini_scenario(), surrender_at="3-5")
    assert directive.stage == ""
    assert directive.milestones_reached == ()
    assert directive.target_units[0] == "c_bramble"


def test_surrender_once_when_stage_reaches_the_config_milestone() -> None:
    engine = fresh_engine()
    scenario = mini_scenario()
    early = game(stage=stage("3-4"), phase=Phase.COMBAT)
    assert engine.scenario_intents(early, scenario, _caps(True), "3-5", 5) == ()
    due = game(stage=stage("3-10"), phase=Phase.COMBAT)
    first = engine.scenario_intents(due, scenario, _caps(True), "3-5", 5)
    assert len(first) == 1
    assert first[0].params.type is ActionType.SURRENDER
    assert first[0].params.reason == "scenario_milestone"
    assert first[0].priority == 100
    assert first[0].expires_tick == due.tick + 5
    assert first[0].based_on_state_hash == due.state_hash
    assert engine.scenario_intents(due, scenario, _caps(True), "3-5", 5) == ()
    other = game(match_id="m2", stage=stage("3-5"), phase=Phase.COMBAT)
    again = fresh_engine().scenario_intents(other, scenario, _caps(True), "3-5", 5)
    assert len(again) == 1


def test_surrender_stays_quiet_without_capability_stage_or_milestone() -> None:
    engine = fresh_engine()
    scenario = mini_scenario()
    due = game(stage=stage("3-5"), phase=Phase.COMBAT)
    assert engine.scenario_intents(due, scenario, _caps(False), "3-5", 5) == ()
    directive = engine.directive(due, scenario, surrender_at="3-5")
    assert "3-5" in directive.milestones_reached
    assert engine.scenario_intents(due, scenario, _caps(True), None, 5) == ()
    assert engine.scenario_intents(game(stage=None), scenario, _caps(True), "3-5", 5) == ()
    assert engine.scenario_intents(due, scenario, _caps(True), "nope", 5) == ()


def _caps(can: bool) -> object:
    from tft_automation.shared.contracts.wiring import Capabilities

    return Capabilities(can_surrender=can)

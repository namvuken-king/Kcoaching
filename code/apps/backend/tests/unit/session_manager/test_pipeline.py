"""Decision pipeline phase routing, merge, and the unchanged stub."""

import pytest
from tests.decision_factory import (
    board_unit,
    fresh_engine,
    game,
    item,
    mini_catalog,
    mini_scenario,
    stage,
)
from tests.fakes.harness import boot

from tft_automation.bootstrap.runtime import _decision_pipeline
from tft_automation.session_manager.pipeline import DecisionPipeline, empty_directive
from tft_automation.shared.contracts.protocols import DecisionContext
from tft_automation.shared.contracts.wiring import Capabilities, DecisionResult
from tft_automation.shared.decisions import DEFAULT_INTENT_PRIORITY, intent_key, make_intent
from tft_automation.shared.enums import ActionType, Phase, SourceModule
from tft_automation.shared.models.actions import (
    ActionIntent,
    BuyChampionParams,
    BuyXpParams,
    EquipItemParams,
    NoopParams,
    PickCarouselParams,
    PickItemChoiceParams,
    PlaceUnitParams,
    RerollShopParams,
    SelectAugmentParams,
    SellChampionParams,
    SurrenderParams,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.units import AugmentOffer, BoardPos, CarouselOption

pytestmark = pytest.mark.unit


class _Scripted:
    def __init__(self, module_id: SourceModule, intents: tuple[ActionIntent, ...]) -> None:
        self._id = module_id
        self._intents = intents

    @property
    def id(self) -> SourceModule:
        return self._id

    def decide(self, state: GameState, ctx: DecisionContext) -> DecisionResult:
        del state, ctx
        return DecisionResult(intents=self._intents)


def test_stub_pipeline_still_returns_nothing() -> None:
    pipeline = DecisionPipeline(())
    state = game()
    directive = empty_directive(Phase.PLANNING, "1-1")
    assert pipeline.run(state, directive).intents == ()
    assert pipeline.last_directive == directive


def test_phases_keep_surrender_and_drop_the_other_modules() -> None:
    pipeline = _pipeline()
    planning = game(
        board=(board_unit("u1", "c_bramble"),),
        items=(item("rage", "i_rage"),),
        offered_augments=(AugmentOffer(index=0, augment_id="aug_gold"),),
    )
    kinds = _kinds(pipeline.run(planning, empty_directive(Phase.PLANNING, "2-1")))
    assert "EQUIP_ITEM" in kinds
    assert "SELECT_AUGMENT" not in kinds
    assert pipeline.last_directive is not None
    assert pipeline.last_directive.milestones_reached == ("2-1",)
    augment = game(
        phase=Phase.AUGMENT_SELECT,
        offered_augments=(AugmentOffer(index=0, augment_id="aug_gold"),),
    )
    assert _kinds(pipeline.run(augment)) == ("SELECT_AUGMENT",)
    carousel = game(
        phase=Phase.CAROUSEL,
        carousel_options=(CarouselOption(index=0, champion_id="c_bramble"),),
    )
    carousel_kinds = _kinds(pipeline.run(carousel))
    assert "PICK_CAROUSEL" in carousel_kinds
    assert "SELECT_AUGMENT" not in carousel_kinds
    combat = game(match_id="combat", phase=Phase.COMBAT, stage=stage("3-5"))
    assert _kinds(pipeline.run(combat)) == ("SURRENDER",)
    quiet = game(match_id="quiet", phase=Phase.COMBAT, stage=stage("2-1"))
    assert pipeline.run(quiet).intents == ()
    lobby = game(match_id="lobby", phase=Phase.LOBBY, stage=stage("3-5"))
    assert _kinds(pipeline.run(lobby)) == ("SURRENDER",)


def test_merge_sorts_by_priority_and_drops_duplicate_keys() -> None:
    state = game()
    low = make_intent(
        state,
        SourceModule.ITEM_MANAGEMENT,
        EquipItemParams(type=ActionType.EQUIP_ITEM, item_instance_id="rage", unit_id="u1"),
        "LOW",
        {"EQUIP_ITEM": 10},
        5,
        0,
    )
    high = make_intent(
        state,
        SourceModule.ITEM_MANAGEMENT,
        EquipItemParams(type=ActionType.EQUIP_ITEM, item_instance_id="rage", unit_id="u2"),
        "HIGH",
        {"EQUIP_ITEM": 80},
        5,
        1,
    )
    pipeline = DecisionPipeline(
        catalog=mini_catalog(),
        scenario=mini_scenario(),
        surrender_at=None,
        capabilities=Capabilities(can_surrender=False),
        modules=(
            _Scripted(SourceModule.ITEM_MANAGEMENT, (low,)),
            _Scripted(SourceModule.RESOURCE_MANAGEMENT, (high,)),
        ),
        engine=fresh_engine(),
    )
    merged = pipeline.run(state)
    assert len(merged.intents) == 1
    assert merged.intents[0].reason_code == "HIGH"
    assert merged.intents[0].priority == 80


def test_intent_keys_cover_every_action() -> None:
    state = game(board=(board_unit("u1", "c_bramble"),))
    samples = (
        BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0),
        SellChampionParams(type=ActionType.SELL_CHAMPION, unit_id="u1"),
        PlaceUnitParams(
            type=ActionType.PLACE_UNIT,
            unit_id="u1",
            to=BoardPos(zone="board", row="A", col=1),
        ),
        RerollShopParams(type=ActionType.REROLL_SHOP),
        BuyXpParams(type=ActionType.BUY_XP),
        EquipItemParams(type=ActionType.EQUIP_ITEM, item_instance_id="rage", unit_id="u1"),
        SelectAugmentParams(type=ActionType.SELECT_AUGMENT, index=0),
        PickCarouselParams(type=ActionType.PICK_CAROUSEL, option_index=1),
        PickItemChoiceParams(type=ActionType.PICK_ITEM_CHOICE, option_index=2),
        SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone"),
        NoopParams(type=ActionType.NOOP, reason_code="FIELD_WEAK"),
    )
    keys = [
        intent_key(
            make_intent(
                state,
                SourceModule.ITEM_MANAGEMENT,
                params,
                "R",
                DEFAULT_INTENT_PRIORITY,
                5,
                index,
            )
        )
        for index, params in enumerate(samples)
    ]
    assert len(set(keys)) == len(keys)


def test_bootstrap_builds_a_live_pipeline(tmp_path: object) -> None:
    ready, _sink = boot({"logging.dir": str(tmp_path)})
    pipeline = _decision_pipeline(ready, ready.policy.enabled())
    state = game(
        phase=Phase.AUGMENT_SELECT,
        offered_augments=(AugmentOffer(index=0, augment_id="aug_gold"),),
    )
    result = pipeline.run(state)
    assert pipeline.last_directive is not None
    assert pipeline.last_directive.target_units[0] == "c_bramble"
    assert result.intents[0].params.type is ActionType.SELECT_AUGMENT


def _pipeline() -> DecisionPipeline:
    from tests.support import load

    surrender = load("test").config.scenario.surrender_at_stage
    return DecisionPipeline(
        catalog=mini_catalog(),
        scenario=mini_scenario(),
        surrender_at=surrender,
        capabilities=Capabilities(can_surrender=True),
        engine=fresh_engine(),
    )


def _kinds(result: DecisionResult) -> tuple[str, ...]:
    return tuple(intent.params.type.value for intent in result.intents)

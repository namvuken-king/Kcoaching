"""Branches the main pipeline test does not reach."""

import pytest
from tests.unit.action_controller.conftest import (
    action_config,
    augment,
    buy,
    controller,
    game,
    intent,
    item,
    noop,
    place,
    policy,
    sell,
    shop,
    surrender,
    unit,
    xp,
)

from tft_automation.advisor_output import RecordingAdvisorOutput
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    ExecutionMode,
    Mode,
    Phase,
    ReadingSource,
)
from tft_automation.shared.models.actions import ActionIntent, ActionResult, PlaceUnitParams
from tft_automation.shared.models.game_state import StageView
from tft_automation.shared.models.readings import FieldReading
from tft_automation.shared.models.units import AugmentOffer, BenchSlot

pytestmark = pytest.mark.unit


class _Ok:
    adapter_type = Mode.SIMULATOR

    def execute(self, incoming: ActionIntent) -> ActionResult:
        return ActionResult(intent_id=incoming.intent_id, status="EXECUTED", executed_tick=1)


class _Deny(SafetyGate):
    def __init__(self) -> None:
        super().__init__(StopSignal())

    def permit(self, intent: ActionIntent, mode: ExecutionMode) -> bool:
        del intent, mode
        return False


def _one(state: object, params: object, **kwargs: object) -> str | None:
    built = controller(executor=_Ok())
    row = built.submit((intent(state, params, **kwargs),), state)[0]
    return row.detail if row.status != "EXECUTED" else row.status


def test_slot_gold_and_surrender_edges() -> None:
    missing = game(shop=())
    assert _one(missing, buy()) == "shop_slot"
    ended = game(phase=Phase.GAME_OVER)
    dead = game(hp=0)
    assert _one(ended, surrender()) == "ended"
    assert _one(dead, surrender(), seq=1) == "eliminated"
    unknown = game(gold=None, shop=(shop(),))
    xp_params, _scores = xp()
    assert _one(unknown, xp_params) == "EXECUTED"
    offer = AugmentOffer(index=0, augment_id="a")
    offers = game(offered_augments=(offer,), phase=Phase.AUGMENT_SELECT)
    assert _one(offers, augment()) == "EXECUTED"
    empty = game(offered_augments=(), phase=Phase.AUGMENT_SELECT)
    assert _one(empty, augment()) == "index"


def test_place_conflicts_and_board_capacity() -> None:
    crowded = game(level=1, board=(unit("u1", bench=None),), bench=(unit("u2", bench=0),))
    blocked = controller(executor=_Ok()).submit((intent(crowded, place("u2", "B", 1)),), crowded)
    assert blocked[0].detail == "board"
    taken = game(board=(unit("u1", bench=None),), bench=(unit("u2", bench=0),), level=3)
    onto = intent(taken, place("u2", "A", 1))
    assert controller(executor=_Ok()).submit((onto,), taken)[0].detail == "cell"
    bench_target = PlaceUnitParams(
        type=ActionType.PLACE_UNIT,
        unit_id="u1",
        to=BenchSlot(zone="bench", index=0),
    )
    state = game(board=(unit("u1", bench=None),), bench=(None,), level=3)
    moved = controller(executor=_Ok(), cfg=action_config(max_intents_per_tick=5))
    assert moved.submit((intent(state, bench_target),), state)[0].status == "EXECUTED"
    seller = game(bench=(unit("u1", bench=0),), gold=1)
    sold = intent(seller, sell("u1"), scores={"gold_cost": 2})
    assert controller(executor=_Ok()).submit((sold,), seller)[0].status == "EXECUTED"
    board_sell = game(board=(unit("u9", bench=None),), bench=(), gold=1)
    assert _one(board_sell, sell("u9")) == "EXECUTED"


def test_suggestions_cover_message_keys_and_permit() -> None:
    weak = FieldReading(
        value=1,
        confidence=0.2,
        second_best=None,
        margin=0.0,
        weak=True,
        source=ReadingSource.SIMULATOR,
    )
    state = game(
        shop=(shop(),),
        readings={"gold": weak},
        stage=StageView(stage=3, round=5, label="3-5"),
        items=(item(),),
        board=(unit("u1", bench=None),),
        bench=(),
    )
    output = RecordingAdvisorOutput()
    enabled = policy(
        AdvisorFeature.SHOP_MARKS,
        AdvisorFeature.ECONOMY_HINT,
        AdvisorFeature.BOARD_HINT,
        AdvisorFeature.ITEM_CRAFT,
        AdvisorFeature.AUGMENT_HINT,
        AdvisorFeature.CAROUSEL,
        AdvisorFeature.ITEM_SELECT,
        AdvisorFeature.MILESTONE_NOTICE,
    )
    rows = (
        intent(state, buy(), seq=0),
        intent(state, sell("u1"), seq=1),
        intent(state, place("u1", "B", 2), seq=2),
        intent(state, noop(), seq=3),
        intent(state, surrender(), priority=100, seq=4),
    )
    ctl = controller(
        ExecutionMode.SUGGEST_ONLY,
        features=enabled,
        output=output,
        cfg=action_config(max_intents_per_tick=8),
    )
    results = ctl.submit(rows, state)
    assert results[0].status == "SUGGESTED"
    keys = {item.message_key for item in output.published}
    assert "suggest.buy_champion" in keys
    assert "notice.scenario_milestone" in keys
    assert "suggest.noop" in keys
    warning = next(item for item in output.published if item.message_key == "suggest.buy_champion")
    assert warning.kind == "WARNING"
    denied = controller(executor=_Ok(), gate=_Deny())
    assert denied.submit((intent(state, buy(), seq=9),), state)[0].detail == "permit"
    held = item()
    held = held.model_copy(update={"holder_unit_id": "u1"})
    owned = game(items=(held,), board=(unit("u1", bench=None),), bench=())
    from tft_automation.shared.models.actions import EquipItemParams

    equip = intent(
        owned,
        EquipItemParams(type=ActionType.EQUIP_ITEM, item_instance_id="item-1", unit_id="u1"),
    )
    craft = RecordingAdvisorOutput()
    hinted = controller(
        ExecutionMode.SUGGEST_ONLY,
        features=policy(AdvisorFeature.ITEM_CRAFT),
        output=craft,
    )
    assert hinted.submit((equip,), owned)[0].status == "SUGGESTED"
    assert craft.published[0].params["recommended"] == 1

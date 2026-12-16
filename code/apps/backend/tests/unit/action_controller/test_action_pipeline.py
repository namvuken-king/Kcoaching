"""Each ActionController pipeline step."""

import pytest
from tests.unit.action_controller.conftest import (
    BoomExecutor,
    SimExecutor,
    action_config,
    buy,
    controller,
    game,
    intent,
    item,
    place,
    policy,
    roll,
    sell,
    shop,
    surrender,
    unit,
    xp,
)

from tft_automation.advisor_output import RecordingAdvisorOutput
from tft_automation.app_logging.logger import EventLogger
from tft_automation.app_logging.options import LoggerOptions
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    ErrorCode,
    ExecutionMode,
    Level,
    Phase,
)
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.actions import (
    ActionIntent,
    ActionResult,
    EquipItemParams,
    PickCarouselParams,
    PickItemChoiceParams,
)
from tft_automation.shared.models.units import AugmentOffer, CarouselOption, ItemChoice

pytestmark = pytest.mark.unit


class _Ok(SimExecutor):
    pass


def _logger() -> tuple[EventLogger, InMemorySink]:
    memory = InMemorySink()
    options = LoggerOptions(
        level=Level.DEBUG,
        redact_keys=frozenset(),
        payload_sample_allow=frozenset(),
        max_payload_samples_per_match=10,
        max_sink_failures=5,
    )
    log = EventLogger([memory], options, module="test", console=memory)
    return log, memory


def test_stop_cancels_every_intent() -> None:
    signal = StopSignal()
    signal.set()
    state = game(shop=(shop(),))
    gate = SafetyGate(signal)
    ctl = controller(executor=_Ok(), gate=gate)
    results = ctl.submit((intent(state, buy()),), state)
    assert results[0].status == "CANCELLED"
    assert results[0].detail == "stopped"


def test_cancel_all_blocks_later_submit() -> None:
    state = game(shop=(shop(),))
    done = _Ok()
    ctl = controller(executor=done)
    ctl.cancel_all("stop")
    assert ctl.cancelled is True
    results = ctl.submit((intent(state, buy()),), state)
    assert results[0].status == "CANCELLED"
    assert done.calls == []


def test_conflict_keeps_higher_priority_and_tie_keeps_earlier() -> None:
    state = game(shop=(shop(cost=1),), gold=10)
    low = intent(state, buy(), priority=10, seq=0)
    high = intent(state, buy(), priority=50, seq=1)
    ctl = controller(executor=_Ok(), cfg=action_config(conflict_resolution="priority"))
    results = ctl.submit((low, high), state)
    assert results[0].detail == "conflict"
    assert results[1].status == "EXECUTED"
    tied = intent(state, buy(), priority=40, seq=2)
    again = intent(state, buy(), priority=40, seq=3)
    fresh = controller(executor=_Ok())
    pair = fresh.submit((tied, again), state)
    assert pair[0].status == "EXECUTED"
    assert pair[1].detail == "conflict"


def test_first_wins_ignores_priority() -> None:
    state = game(shop=(shop(),))
    early = intent(state, buy(), priority=1, seq=0)
    late = intent(state, buy(), priority=90, seq=1)
    ctl = controller(executor=_Ok(), cfg=action_config(conflict_resolution="first_wins"))
    results = ctl.submit((early, late), state)
    assert results[0].status == "EXECUTED"
    assert results[1].detail == "conflict"


def test_stale_tick_and_hash_are_rejected() -> None:
    state = game(shop=(shop(0), shop(1)), tick=5)
    old = intent(state, buy(0), expires=4)
    moved = intent(state, buy(1), seq=1, state_hash="0" * 64)
    ctl = controller(executor=_Ok())
    results = ctl.submit((old, moved), state)
    assert {item.error_code for item in results} == {ErrorCode.INTENT_REJECTED_STALE}


def test_gold_and_bench_preconditions_project_in_priority_order() -> None:
    state = game(shop=(shop(0, 3), shop(1, 3)), gold=4, bench=(None,))
    first = intent(state, buy(0), priority=40, seq=0)
    second = intent(state, buy(1), priority=30, seq=1)
    ctl = controller(executor=_Ok(), cfg=action_config(max_intents_per_tick=5))
    results = ctl.submit((second, first), state)
    by_id = {item.intent_id: item for item in results}
    assert by_id[first.intent_id].status == "EXECUTED"
    assert by_id[second.intent_id].error_code is ErrorCode.INTENT_REJECTED_PRECONDITION
    full = game(shop=(shop(),), bench=(unit(),))
    blocked = controller(executor=_Ok()).submit((intent(full, buy()),), full)
    assert blocked[0].detail == "bench"


def test_xp_and_reroll_use_scores_cost() -> None:
    state = game(gold=5)
    xp_params, xp_scores = xp(4)
    roll_params, roll_scores = roll(2)
    first = intent(state, xp_params, priority=30, seq=0, scores=xp_scores)
    second = intent(state, roll_params, priority=20, seq=1, scores=roll_scores)
    ctl = controller(executor=_Ok(), cfg=action_config(max_intents_per_tick=5))
    results = ctl.submit((first, second), state)
    assert results[0].status == "EXECUTED"
    assert results[1].detail == "gold"
    missing = intent(state, xp_params, seq=2)
    rejected = controller(executor=_Ok()).submit((missing,), state)
    assert rejected[0].detail == "gold_cost"


def test_place_sell_equip_and_offer_indexes() -> None:
    board_unit = unit("u1", bench=None)
    state = game(
        board=(board_unit,),
        bench=(),
        level=3,
        items=(item(),),
        offered_augments=(AugmentOffer(index=0, augment_id="a"),),
        carousel_options=(CarouselOption(index=1, champion_id="c_bramble"),),
        item_choices=(ItemChoice(index=0, item_id="i_rod"),),
        phase=Phase.CAROUSEL,
    )
    rows = (
        intent(state, sell("missing"), seq=0),
        intent(state, place("u1", "B", 2), priority=40, seq=1),
        intent(
            state,
            EquipItemParams(type=ActionType.EQUIP_ITEM, item_instance_id="item-1", unit_id="u1"),
            priority=50,
            seq=2,
            scores=None,
        ),
        intent(state, PickCarouselParams(type=ActionType.PICK_CAROUSEL, option_index=1), seq=3),
        intent(
            state,
            PickItemChoiceParams(type=ActionType.PICK_ITEM_CHOICE, option_index=4),
            seq=4,
        ),
    )
    ctl = controller(executor=_Ok(), cfg=action_config(max_intents_per_tick=5))
    results = ctl.submit(rows, state)
    assert results[0].detail == "unit"
    assert results[1].status == "EXECUTED"
    assert results[2].status == "EXECUTED"
    assert results[3].status == "EXECUTED"
    assert results[4].detail == "index"


def test_rate_limit_per_tick_and_same_tick_interval() -> None:
    state = game(shop=(shop(0), shop(1), shop(2), shop(3)), gold=20, bench=(None, None, None, None))
    rows = tuple(intent(state, buy(slot), seq=slot) for slot in range(4))
    ctl = controller(executor=_Ok(), cfg=action_config(max_intents_per_tick=2))
    results = ctl.submit(rows, state)
    assert sum(item.status == "EXECUTED" for item in results) == 2
    assert results[3].error_code is ErrorCode.INTENT_REJECTED_RATE_LIMIT
    clock = {"now": 0.0}

    def tick() -> float:
        return clock["now"]

    limited = controller(
        executor=_Ok(),
        cfg=action_config(min_interval_ms=100, max_intents_per_tick=3),
        clock=tick,
    )
    one = game(shop=(shop(),), tick=2)
    assert limited.submit((intent(one, buy()),), one)[0].status == "EXECUTED"
    again = limited.submit((intent(one, buy(), seq=1),), one)
    assert again[0].detail == "interval"
    clock["now"] = 1.0
    later = game(shop=(shop(),), tick=3)
    assert limited.submit((intent(later, buy()),), later)[0].status == "EXECUTED"


def test_execute_failure_is_failed_and_surrender_stops_the_batch() -> None:
    class _Fail(SimExecutor):
        def execute(self, incoming: ActionIntent) -> object:
            from tft_automation.shared.enums import ErrorClass
            from tft_automation.shared.errors import TftError

            raise TftError(ErrorCode.ADAPTER_TIMEOUT, ErrorClass.TRANSIENT, {}, message="slow")

    state = game()
    ctl = controller(executor=_Fail())
    failed = ctl.submit((intent(state, surrender()),), state)
    assert failed[0].status == "FAILED"
    assert failed[0].error_code is ErrorCode.ADAPTER_TIMEOUT

    class _Surrender(SimExecutor):
        def execute(self, incoming: ActionIntent) -> object:
            return ActionResult(intent_id=incoming.intent_id, status="EXECUTED")

    state = game(shop=(shop(),))
    both = (
        intent(state, surrender(), priority=100, seq=0),
        intent(state, buy(), priority=40, seq=1),
    )
    done = controller(executor=_Surrender(), cfg=action_config(max_intents_per_tick=5))
    results = done.submit(both, state)
    assert results[0].status == "EXECUTED"
    assert results[1].detail == "surrender"


def test_stop_mid_batch_cancels_remaining_intents() -> None:
    signal = StopSignal()

    class _StopOnFirst(SimExecutor):
        def execute(self, incoming: ActionIntent) -> object:
            self.calls.append(incoming.intent_id)
            signal.set()
            return ActionResult(intent_id=incoming.intent_id, status="EXECUTED", executed_tick=1)

    state = game(shop=(shop(0), shop(1), shop(2)), gold=30, bench=(None, None, None))
    batch = tuple(intent(state, buy(slot), seq=slot, priority=40 - slot) for slot in range(3))
    gate = SafetyGate(signal)
    done = _StopOnFirst()
    ctl = controller(executor=done, gate=gate, cfg=action_config(max_intents_per_tick=5))
    results = ctl.submit(batch, state)
    assert results[0].status == "EXECUTED"
    assert all(item.status == "CANCELLED" and item.detail == "stopped" for item in results[1:])
    assert len(done.calls) == 1


def test_non_tft_error_from_executor_becomes_failed() -> None:
    class _Raise(SimExecutor):
        def execute(self, incoming: ActionIntent) -> object:
            raise RuntimeError("boom")

    log, memory = _logger()
    state = game(shop=(shop(),))
    ctl = controller(executor=_Raise())
    ctl._log = log.child(module="action_controller")  # type: ignore[attr-defined]
    results = ctl.submit((intent(state, buy()),), state)
    assert results[0].status == "FAILED"
    assert results[0].error_code is ErrorCode.STATE_INCONSISTENT
    assert results[0].detail == "RuntimeError"
    failed = [event for event in memory.snapshot() if event.type is EventType.INTENT_FAILED]
    assert failed
    assert failed[0].payload["intent_id"] == results[0].intent_id


def test_cancelled_results_are_logged_with_reason() -> None:
    log, memory = _logger()
    state = game(shop=(shop(),))
    signal = StopSignal()
    signal.set()
    ctl = controller(executor=_Ok(), gate=SafetyGate(signal))
    ctl._log = log.child(module="action_controller")  # type: ignore[attr-defined]
    results = ctl.submit((intent(state, buy()),), state)
    assert results[0].status == "CANCELLED"
    logged = [
        event
        for event in memory.snapshot()
        if event.type is EventType.INTENT_REJECTED and event.payload.get("status") == "CANCELLED"
    ]
    assert logged
    assert logged[0].payload["intent_id"] == results[0].intent_id
    assert logged[0].payload["reason"] == "stopped"


def test_suggest_only_never_calls_executor_and_hides_surrender() -> None:
    output = RecordingAdvisorOutput()
    state = game()
    ctl = controller(
        ExecutionMode.SUGGEST_ONLY,
        executor=None,
        features=policy(AdvisorFeature.MILESTONE_NOTICE),
        output=output,
    )
    # Fail-on-call spy is reachable if the SUGGEST path wrongly gains an executor.
    boom = BoomExecutor()
    ctl._executor = boom  # type: ignore[attr-defined]
    results = ctl.submit((intent(state, surrender(), priority=100),), state)
    assert boom.calls == 0
    assert results[0].status == "SUGGESTED"
    assert output.published[0].kind == "NOTICE"
    assert output.published[0].message_key == "notice.scenario_milestone"
    assert "surrender" not in output.published[0].message_key
    quiet = RecordingAdvisorOutput()
    blocked = controller(ExecutionMode.SUGGEST_ONLY, features=policy(), output=quiet)
    blocked._executor = boom  # type: ignore[attr-defined]
    hidden = blocked.submit((intent(state, surrender()),), state)
    assert boom.calls == 0
    assert hidden[0].status == "CANCELLED"
    assert hidden[0].detail == "FEATURE_DISABLED_BY_POLICY"
    assert quiet.published == []


def test_feature_gate_and_confirmed_component_and_spectating() -> None:
    state = game(shop=(shop(),))
    output = RecordingAdvisorOutput()
    ctl = controller(
        ExecutionMode.SUGGEST_ONLY,
        features=policy(),
        output=output,
    )
    results = ctl.submit((intent(state, buy()),), state)
    assert results[0].detail == "FEATURE_DISABLED_BY_POLICY"
    assert output.published == []
    enabled = controller(
        ExecutionMode.SUGGEST_ONLY,
        features=policy(AdvisorFeature.SHOP_MARKS, AdvisorFeature.ITEM_CRAFT),
        output=output,
    )
    published = enabled.submit((intent(state, buy(), seq=1),), state)
    assert published[0].status == "SUGGESTED"
    watching = game(spectating=True)
    cleared = RecordingAdvisorOutput()
    spectator = controller(
        ExecutionMode.SUGGEST_ONLY,
        features=policy(AdvisorFeature.MILESTONE_NOTICE),
        output=cleared,
    )
    spectated = spectator.submit((intent(watching, surrender()),), watching)
    assert spectated[0].detail == "spectating"
    assert cleared.cleared == 1
    assert cleared.published == []
    owned = game(
        items=(item(),),
        board=(unit("u1", bench=None),),
        bench=(),
    )
    equip = intent(
        owned,
        EquipItemParams(type=ActionType.EQUIP_ITEM, item_instance_id="item-1", unit_id="u1"),
        seq=3,
    )
    craft = RecordingAdvisorOutput()
    hinted = controller(
        ExecutionMode.SUGGEST_ONLY,
        features=policy(AdvisorFeature.ITEM_CRAFT),
        output=craft,
    )
    assert hinted.submit((equip,), owned)[0].status == "SUGGESTED"
    assert craft.published[0].params["recommended"] == 0
    assert craft.published[0].feature is AdvisorFeature.ITEM_CRAFT

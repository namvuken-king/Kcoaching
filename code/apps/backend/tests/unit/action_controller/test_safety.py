"""S-04, S-05, and I-04. SUGGEST_ONLY never receives an executor."""

import random

import pytest
from tests.unit.action_controller.conftest import (
    BoomExecutor,
    controller,
    game,
    intent,
    policy,
    shop,
)

from tft_automation.advisor_output import RecordingAdvisorOutput
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    ErrorCode,
    ExecutionMode,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.actions import (
    BuyChampionParams,
    BuyXpParams,
    NoopParams,
    RerollShopParams,
    SellChampionParams,
    SurrenderParams,
)

pytestmark = [pytest.mark.unit, pytest.mark.safety]


def test_s04_constructor_rejects_a_mismatched_executor() -> None:
    boom = BoomExecutor()
    with pytest.raises(TftError) as missing:
        controller(ExecutionMode.EXECUTE, executor=None)
    assert missing.value.code is ErrorCode.SAFETY_VIOLATION
    with pytest.raises(TftError) as extra:
        controller(ExecutionMode.SUGGEST_ONLY, executor=boom)
    assert extra.value.code is ErrorCode.SAFETY_VIOLATION
    assert boom.calls == 0


@pytest.mark.integration
def test_s05_and_i04_suggest_only_never_executes() -> None:
    boom = BoomExecutor()
    with pytest.raises(TftError):
        controller(ExecutionMode.SUGGEST_ONLY, executor=boom)
    output = RecordingAdvisorOutput()
    ctl = controller(
        ExecutionMode.SUGGEST_ONLY,
        executor=None,
        features=policy(*AdvisorFeature),
        output=output,
    )
    rng = random.Random(5)
    state = game(shop=(shop(),), gold=30, hp=40)
    kinds = (
        BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0),
        SellChampionParams(type=ActionType.SELL_CHAMPION, unit_id="u1"),
        BuyXpParams(type=ActionType.BUY_XP),
        RerollShopParams(type=ActionType.REROLL_SHOP),
        SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone"),
        NoopParams(type=ActionType.NOOP, reason_code="FIELD_WEAK"),
    )
    built = []
    for index in range(1000):
        params = kinds[rng.randrange(len(kinds))]
        stale = "dead" if rng.random() < 0.2 else None
        scores = {"gold_cost": 4.0} if isinstance(params, BuyXpParams | RerollShopParams) else None
        built.append(intent(state, params, seq=index, state_hash=stale, scores=scores))
    for offset in range(0, len(built), 8):
        batch = tuple(built[offset : offset + 8])
        results = ctl.submit(batch, state)
        assert results
        assert {item.status for item in results} <= {"SUGGESTED", "REJECTED", "CANCELLED"}
    assert boom.calls == 0
    assert ctl.routed
    for item in output.published:
        if item.kind == "ACTION":
            assert item.message_key.startswith("suggest.")
    assert all(item.message_key != "suggest.surrender" for item in output.published)
    notices = [item for item in output.published if item.kind == "NOTICE"]
    assert notices
    assert {item.message_key for item in notices} == {"notice.scenario_milestone"}

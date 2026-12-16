"""Property tests: a decide call never spends more gold than the player has."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from tests.decision_factory import bench_unit, board_unit, context, game, mini_catalog, shop

from tft_automation.resource_management import ResourceManagement
from tft_automation.shared.enums import ActionType

pytestmark = pytest.mark.unit

_MARK = settings(max_examples=30, deadline=None)


@_MARK
@given(
    gold=st.integers(0, 80),
    level=st.integers(1, 8),
    board_n=st.integers(0, 4),
    bench_n=st.integers(0, 4),
    cost=st.integers(1, 5),
)
def test_spend_is_bounded_and_deterministic(
    gold: int,
    level: int,
    board_n: int,
    bench_n: int,
    cost: int,
) -> None:
    count = min(board_n, level)
    board = tuple(
        board_unit(f"u{index}", "c_bramble", "ABCD"[index // 7], (index % 7) + 1)
        for index in range(count)
    )
    bench = tuple(bench_unit(f"b{index}", "c_flint", index) for index in range(bench_n))
    state = game(
        gold=gold,
        level=level,
        board=board,
        bench=bench,
        shop=shop(("c_bramble", cost)),
    )
    ctx = context(state)
    module = ResourceManagement()
    first = module.decide(state, ctx)
    second = module.decide(state, ctx)
    assert first.model_dump() == second.model_dump()
    rules = mini_catalog().economy_rules()
    spent = 0
    shop_empty = not state.shop or all(slot is None for slot in state.shop)
    for intent in first.intents:
        kind = intent.params.type
        if kind is ActionType.NOOP:
            # NOOP only when the offered shop is truly empty / all-None.
            assert intent.params.reason_code == "POOL_EXHAUSTED"
            assert shop_empty
            continue
        if kind is ActionType.BUY_CHAMPION:
            slot = state.shop[intent.params.shop_slot]
            assert slot is not None
            spent += slot.cost
        elif kind is ActionType.BUY_XP:
            spent += rules.xp_buy_cost
        elif kind is ActionType.REROLL_SHOP:
            spent += rules.reroll_cost
        elif kind is ActionType.PLACE_UNIT or kind is ActionType.SELL_CHAMPION:
            assert any(unit.unit_id == intent.params.unit_id for unit in bench)
    assert spent <= gold
    # This strategy always stocks one buyable slot — must not emit POOL_EXHAUSTED.
    assert not any(intent.params.type is ActionType.NOOP for intent in first.intents)

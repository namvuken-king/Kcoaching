"""Table-driven board and gold decisions."""

import pytest
from tests.decision_factory import (
    bench_unit,
    board_unit,
    context,
    game,
    mini_scenario,
    shop,
    stage,
    weak,
)

from tft_automation.gameplay_scenario.schema import LevelUpRule, RollRule
from tft_automation.resource_management import ResourceManagement
from tft_automation.resource_management.module import _params
from tft_automation.resource_management.plan import Planned, plan_resource
from tft_automation.shared.contracts.catalog import EconomyRules
from tft_automation.shared.contracts.protocols import DecisionContext
from tft_automation.shared.enums import ActionType

pytestmark = pytest.mark.unit


def _decide(state: object, scenario: object | None = None) -> object:
    module = ResourceManagement()
    return module.decide(state, context(state, scenario))  # type: ignore[arg-type]


def _kinds(state: object, scenario: object | None = None) -> tuple[str, ...]:
    result = _decide(state, scenario)
    return tuple(intent.params.type.value for intent in result.intents)  # type: ignore[attr-defined]


def test_exhausted_shop_emits_noop_pool_exhausted() -> None:
    """TESTING_PLAN: empty shop or all-None slots → NOOP intent (reason POOL_EXHAUSTED).

    Chose ActionIntent NOOP over Diagnostic: DATA_FLOW §2.2 lists POOL_EXHAUSTED as a
    NOOP reason_code; SM lifecycle POOL_EXHAUSTED from Diagnostic remains separate.
    """
    empty = game(level=3, gold=30, board=(), bench=(), shop=())
    empty_result = _decide(empty)
    noop = [intent for intent in empty_result.intents if intent.params.type is ActionType.NOOP]
    assert len(noop) == 1
    assert noop[0].params.reason_code == "POOL_EXHAUSTED"
    assert noop[0].reason_code == "POOL_EXHAUSTED"
    blanks = game(level=3, gold=30, board=(), bench=(), shop=(None, None, None))
    blank_result = _decide(blanks)
    blank_noop = [
        intent for intent in blank_result.intents if intent.params.type is ActionType.NOOP
    ]
    assert len(blank_noop) == 1
    assert blank_noop[0].params.reason_code == "POOL_EXHAUSTED"
    # Non-empty shop that simply misses targets is not "exhausted".
    miss = mini_scenario().model_copy(
        update={
            "economy": mini_scenario().economy.model_copy(update={"fill_board_fallback": "none"})
        }
    )
    stocked = game(
        level=1,
        gold=30,
        board=(),
        bench=(),
        shop=shop(("c_tide", 1)),
    )
    stocked_kinds = _kinds(stocked, miss)
    assert "NOOP" not in stocked_kinds


def test_place_then_level_and_buy_respect_gold_floors() -> None:
    placed = game(
        level=2,
        gold=30,
        board=(),
        bench=(bench_unit("b0", "c_bramble", 0),),
        shop=(),
    )
    result = _decide(placed)
    assert _kinds(placed) == ("PLACE_UNIT", "NOOP", "BUY_XP")
    assert result.intents[0].params.to.row == "A"  # type: ignore[attr-defined]
    assert result.intents[0].params.to.col == 1  # type: ignore[attr-defined]
    assert result.intents[1].params.reason_code == "POOL_EXHAUSTED"  # type: ignore[attr-defined]
    bought = game(level=1, gold=15, board=(), bench=(), shop=shop(("c_bramble", 1)))
    buy = _decide(bought)
    assert _kinds(bought) == ("BUY_CHAMPION",)
    assert buy.intents[0].params.shop_slot == 0  # type: ignore[attr-defined]
    assert buy.intents[0].priority == 40  # type: ignore[attr-defined]
    broke = game(level=1, gold=6, board=(), bench=(), shop=shop(("c_bramble", 1)))
    assert _kinds(broke) == ()
    rich = game(
        level=1,
        gold=55,
        stage=stage("1-1"),
        board=(),
        bench=(),
        shop=shop(("c_bramble", 6)),
    )
    assert _kinds(rich) == ()


def test_xp_roll_stage_windows_and_derived_stage() -> None:
    full = tuple(board_unit(f"u{i}", "c_bramble", "ABCD"[i // 7], (i % 7) + 1) for i in range(5))
    rolling = game(stage=stage("3-2"), level=5, gold=60, board=full, bench=())
    assert _kinds(rolling) == ("BUY_XP", "REROLL_SHOP")
    tight = game(stage=stage("3-2"), level=5, gold=52, board=full, bench=())
    assert _kinds(tight) == ("BUY_XP",)
    early = game(
        stage=stage("1-1"),
        level=2,
        gold=30,
        board=(board_unit("u0", "c_bramble"), board_unit("u1", "c_moss", "A", 2)),
        bench=(),
    )
    assert _kinds(early) == ()
    derived = game(
        stage=stage("3-2"),
        level=5,
        gold=60,
        board=full,
        bench=(),
        derived_fields=("stage",),
    )
    assert _kinds(derived) == ()
    ready = game(stage=stage("2-1"), level=4, gold=60, board=full[:4], bench=())
    assert _kinds(ready) == ("REROLL_SHOP",)


def test_sell_cheapest_fallback_cap_and_spectating() -> None:
    board = tuple(board_unit(f"u{i}", "c_bramble", "ABCD"[i // 7], (i % 7) + 1) for i in range(8))
    bench = tuple(bench_unit(f"b{i}", "c_oak", i) for i in range(9))
    crowded = game(stage=stage("1-1"), level=8, gold=20, board=board, bench=bench)
    sold = _decide(crowded)
    assert _kinds(crowded) == ("SELL_CHAMPION",)
    assert sold.intents[0].params.unit_id == "b8"  # type: ignore[attr-defined]
    quiet = mini_scenario().model_copy(
        update={
            "economy": mini_scenario().economy.model_copy(update={"sell_when_bench_full": False})
        }
    )
    assert _kinds(crowded, quiet) == ()
    cheap = game(
        stage=stage("1-1"),
        level=1,
        gold=55,
        board=(),
        bench=(),
        shop=shop(("c_tide", 4), ("c_oak", 3)),
    )
    picked = _decide(cheap)
    assert picked.intents[0].params.shop_slot == 1  # type: ignore[attr-defined]
    assert picked.intents[0].reason_code == "BUY_FALLBACK"  # type: ignore[attr-defined]
    no_fallback = mini_scenario().model_copy(
        update={
            "economy": mini_scenario().economy.model_copy(update={"fill_board_fallback": "none"})
        }
    )
    assert _kinds(cheap, no_fallback) == ()
    capped = mini_scenario().model_copy(
        update={"board": mini_scenario().board.model_copy(update={"fill_max_actions_per_round": 1})}
    )
    opening = game(level=2, gold=30, board=(), bench=(bench_unit("b0", "c_bramble", 0),), shop=())
    assert _kinds(opening, capped) == ("PLACE_UNIT",)
    watching = game(level=2, gold=30, spectating=True, bench=(bench_unit("b0", "c_bramble", 0),))
    assert _kinds(watching) == ()
    unsure = game(
        level=2,
        gold=30,
        readings=weak("gold"),
        bench=(bench_unit("b0", "c_bramble", 0),),
    )
    paused = _decide(unsure)
    assert paused.intents[0].params.reason_code == "FIELD_WEAK"  # type: ignore[attr-defined]


def test_sells_to_free_a_bench_slot_before_buying() -> None:
    scenario = mini_scenario().model_copy(
        update={
            "board": mini_scenario().board.model_copy(
                update={"formation": {"tank": ("A1",), "carry": ("D2",), "support": ("C1",)}}
            )
        }
    )
    state = game(
        stage=stage("1-1"),
        level=2,
        gold=55,
        board=(board_unit("u0", "c_bramble"),),
        bench=tuple(bench_unit(f"b{i}", "c_bramble", i) for i in range(9)),
        shop=shop(("c_flint", 1)),
    )
    result = _decide(state, scenario)
    assert _kinds(state, scenario) == ("SELL_CHAMPION", "BUY_CHAMPION")
    assert result.intents[1].params.shop_slot == 0  # type: ignore[attr-defined]
    again = _decide(state, scenario)
    assert again.model_dump() == result.model_dump()  # type: ignore[attr-defined]


def _ctx(
    state: object,
    scenario: object | None = None,
    catalog: object | None = None,
    **bags: object,
) -> DecisionContext:
    base = context(state, scenario)  # type: ignore[arg-type]
    values = dict(base.params.values)
    for name, patch in bags.items():
        bag = dict(values[name])  # type: ignore[arg-type]
        assert isinstance(patch, dict)
        bag.update(patch)
        values[name] = bag
    return DecisionContext(
        catalog=base.catalog if catalog is None else catalog,  # type: ignore[arg-type]
        directive=base.directive,
        params=base.params.model_copy(update={"values": values}),
        capabilities=base.capabilities,
    )


class _EconomyView:
    def __init__(self, inner: object, rules: EconomyRules) -> None:
        self._inner = inner
        self._rules = rules

    def economy_rules(self) -> EconomyRules:
        return self._rules

    def __getattr__(self, name: str) -> object:
        return getattr(self._inner, name)


def test_invalid_cells_bad_stages_and_interest_block_spends() -> None:
    cells = mini_scenario().model_copy(
        update={
            "board": mini_scenario().board.model_copy(
                update={"formation": {"tank": ("Z1",), "carry": ("AX",), "support": ("A8",)}}
            )
        }
    )
    parked = game(
        stage=stage("1-1"),
        level=4,
        gold=10,
        board=(),
        bench=(
            bench_unit("b0", "c_bramble", 0),
            bench_unit("b1", "c_flint", 1),
            bench_unit("b2", "c_moss", 2),
        ),
        shop=(),
    )
    assert _kinds(parked, cells) == ("NOOP",)
    assert _decide(parked, cells).intents[0].params.reason_code == "POOL_EXHAUSTED"  # type: ignore[attr-defined]
    assert _params(Planned(ActionType.PLACE_UNIT, "PLACE")) is None
    full = tuple(board_unit(f"u{i}", "c_bramble", "ABCD"[i // 7], (i % 7) + 1) for i in range(7))
    tight = game(stage=stage("3-2"), level=7, gold=51, board=full, bench=())
    assert _kinds(tight) == ()
    blocked = mini_scenario().model_copy(
        update={
            "economy": mini_scenario().economy.model_copy(
                update={
                    "level_up_rules": (LevelUpRule(from_stage="nope", target_level=9, gold_min=0),),
                    "roll_rules": (
                        RollRule(
                            from_stage="later",
                            to_stage="nope",
                            roll_if_gold_above=0,
                            keep_at_least=0,
                        ),
                    ),
                }
            )
        }
    )
    rolling = game(stage=stage("3-2"), level=5, gold=60, board=full[:5], bench=())
    assert _kinds(rolling, blocked) == ()
    quiet = mini_scenario().model_copy(
        update={
            "economy": mini_scenario().economy.model_copy(update={"sell_when_bench_full": False})
        }
    )
    crowded = game(
        stage=stage("1-1"),
        level=2,
        gold=55,
        board=(board_unit("u0", "c_oak", "B", 1),),
        bench=tuple(bench_unit(f"b{i}", "c_oak", i) for i in range(9)),
        shop=shop(("c_flint", 1)),
    )
    assert _kinds(crowded, quiet) == ()
    blank = game(gold=None, level=None)
    assert plan_resource(blank, context(blank)) == []


def test_zero_catalog_costs_roles_and_board_zones() -> None:
    from tests.decision_factory import mini_catalog

    rules = (
        mini_catalog()
        .economy_rules()
        .model_copy(update={"xp_buy_cost": 0, "reroll_cost": 0, "bench_size": 1})
    )
    catalog = _EconomyView(mini_catalog(), rules)
    open_shop = mini_scenario().model_copy(
        update={
            "economy": mini_scenario().economy.model_copy(
                update={"min_gold_reserve": 0, "interest_breakpoints": ()}
            )
        }
    )
    buying = game(
        stage=stage("1-1"),
        level=3,
        gold=30,
        board=(board_unit("u0", "c_oak", "B", 1),),
        bench=(),
        shop=shop(("c_oak", 1), ("c_tide", 1)),
    )
    bought = ResourceManagement().decide(buying, _ctx(buying, open_shop, catalog))
    assert tuple(intent.params.type for intent in bought.intents) == (ActionType.BUY_CHAMPION,)
    leveling = game(
        stage=stage("2-1"),
        level=2,
        gold=30,
        board=(board_unit("u0", "c_oak", "B", 1), board_unit("u1", "c_tide", "B", 2)),
        bench=(),
    )
    leveled = ResourceManagement().decide(leveling, _ctx(leveling, catalog=catalog))
    assert tuple(intent.params.type for intent in leveled.intents) == (ActionType.BUY_XP,)
    stalled = game(
        stage=stage("3-2"),
        level=7,
        gold=60,
        board=tuple(
            board_unit(f"u{i}", "c_bramble", "ABCD"[i // 7], (i % 7) + 1) for i in range(7)
        ),
        bench=(),
    )
    paused = ResourceManagement().decide(
        stalled,
        _ctx(stalled, catalog=catalog, economy={"xp_cost": "nope", "reroll_cost": False}),
    )
    assert paused.intents == ()
    unplaced = game(
        stage=stage("1-1"),
        level=2,
        gold=10,
        board=(),
        bench=(bench_unit("b0", "c_bramble", 0),),
    )
    skipped = ResourceManagement().decide(
        unplaced,
        _ctx(unplaced, board={"roles": "nope", "formation": "cluster"}),
    )
    assert tuple(intent.params.type for intent in skipped.intents) == (ActionType.NOOP,)
    assert skipped.intents[0].params.reason_code == "POOL_EXHAUSTED"
    mixed = game(
        stage=stage("1-1"),
        level=3,
        gold=10,
        board=(bench_unit("on_board", "c_oak", 0),),
        bench=(board_unit("on_bench", "c_flint", "D", 2),),
        shop=shop(("c_bramble", 99)),
    )
    placed = _decide(mixed)
    assert _kinds(mixed) == ("PLACE_UNIT",)
    assert placed.intents[0].params.unit_id == "on_bench"  # type: ignore[attr-defined]

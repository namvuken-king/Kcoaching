"""Augment scoring, ties, and unreadable offers."""

import pytest
from tests.decision_factory import context, game, mini_scenario

from tft_automation.augment_selection import AugmentSelection
from tft_automation.gameplay_scenario.schema import AugmentWeights
from tft_automation.shared.contracts.protocols import DecisionContext
from tft_automation.shared.enums import ActionType, Phase
from tft_automation.shared.models.units import AugmentOffer

pytestmark = pytest.mark.unit


def _plan(priority: float, tier: float, comp: float, **extra: object) -> object:
    augments = mini_scenario().augments.model_copy(
        update={
            "weights": AugmentWeights(priority=priority, tier=tier, comp_fit=comp),
            **extra,
        }
    )
    return mini_scenario().model_copy(update={"augments": augments})


def _offers(*ids: str | None) -> tuple[AugmentOffer, ...]:
    return tuple(
        AugmentOffer(index=index, augment_id=augment_id) for index, augment_id in enumerate(ids)
    )


def _index(ids: tuple[str | None, ...], scenario: object) -> int:
    state = game(phase=Phase.AUGMENT_SELECT, offered_augments=_offers(*ids))
    result = AugmentSelection().decide(state, context(state, scenario))  # type: ignore[arg-type]
    assert result.intents[0].params.type is ActionType.SELECT_AUGMENT
    return result.intents[0].params.index


def test_priority_tier_comp_and_tie_break() -> None:
    assert _index(("aug_silver_b", "aug_gold"), _plan(1, 0, 0)) == 1
    assert _index(("aug_gold", "aug_power"), _plan(0, 1, 0)) == 1
    assert _index(("aug_item", "aug_power"), _plan(0, 0, 1)) == 1
    tied = _plan(0, 1, 0, tier_scores={"silver": 1.0, "gold": 1.0, "prismatic": 1.0})
    assert _index(("aug_power", "aug_gold"), tied) == 0
    state = game(phase=Phase.AUGMENT_SELECT, offered_augments=_offers("aug_gold"))
    result = AugmentSelection().decide(state, context(state, _plan(1, 0, 0)))  # type: ignore[arg-type]
    assert result.intents[0].params.index == 0
    assert result.diagnostics[0].code == "AUGMENT_SCORES"
    assert result.intents[0].scores is not None
    assert result.intents[0].expires_tick == state.tick + 5
    again = AugmentSelection().decide(state, context(state, _plan(1, 0, 0)))  # type: ignore[arg-type]
    assert again.model_dump() == result.model_dump()


def test_alias_unreadable_unknown_and_empty() -> None:
    assert _index(("aug_silver_b", "aug_gold_alt"), _plan(1, 0, 0)) == 1
    blank = game(
        phase=Phase.AUGMENT_SELECT,
        offered_augments=(
            AugmentOffer(index=0, augment_id=None),
            AugmentOffer(index=1, augment_id="aug_gold"),
        ),
    )
    unreadable = AugmentSelection().decide(blank, context(blank))
    assert unreadable.intents[0].params.reason_code == "AUGMENT_UNREADABLE"
    missing = game(phase=Phase.AUGMENT_SELECT, offered_augments=_offers("missing_aug"))
    unknown = AugmentSelection().decide(missing, context(missing))
    assert unknown.intents[0].params.reason_code == "AUGMENT_UNKNOWN"
    assert AugmentSelection().decide(game(offered_augments=()), context(game())).intents == ()


def test_non_numeric_weights_score_as_zero() -> None:
    """≥3 offers: non-numeric weight/tier must not change ranking (treated as 0)."""
    # aug_gold_b is catalog tier=gold; silvers are tier=silver. priority_list ranks
    # aug_gold_b after several others — a mistaken non-zero priority weight can still
    # prefer it, so we zero every weight and prove tie-break picks index 0.
    ids = ("aug_silver_c", "aug_silver_b", "aug_gold_b")
    state = game(phase=Phase.AUGMENT_SELECT, offered_augments=_offers(*ids))
    ctx = context(state)
    values = dict(ctx.params.values)
    augments = dict(values["augments"])
    weights = dict(augments["weights"])
    weights["priority"] = "high"
    weights["tier"] = "medium"
    weights["comp_fit"] = "low"
    augments["weights"] = weights
    scores = dict(augments["tier_scores"])
    scores["silver"] = "x"
    scores["gold"] = "y"
    scores["prismatic"] = "z"
    augments["tier_scores"] = scores
    values["augments"] = augments
    result = AugmentSelection().decide(
        state,
        DecisionContext(
            catalog=ctx.catalog,
            directive=ctx.directive,
            params=ctx.params.model_copy(update={"values": values}),
            capabilities=ctx.capabilities,
        ),
    )
    assert len(state.offered_augments) >= 3
    assert result.intents[0].params.index == 0
    assert result.intents[0].scores is not None
    assert result.intents[0].scores["total"] == 0.0
    # Numeric tier alone picks gold-tier aug_gold_b (index 2); proves "high" was unused.
    numeric = AugmentSelection().decide(state, context(state, _plan(0, 1, 0)))
    assert numeric.intents[0].params.index == 2

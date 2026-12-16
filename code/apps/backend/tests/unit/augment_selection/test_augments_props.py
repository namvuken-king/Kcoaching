"""Chosen augment indexes stay inside the offer list."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from tests.decision_factory import context, game

from tft_automation.augment_selection import AugmentSelection
from tft_automation.shared.enums import ActionType, Phase
from tft_automation.shared.models.units import AugmentOffer

pytestmark = pytest.mark.unit

_IDS = (
    "aug_gold",
    "aug_item",
    "aug_power",
    "aug_silver_b",
    "aug_silver_c",
    "aug_gold_b",
    "aug_gold_c",
)
_MARK = settings(max_examples=25, deadline=None)


@_MARK
@given(st.lists(st.sampled_from(_IDS), min_size=1, max_size=3))
def test_selection_index_is_in_range_and_stable(ids: list[str]) -> None:
    offers = tuple(
        AugmentOffer(index=index, augment_id=augment_id) for index, augment_id in enumerate(ids)
    )
    state = game(phase=Phase.AUGMENT_SELECT, offered_augments=offers)
    ctx = context(state)
    module = AugmentSelection()
    first = module.decide(state, ctx)
    second = module.decide(state, ctx)
    assert first.model_dump() == second.model_dump()
    assert len(first.intents) == 1
    assert first.intents[0].params.type is ActionType.SELECT_AUGMENT
    assert 0 <= first.intents[0].params.index < len(ids)

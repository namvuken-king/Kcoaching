"""B-02: decision p95 stays within quality.decision_p95_ms."""

import time

import pytest
from tests.decision_factory import context, game, item, mini_scenario
from tests.support import load

from tft_automation.augment_selection import AugmentSelection
from tft_automation.item_management import ItemManagement
from tft_automation.resource_management import ResourceManagement
from tft_automation.shared.enums import Phase
from tft_automation.shared.models.units import AugmentOffer

pytestmark = [pytest.mark.unit, pytest.mark.benchmark]

_CALLS = 10_000


def test_decision_p95_meets_budget() -> None:
    limit = load("test").config.quality.decision_p95_ms
    item_state = game(items=(item("rage", "i_rage"),))
    resource_state = game(gold=40, level=2)
    augment_state = game(
        phase=Phase.AUGMENT_SELECT,
        offered_augments=(
            AugmentOffer(index=0, augment_id="aug_gold"),
            AugmentOffer(index=1, augment_id="aug_power"),
            AugmentOffer(index=2, augment_id="aug_item"),
        ),
    )
    pairs = (
        (ItemManagement(), item_state, context(item_state)),
        (ResourceManagement(), resource_state, context(resource_state, mini_scenario())),
        (AugmentSelection(), augment_state, context(augment_state)),
    )
    for module, state, ctx in pairs:
        samples: list[float] = []
        for _ in range(_CALLS):
            started = time.perf_counter()
            module.decide(state, ctx)
            samples.append((time.perf_counter() - started) * 1000)
        samples.sort()
        p95 = samples[int(len(samples) * 0.95) - 1]
        assert p95 <= limit

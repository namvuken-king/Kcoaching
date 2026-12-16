"""Property tests for item decisions."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from tests.decision_factory import board_unit, context, game, item

from tft_automation.item_management import ItemManagement
from tft_automation.shared.enums import ActionType

pytestmark = pytest.mark.unit

_MARK = settings(max_examples=25, deadline=None)


@_MARK
@given(
    completed=st.integers(0, 3),
    components=st.integers(0, 2),
    units=st.integers(1, 3),
)
def test_equips_stay_on_real_units_and_within_the_cap(
    completed: int,
    components: int,
    units: int,
) -> None:
    board = tuple(
        board_unit(
            f"u{index}",
            "c_bramble" if index == 0 else "c_moss",
            "ABCD"[index // 7],
            (index % 7) + 1,
        )
        for index in range(units)
    )
    instances = tuple(item(f"done{index}", "i_rage") for index in range(completed))
    instances += tuple(item(f"comp{index}", "i_rod") for index in range(components))
    state = game(level=max(units, 1), board=board, items=instances)
    ctx = context(state)
    module = ItemManagement()
    first = module.decide(state, ctx)
    second = module.decide(state, ctx)
    assert first.model_dump() == second.model_dump()
    limit = ctx.params.values["items"]["max_per_unit"]
    counts = {unit.unit_id: len(unit.item_ids) for unit in board}
    known_items = {row.item_instance_id for row in instances}
    known_units = set(counts)
    for intent in first.intents:
        assert intent.params.type is not ActionType.NOOP
        if intent.params.type is ActionType.EQUIP_ITEM:
            assert intent.params.item_instance_id in known_items
            assert intent.params.unit_id in known_units
            counts[intent.params.unit_id] += 1
    assert all(count <= limit for count in counts.values())

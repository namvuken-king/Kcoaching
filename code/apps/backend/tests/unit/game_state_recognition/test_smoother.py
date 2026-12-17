"""StateSmoother: first value, change, and held (GAMEPLAY §3)."""

import pytest

from tft_automation.game_state_recognition.smoother import StateSmoother
from tft_automation.shared.models.readings import FieldReading

pytestmark = pytest.mark.unit


def test_first_value_needs_confirm_frames() -> None:
    smoother = StateSmoother(3, 3)
    reading = FieldReading(value="10", confidence=1, margin=1, weak=False)
    one = smoother.apply({"gold": reading})
    assert one["gold"].weak is True and one["gold"].value == "10"
    two = smoother.apply({"gold": reading})
    assert two["gold"].weak is True
    three = smoother.apply({"gold": reading})
    assert three["gold"].weak is False and three["gold"].value == "10"


def test_value_change_holds_until_confirmed() -> None:
    smoother = StateSmoother(2, 2)
    ten = FieldReading(value="10", confidence=1, margin=1, weak=False)
    smoother.apply({"gold": ten})
    smoother.apply({"gold": ten})
    eleven = FieldReading(value="11", confidence=1, margin=1, weak=False)
    held = smoother.apply({"gold": eleven})
    assert held["gold"].value == "10" and held["gold"].weak is True
    done = smoother.apply({"gold": eleven})
    assert done["gold"].value == "11" and done["gold"].weak is False


def test_held_value_is_marked_weak() -> None:
    smoother = StateSmoother(2, 2)
    ten = FieldReading(value="10", confidence=1, margin=1, weak=False)
    smoother.apply({"gold": ten})
    smoother.apply({"gold": ten})
    weak = FieldReading(value=None, confidence=0.1, margin=0, weak=True)
    held = smoother.apply({"gold": weak})
    assert held["gold"].value == "10"
    assert held["gold"].weak is True

"""compare_state field scores (P5 L6). RED if compare_state always returns 1.0."""

from __future__ import annotations

import pytest
from tests.decision_factory import game, stage

from tft_automation.game_state_recognition.evaluator import compare_state
from tft_automation.shared.enums import Phase
from tft_automation.shared.models.labels import LabeledState

pytestmark = pytest.mark.unit


def _truth(**overrides: object) -> LabeledState:
    body: dict[str, object] = {
        "phase": Phase.PLANNING,
        "stage": "2-1",
        "gold": 20,
        "hp": 80,
        "level": 5,
        "shop": ("c_bramble", None, None, None, None),
        "board": {},
        "bench": (None, None, None),
        "augments": (),
        "carousel": (),
        "item_choices": (),
        "items": (),
        "spectating": False,
        "started_mid_match": False,
        "player_name": None,
    }
    body.update(overrides)
    return LabeledState(**body)  # type: ignore[arg-type]


def test_compare_state_perfect_match() -> None:
    pred = game(phase=Phase.PLANNING, stage=stage("2-1"), gold=20, hp=80, level=5)
    scores = compare_state(pred, _truth())
    assert scores["phase"] == 1.0
    assert scores["gold_hp_level"] == 1.0
    assert scores["stage_round"] == 1.0


def test_compare_state_wrong_fields_score_zero() -> None:
    pred = game(phase=Phase.COMBAT, stage=stage("9-9"), gold=1, hp=1, level=1)
    scores = compare_state(pred, _truth())
    assert scores["phase"] == 0.0
    assert scores["stage_round"] == 0.0
    assert scores["gold_hp_level"] == 0.0
    assert any(value < 1.0 for value in scores.values())


def test_compare_state_missing_pred_fields_score_below_one() -> None:
    pred = game(phase=Phase.PLANNING, stage=None, gold=None, hp=None, level=None)
    scores = compare_state(pred, _truth())
    assert scores["stage_round"] == 0.0
    assert scores["gold_hp_level"] == 0.0

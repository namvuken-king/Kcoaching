"""Stage order, hashes, errors, features, and constants."""

import pytest
from pydantic import ValidationError

from tft_automation.config.schema_app import AppConfig
from tft_automation.shared.constants import DRIVE_ENABLED_LIVE, LIVE_HAS_EXECUTE, SCHEMA_VERSION
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    ErrorClass,
    ErrorCode,
    Mode,
    Phase,
    ReadingSource,
)
from tft_automation.shared.errors import TftError, error_class_for
from tft_automation.shared.features import feature_for_action
from tft_automation.shared.models.game_state import GameState, assert_catalog_bounds
from tft_automation.shared.models.readings import FieldReading
from tft_automation.shared.models.units import BoardPos, UnitInstance
from tft_automation.shared.net import is_loopback_host
from tft_automation.shared.policy_rules import reference_present
from tft_automation.shared.stage import StagePoint, compare_stage_labels
from tft_automation.shared.state_hash import hash_decision_payload

pytestmark = pytest.mark.unit


def _state(**updates: object) -> GameState:
    payload: dict[str, object] = {
        "source": Mode.SIMULATOR,
        "session_id": "s",
        "match_id": "m",
        "tick": 1,
        "ts": "2026-01-01T00:00:00Z",
        "phase": Phase.PLANNING,
        "gold": 4,
    }
    payload.update(updates)
    return GameState.model_validate(payload)


def test_stage_order_is_numeric() -> None:
    assert compare_stage_labels("3-5", "3-10") == -1
    assert compare_stage_labels("3-10", "3-5") == 1
    assert compare_stage_labels("4-1", "4-1") == 0
    point = StagePoint.parse("3-10")
    assert point.label == "3-10"
    assert point > StagePoint.parse("3-5")
    with pytest.raises(ValueError):
        StagePoint.parse("3-0")


def test_loopback_and_reference_helpers() -> None:
    assert is_loopback_host("127.0.0.1")
    assert is_loopback_host("localhost")
    assert is_loopback_host("::1")
    assert not is_loopback_host("8.8.8.8")
    assert not is_loopback_host("not-an-ip")
    assert reference_present(" REF ")
    assert not reference_present(None)
    assert not reference_present("  ")


def test_error_classes_cover_every_code() -> None:
    fatal = {
        ErrorCode.CFG_INVALID,
        ErrorCode.SAFETY_VIOLATION,
        ErrorCode.SCENARIO_INVALID,
        ErrorCode.CATALOG_MISSING,
        ErrorCode.DATASET_NOT_FOUND,
        ErrorCode.RECOVERY_EXHAUSTED,
        ErrorCode.SIM_INVARIANT_BROKEN,
        ErrorCode.STOP_REQUESTED,
        ErrorCode.MODEL_CONTRACT_MISMATCH,
    }
    transient = {
        ErrorCode.ADAPTER_TIMEOUT,
        ErrorCode.ADAPTER_UNAVAILABLE,
        ErrorCode.FRAME_CAPTURE_FAILED,
        ErrorCode.RECOGNITION_LOW_CONFIDENCE,
        ErrorCode.INTENT_REJECTED_STALE,
        ErrorCode.INTENT_REJECTED_PRECONDITION,
        ErrorCode.INTENT_REJECTED_RATE_LIMIT,
        ErrorCode.INFERENCE_TIMEOUT,
    }
    for code in ErrorCode:
        mapped = error_class_for(code)
        if code in fatal:
            assert mapped is ErrorClass.FATAL
        elif code in transient:
            assert mapped is ErrorClass.TRANSIENT
        else:
            assert mapped is ErrorClass.RECOVERABLE
    error = TftError(ErrorCode.CFG_INVALID, ErrorClass.FATAL, {"rules": ["V-05"]})
    assert error.code is ErrorCode.CFG_INVALID
    assert error.context["rules"] == ["V-05"]
    assert "CFG_INVALID" in str(error)


def test_feature_map_covers_actions() -> None:
    assert feature_for_action(ActionType.NOOP) is None
    expected = {
        ActionType.SELECT_AUGMENT: AdvisorFeature.AUGMENT_HINT,
        ActionType.BUY_CHAMPION: AdvisorFeature.SHOP_MARKS,
        ActionType.EQUIP_ITEM: AdvisorFeature.ITEM_CRAFT,
        ActionType.PLACE_UNIT: AdvisorFeature.BOARD_HINT,
        ActionType.BUY_XP: AdvisorFeature.ECONOMY_HINT,
        ActionType.REROLL_SHOP: AdvisorFeature.ECONOMY_HINT,
        ActionType.SELL_CHAMPION: AdvisorFeature.ECONOMY_HINT,
        ActionType.PICK_CAROUSEL: AdvisorFeature.CAROUSEL,
        ActionType.PICK_ITEM_CHOICE: AdvisorFeature.ITEM_SELECT,
        ActionType.SURRENDER: AdvisorFeature.MILESTONE_NOTICE,
    }
    for action, feature in expected.items():
        assert feature_for_action(action) is feature


def test_constants_are_not_config_keys() -> None:
    assert SCHEMA_VERSION == 2
    assert DRIVE_ENABLED_LIVE is False
    assert LIVE_HAS_EXECUTE is False
    assert "drive_enabled_live" not in AppConfig.model_fields
    assert "live_has_execute" not in AppConfig.model_fields


def test_state_hash_ignores_volatile_fields() -> None:
    state = _state()
    assert state.state_hash
    same = state.model_copy(update={"tick": 9, "ts": "later", "frame_ref": "f"})
    assert same.state_hash == state.state_hash
    reading = FieldReading(value=1, confidence=1, weak=False, source=ReadingSource.SIMULATOR)
    with_reading = state.model_copy(update={"readings": {"gold": reading}})
    assert with_reading.state_hash == state.state_hash
    changed = state.model_copy(update={"gold": 8, "state_hash": ""})
    assert changed.state_hash != state.state_hash
    payload = state.model_dump(mode="json")
    payload["tick"] = 9
    assert GameState.model_validate(payload).state_hash == state.state_hash
    payload["gold"] = 9
    with pytest.raises(ValidationError):
        GameState.model_validate(payload)
    assert hash_decision_payload(state.model_dump(mode="json")) == state.state_hash


def test_state_invariants_and_catalog_bounds() -> None:
    unit = UnitInstance(
        unit_id="u1",
        champion_id="c",
        star=1,
        position=BoardPos(zone="board", row="A", col=1),
    )
    other = unit.model_copy(
        update={"unit_id": "u2", "position": BoardPos(zone="board", row="A", col=2)}
    )
    held = _state(level=2, board=(unit, other))
    assert len(held.board) == 2
    with pytest.raises(ValidationError):
        _state(level=1, board=(unit, other))
    with pytest.raises(ValidationError):
        _state(board=(unit, unit.model_copy()))
    benched = _state(bench=(None, unit))
    assert benched.bench[0] is None
    with pytest.raises(ValidationError):
        _state(bench=(unit, unit.model_copy()))
    bounded = _state(hp=10)
    assert_catalog_bounds(bounded, hp_max=10, max_augments=3)
    with pytest.raises(ValueError):
        assert_catalog_bounds(bounded, hp_max=9, max_augments=3)
    offered = _state(offered_augments=({"index": 0}, {"index": 1}))
    with pytest.raises(ValueError):
        assert_catalog_bounds(offered, hp_max=100, max_augments=1)

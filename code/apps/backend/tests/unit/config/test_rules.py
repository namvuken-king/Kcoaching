"""Each V-01…V-26 has a rejecting input. Valid counterparts live in test_loader."""

import pytest
from tests.support import load

from tft_automation.shared.enums import ErrorCode
from tft_automation.shared.errors import TftError

pytestmark = pytest.mark.unit

_LIVE_ACK = {"safety.riot_policy_acknowledged": True}

# env, overrides, expected code, rule that must be present
_CASES: tuple[tuple[str, dict[str, object], ErrorCode, str], ...] = (
    ("dev", {"adapter.type": "live_advisor"}, ErrorCode.SAFETY_VIOLATION, "V-01"),
    ("sim", {"adapter.type": "replay"}, ErrorCode.CFG_INVALID, "V-02"),
    ("dev", {"adapter.type": "live_advisor"}, ErrorCode.SAFETY_VIOLATION, "V-03"),
    ("sim", {"simulator.fault_injection.enabled": True}, ErrorCode.SAFETY_VIOLATION, "V-04"),
    ("dev", {"session.max_matches_per_session": 0}, ErrorCode.CFG_INVALID, "V-05"),
    ("dev", {"session.max_matches_per_session": 101}, ErrorCode.CFG_INVALID, "V-05"),
    ("dev", {"session.seeds": [1]}, ErrorCode.CFG_INVALID, "V-06"),
    ("dev", {"scenario.surrender_at_stage": "3-0"}, ErrorCode.CFG_INVALID, "V-07"),
    ("dev", {"safety.stop_latency_budget_ms": 99}, ErrorCode.CFG_INVALID, "V-08"),
    ("dev", {"safety.stop_latency_budget_ms": 1001}, ErrorCode.CFG_INVALID, "V-08"),
    ("sim", {"safety.emergency_stop_hotkey": None}, ErrorCode.CFG_INVALID, "V-09"),
    ("dev", {"api.host": "10.1.2.3"}, ErrorCode.CFG_INVALID, "V-10"),
    (
        "dev",
        {"privacy.store_frames": True, "privacy.retention_days": 0},
        ErrorCode.CFG_INVALID,
        "V-11",
    ),
    ("dev", {"simulator.speed_multiplier": 0.5}, ErrorCode.CFG_INVALID, "V-12"),
    ("dev", {"recovery.max_total_seconds": 0}, ErrorCode.CFG_INVALID, "V-13"),
    ("dev", {"data_catalog.tft_set": None}, ErrorCode.CFG_INVALID, "V-14"),
    ("dev", {"data_catalog.tft_set": "  "}, ErrorCode.CFG_INVALID, "V-14"),
    (
        "dev",
        {"adapter.type": "replay", "recognition.layout_profile": "layouts/missing.yaml"},
        ErrorCode.CFG_INVALID,
        "V-15",
    ),
    ("dev", {"not_a_key": 1}, ErrorCode.CFG_INVALID, "V-16"),
    ("dev", {"adapter": {"type": "simulator", "extra": True}}, ErrorCode.CFG_INVALID, "V-16"),
    ("live-advisor", {}, ErrorCode.SAFETY_VIOLATION, "V-17"),
    (
        "live-advisor",
        {**_LIVE_ACK, "policy.profile": "study_only"},
        ErrorCode.SAFETY_VIOLATION,
        "V-18",
    ),
    (
        "dev",
        {"policy.profile": "personal_local", "advisor.features.augment_hint": True},
        ErrorCode.SAFETY_VIOLATION,
        "V-19",
    ),
    # V-20: study_only (or missing ref/ack) cannot enable group C on sim/dev.
    (
        "dev",
        {
            "policy.profile": "study_only",
            "policy.riot_approval_ref": None,
            "safety.riot_policy_acknowledged": False,
            "advisor.features.shop_marks": True,
        },
        ErrorCode.SAFETY_VIOLATION,
        "V-20",
    ),
    (
        "dev",
        {
            "policy.profile": "riot_approved",
            "policy.riot_approval_ref": None,
            "safety.riot_policy_acknowledged": False,
            "advisor.features.item_craft": True,
        },
        ErrorCode.SAFETY_VIOLATION,
        "V-20",
    ),
    (
        "live-advisor",
        {
            **_LIVE_ACK,
            "policy.profile": "personal_local",
            "advisor.features.shop_marks": True,
        },
        ErrorCode.SAFETY_VIOLATION,
        "V-20",
    ),
    (
        "dev",
        {"overlay.enabled": True, "overlay.click_through": False},
        ErrorCode.SAFETY_VIOLATION,
        "V-21",
    ),
    ("dev", {"clip_recorder.enabled": True}, ErrorCode.CFG_INVALID, "V-22"),
    (
        "dev",
        {"recognition.inference.device": "gpu", "recognition.inference.cpu_fallback": False},
        ErrorCode.CFG_INVALID,
        "V-23",
    ),
    ("dev", {"recognition.inference.timeout_ms": 3000}, ErrorCode.CFG_INVALID, "V-23"),
    ("dev", {"recognition.scan.core_cards_ms": 0}, ErrorCode.CFG_INVALID, "V-23"),
    ("dev", {"overlay.backend": "overwolf"}, ErrorCode.SAFETY_VIOLATION, "V-24"),
    ("dev", {"live.state_source": "gep"}, ErrorCode.SAFETY_VIOLATION, "V-25"),
    ("dev", {"live.state_source": "hybrid"}, ErrorCode.SAFETY_VIOLATION, "V-25"),
    ("dev", {"game_config_tool.allowed_keys": ["Gold"]}, ErrorCode.SAFETY_VIOLATION, "V-26"),
    ("dev", {"game_config_tool.enabled": True}, ErrorCode.SAFETY_VIOLATION, "V-26"),
    (
        "live-advisor",
        {**_LIVE_ACK, "game_config_tool.enabled": True, "game_config_tool.game_dir": "C:/games"},
        ErrorCode.SAFETY_VIOLATION,
        "V-26",
    ),
    (
        "dev",
        {
            "game_config_tool.enabled": True,
            "game_config_tool.game_dir": "C:/games",
            "game_config_tool.require_confirmation": False,
        },
        ErrorCode.SAFETY_VIOLATION,
        "V-26",
    ),
    (
        "dev",
        {
            "game_config_tool.enabled": True,
            "game_config_tool.game_dir": "C:/games",
            "game_config_tool.backup_dir": " ",
        },
        ErrorCode.SAFETY_VIOLATION,
        "V-26",
    ),
    (
        "dev",
        {"safety.input_denylist_file": "config/missing.txt"},
        ErrorCode.CFG_INVALID,
        "DENYLIST_FILE",
    ),
)


@pytest.mark.parametrize(("environment", "overrides", "code", "rule"), _CASES)
def test_rule_is_reported(
    environment: str,
    overrides: dict[str, object],
    code: ErrorCode,
    rule: str,
) -> None:
    with pytest.raises(TftError) as caught:
        load(environment, overrides=overrides)
    error = caught.value
    assert error.code is code
    assert rule in error.context["rules"]
    assert error.error_class.value == "FATAL"

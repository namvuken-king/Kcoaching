"""V-20 on replay (P3 L2 / P5): study_only+C blocked; approved gate OK; missing ack/ref blocked."""

import pytest
from tests.support import load

from tft_automation.shared.enums import ErrorCode, Mode, PolicyProfile
from tft_automation.shared.errors import TftError

pytestmark = [pytest.mark.unit, pytest.mark.safety]


def test_v20_replay_study_only_blocks_group_c() -> None:
    with pytest.raises(TftError) as caught:
        load(
            "test",
            overrides={
                "adapter.type": "replay",
                "policy.profile": "study_only",
                "policy.riot_approval_ref": None,
                "safety.riot_policy_acknowledged": False,
                "advisor.features.augment_hint": True,
            },
        )
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    assert "V-20" in caught.value.context["rules"]


def test_v20_replay_riot_approved_with_ref_and_ack_allows_c() -> None:
    loaded = load(
        "test",
        overrides={
            "adapter.type": "replay",
            "policy.profile": "riot_approved",
            "policy.riot_approval_ref": "OFFLINE-REPLAY-TEST",
            "safety.riot_policy_acknowledged": True,
            "advisor.features.augment_hint": True,
            "advisor.features.shop_marks": True,
        },
    )
    assert loaded.config.adapter.type is Mode.REPLAY
    assert loaded.config.policy.profile is PolicyProfile.RIOT_APPROVED
    assert loaded.config.advisor.features.augment_hint is True


def test_v20_replay_missing_ack_or_ref_blocks_c() -> None:
    with pytest.raises(TftError) as no_ack:
        load(
            "test",
            overrides={
                "adapter.type": "replay",
                "policy.profile": "riot_approved",
                "policy.riot_approval_ref": "OFFLINE-REPLAY-TEST",
                "safety.riot_policy_acknowledged": False,
                "advisor.features.augment_hint": True,
            },
        )
    assert "V-20" in no_ack.value.context["rules"]
    with pytest.raises(TftError) as no_ref:
        load(
            "test",
            overrides={
                "adapter.type": "replay",
                "policy.profile": "riot_approved",
                "policy.riot_approval_ref": None,
                "safety.riot_policy_acknowledged": True,
                "advisor.features.augment_hint": True,
            },
        )
    assert "V-20" in no_ref.value.context["rules"]

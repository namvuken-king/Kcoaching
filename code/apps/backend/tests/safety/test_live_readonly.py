"""S-07: live_read_only false is rejected for the live adapter."""

import pytest
from tests.support import load

from tft_automation.shared.enums import ErrorCode
from tft_automation.shared.errors import TftError

pytestmark = [pytest.mark.unit, pytest.mark.safety]


def test_live_read_only_cannot_be_disabled() -> None:
    overrides = {"safety.riot_policy_acknowledged": True, "safety.live_read_only": False}
    with pytest.raises(TftError) as caught:
        load("live-advisor", overrides=overrides)
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    assert "V-01" in caught.value.context["rules"]


def test_import_scan_cannot_be_disabled() -> None:
    overrides = {"safety.riot_policy_acknowledged": True, "safety.enforce_import_scan": False}
    with pytest.raises(TftError) as caught:
        load("live-advisor", overrides=overrides)
    assert "V-01" in caught.value.context["rules"]

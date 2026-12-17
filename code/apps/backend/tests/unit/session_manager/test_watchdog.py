"""F-22 NoValidStateWatchdog: reset after fire; in-game only (P5 M2)."""

from __future__ import annotations

import pytest

from tft_automation.session_manager.watchdog import (
    NoValidStateWatchdog,
    is_valid_state,
    watchdog_applies,
)
from tft_automation.shared.enums import ErrorCode, Mode, Phase, SessionState
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.game_state import GameState

pytestmark = pytest.mark.unit


def _state(phase: Phase) -> GameState:
    return GameState(
        source=Mode.REPLAY,
        session_id="s",
        match_id="m",
        tick=1,
        ts="2026-01-01T00:00:00+00:00",
        phase=phase,
    )


def test_watchdog_does_not_refire_immediately_after_reset() -> None:
    """After fire + reset(), the next tick must not raise again (RED without reset)."""
    dog = NoValidStateWatchdog(1.0)
    with pytest.raises(TftError) as first:
        dog.advance(1.0, valid=False)
    assert first.value.code is ErrorCode.NO_VALID_STATE
    dog.reset()
    dog.advance(0.1, valid=False)  # must not raise


def test_valid_state_resets_elapsed() -> None:
    """RED if advance(valid=True) stops clearing the elapsed window."""
    dog = NoValidStateWatchdog(1.0)
    dog.advance(0.6, valid=False)
    dog.advance(0.1, valid=True)
    dog.advance(0.6, valid=False)  # would fire if elapsed was not reset


def test_queueing_and_loading_excluded_from_watchdog() -> None:
    assert not watchdog_applies(SessionState.QUEUEING)
    assert not watchdog_applies(SessionState.LOADING)
    assert watchdog_applies(SessionState.PLANNING)
    assert is_valid_state(_state(Phase.PLANNING))
    assert not is_valid_state(_state(Phase.UNKNOWN))

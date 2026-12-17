"""F-22: no valid GameState for longer than recognition.no_valid_state_seconds.

Watchdog runs only in in-game session states (not QUEUEING/LOADING) so it does
not race queue_seconds / load_seconds. After NO_VALID_STATE fires, callers must
``reset()`` so the next cycle starts from zero.
"""

from tft_automation.shared.enums import ErrorClass, ErrorCode, Phase, SessionState
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.game_state import GameState

_VALID = {
    Phase.LOADING,
    Phase.PLANNING,
    Phase.AUGMENT_SELECT,
    Phase.COMBAT,
    Phase.CAROUSEL,
    Phase.GAME_OVER,
}

# QUEUEING/LOADING use timeouts.queue_seconds / timeouts.load_seconds instead.
_WATCH_STATES = {
    SessionState.PLANNING,
    SessionState.AUGMENT_SELECT,
    SessionState.COMBAT,
    SessionState.CAROUSEL,
    SessionState.IN_GAME,
}


def is_valid_state(state: GameState | None) -> bool:
    """A state is valid when phase is a known match phase (not UNKNOWN)."""
    return state is not None and state.phase in _VALID


def watchdog_applies(session_state: SessionState) -> bool:
    """True when F-22 should accumulate time (in-game only)."""
    return session_state in _WATCH_STATES


class NoValidStateWatchdog:
    """Accumulate virtual time without a valid state; raise NO_VALID_STATE past budget."""

    def __init__(self, budget_seconds: float) -> None:
        self._budget = float(budget_seconds)
        self._elapsed = 0.0

    def reset(self) -> None:
        self._elapsed = 0.0

    def note_valid(self) -> None:
        self._elapsed = 0.0

    def advance(self, step_seconds: float, *, valid: bool) -> None:
        if valid:
            self._elapsed = 0.0
            return
        self._elapsed += step_seconds
        if self._elapsed < self._budget:
            return
        raise TftError(
            ErrorCode.NO_VALID_STATE,
            ErrorClass.RECOVERABLE,
            {"seconds": self._elapsed, "budget": self._budget},
            message="no valid game state within the configured watchdog window",
        )

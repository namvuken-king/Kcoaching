"""F-22: no valid GameState for longer than recognition.no_valid_state_seconds."""

from tft_automation.shared.enums import ErrorClass, ErrorCode, Phase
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


def is_valid_state(state: GameState | None) -> bool:
    """A state is valid when phase is a known match phase (not UNKNOWN)."""
    return state is not None and state.phase in _VALID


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

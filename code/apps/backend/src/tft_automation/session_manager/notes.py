"""Track spectating and mid-match joins. Stage labels are not invented here.

TODO(R-06): numeric stage fallback belongs to recognition, which owns the readings.
"""

from dataclasses import dataclass

from tft_automation.shared.enums import Phase, StateMachineMode
from tft_automation.shared.models.game_state import GameState

_IN_MATCH = {
    Phase.PLANNING,
    Phase.AUGMENT_SELECT,
    Phase.COMBAT,
    Phase.CAROUSEL,
    Phase.GAME_OVER,
}


@dataclass
class LiveFlags:
    spectating: bool = False
    started_mid_match: bool = False
    saw_loading: bool = False


def note_observation(flags: LiveFlags, state: GameState, mode: StateMachineMode) -> None:
    """Record read-only flags. A missing stage stays missing."""
    if state.spectating:
        flags.spectating = True
    if state.started_mid_match:
        flags.started_mid_match = True
    if state.phase is Phase.LOADING:
        flags.saw_loading = True
    if mode is StateMachineMode.OBSERVE and state.phase in _IN_MATCH and not flags.saw_loading:
        flags.started_mid_match = True

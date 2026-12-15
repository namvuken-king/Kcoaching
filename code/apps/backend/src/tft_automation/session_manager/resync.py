"""Observe-mode catch-up. Walk a legal path, otherwise jump to the phase state."""

from collections.abc import Callable

from tft_automation.session_manager.state_machine import SessionStateMachine
from tft_automation.session_manager.sync import phase_state, sync_path
from tft_automation.session_manager.transitions import OBSERVE_RESYNC
from tft_automation.shared.enums import SessionState, SmEvent
from tft_automation.shared.models.game_state import GameState

Step = tuple[SmEvent, str | None]
Emit = Callable[[SmEvent, SessionState, SessionState], None]


def apply_observe_resync(
    machine: SessionStateMachine,
    last_state: GameState | None,
    emit_transition: Emit,
) -> None:
    """After OBSERVE_RESYNC, follow ``sync_path`` or align when no legal path exists."""
    target = None if last_state is None else phase_state(last_state.phase)
    chosen = _plan(machine.state, target)
    if chosen is None:
        return
    if isinstance(chosen, SessionState):
        machine.align(chosen)
        return
    for event, guard in chosen:
        guards = {} if guard is None else {guard: True}
        stepped = machine.dispatch(event, guards)
        if stepped.guard_id == OBSERVE_RESYNC:
            return
        emit_transition(event, stepped.from_state, stepped.to_state)


def _plan(
    current: SessionState,
    target: SessionState | None,
) -> tuple[Step, ...] | SessionState | None:
    if target is None or target is current:
        return None
    path = sync_path(current, target)
    if path is None:
        return target
    if not path:
        return None
    return path

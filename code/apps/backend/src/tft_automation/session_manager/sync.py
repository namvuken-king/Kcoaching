"""Map a simulator phase onto the legal in-game events from the transition table."""

from tft_automation.session_manager.transitions import (
    AUGMENT_RESOLVED,
    CAROUSEL_ROUND,
    OFFERED_AUGMENTS,
    PHASE_COMBAT,
)
from tft_automation.shared.enums import Phase, SessionState, SmEvent

_PHASE_STATE = {
    Phase.PLANNING: SessionState.PLANNING,
    Phase.AUGMENT_SELECT: SessionState.AUGMENT_SELECT,
    Phase.COMBAT: SessionState.COMBAT,
    Phase.CAROUSEL: SessionState.CAROUSEL,
}

SyncStep = tuple[SmEvent, str | None]

_PATHS: dict[tuple[SessionState, SessionState], tuple[SyncStep, ...]] = {
    (SessionState.PLANNING, SessionState.AUGMENT_SELECT): (
        (SmEvent.AUGMENT_OFFERED, OFFERED_AUGMENTS),
    ),
    (SessionState.PLANNING, SessionState.COMBAT): ((SmEvent.COMBAT_START, PHASE_COMBAT),),
    (SessionState.PLANNING, SessionState.CAROUSEL): (
        (SmEvent.COMBAT_START, PHASE_COMBAT),
        (SmEvent.CAROUSEL_START, CAROUSEL_ROUND),
    ),
    (SessionState.AUGMENT_SELECT, SessionState.PLANNING): (
        (SmEvent.AUGMENT_CHOSEN, AUGMENT_RESOLVED),
    ),
    (SessionState.AUGMENT_SELECT, SessionState.COMBAT): (
        (SmEvent.AUGMENT_CHOSEN, AUGMENT_RESOLVED),
        (SmEvent.COMBAT_START, PHASE_COMBAT),
    ),
    (SessionState.AUGMENT_SELECT, SessionState.CAROUSEL): (
        (SmEvent.AUGMENT_CHOSEN, AUGMENT_RESOLVED),
        (SmEvent.COMBAT_START, PHASE_COMBAT),
        (SmEvent.CAROUSEL_START, CAROUSEL_ROUND),
    ),
    (SessionState.COMBAT, SessionState.PLANNING): ((SmEvent.COMBAT_END, None),),
    (SessionState.COMBAT, SessionState.AUGMENT_SELECT): (
        (SmEvent.COMBAT_END, None),
        (SmEvent.AUGMENT_OFFERED, OFFERED_AUGMENTS),
    ),
    (SessionState.COMBAT, SessionState.CAROUSEL): ((SmEvent.CAROUSEL_START, CAROUSEL_ROUND),),
    (SessionState.CAROUSEL, SessionState.PLANNING): ((SmEvent.CAROUSEL_END, None),),
    (SessionState.CAROUSEL, SessionState.AUGMENT_SELECT): (
        (SmEvent.CAROUSEL_END, None),
        (SmEvent.AUGMENT_OFFERED, OFFERED_AUGMENTS),
    ),
    (SessionState.CAROUSEL, SessionState.COMBAT): (
        (SmEvent.CAROUSEL_END, None),
        (SmEvent.COMBAT_START, PHASE_COMBAT),
    ),
}


def phase_state(phase: Phase) -> SessionState | None:
    return _PHASE_STATE.get(phase)


def sync_path(current: SessionState, target: SessionState) -> tuple[SyncStep, ...] | None:
    """Return the legal hops, or None when the pair is not a catch-up path."""
    if current == target:
        return ()
    return _PATHS.get((current, target))

"""Independent copy of SYSTEM_ARCHITECTURE §5.1 for transition tests.

Do not import RULES here. Leaves stand in for IN_GAME.* as in production.
"""

from __future__ import annotations

from tft_automation.shared.enums import SessionState, SmEvent

# Guard ids match session_manager.transitions (names only — values not imported from RULES).
CONFIG_VALID = "config_valid"
STARTUP_OK = "startup_ok"
MATCHES_REMAINING = "matches_remaining"
OFFERED_AUGMENTS = "offered_augments"
AUGMENT_RESOLVED = "augment_resolved"
PHASE_COMBAT = "phase_combat"
CAROUSEL_ROUND = "carousel_round"
MATCH_OVER = "match_over"
SURRENDER_ALLOWED = "surrender_allowed"
RESULT_BUILT = "result_built"
LIMIT_REACHED = "limit_reached"
ADVISE_LIMIT = "advise_limit"
NOT_FATAL = "not_fatal"
ATTEMPTS_OK = "attempts_ok"
ATTEMPTS_EXCEEDED = "attempts_exceeded"
FATAL = "fatal"
REPORT_READY = "report_ready"

_IN_GAME = (
    SessionState.IN_GAME,
    SessionState.PLANNING,
    SessionState.AUGMENT_SELECT,
    SessionState.COMBAT,
    SessionState.CAROUSEL,
)
_RECOVER_FROM = (
    SessionState.QUEUEING,
    SessionState.LOADING,
    *_IN_GAME,
    SessionState.RECORDING,
)
_TERMINAL = (SessionState.SESSION_END, SessionState.ERROR, SessionState.STOPPED)

# (sources, event, guard_id|None, to_state|None). to_state None = resume_state.
ARCH_5_1: tuple[tuple[tuple[SessionState, ...], SmEvent, str | None, SessionState | None], ...] = (
    ((SessionState.IDLE,), SmEvent.START_SESSION, CONFIG_VALID, SessionState.INITIALIZING),
    ((SessionState.INITIALIZING,), SmEvent.INIT_OK, STARTUP_OK, SessionState.QUEUEING),
    ((SessionState.INITIALIZING,), SmEvent.INIT_FAILED, None, SessionState.ERROR),
    ((SessionState.QUEUEING,), SmEvent.MATCH_FOUND, MATCHES_REMAINING, SessionState.LOADING),
    ((SessionState.LOADING,), SmEvent.MATCH_LOADED, None, SessionState.PLANNING),
    (
        (SessionState.PLANNING,),
        SmEvent.AUGMENT_OFFERED,
        OFFERED_AUGMENTS,
        SessionState.AUGMENT_SELECT,
    ),
    (
        (SessionState.AUGMENT_SELECT,),
        SmEvent.AUGMENT_CHOSEN,
        AUGMENT_RESOLVED,
        SessionState.PLANNING,
    ),
    ((SessionState.PLANNING,), SmEvent.COMBAT_START, PHASE_COMBAT, SessionState.COMBAT),
    ((SessionState.COMBAT,), SmEvent.COMBAT_END, None, SessionState.PLANNING),
    ((SessionState.COMBAT,), SmEvent.CAROUSEL_START, CAROUSEL_ROUND, SessionState.CAROUSEL),
    ((SessionState.CAROUSEL,), SmEvent.CAROUSEL_END, None, SessionState.PLANNING),
    (_IN_GAME, SmEvent.MATCH_ENDED, MATCH_OVER, SessionState.GAME_OVER),
    (_IN_GAME, SmEvent.SURRENDER_TRIGGERED, SURRENDER_ALLOWED, SessionState.GAME_OVER),
    ((SessionState.GAME_OVER,), SmEvent.RESULT_READY, RESULT_BUILT, SessionState.RECORDING),
    ((SessionState.RECORDING,), SmEvent.RESULT_RECORDED, ADVISE_LIMIT, SessionState.SESSION_END),
    ((SessionState.RECORDING,), SmEvent.RESULT_RECORDED, LIMIT_REACHED, SessionState.SESSION_END),
    ((SessionState.RECORDING,), SmEvent.RESULT_RECORDED, MATCHES_REMAINING, SessionState.QUEUEING),
    (_RECOVER_FROM, SmEvent.ERROR_RAISED, NOT_FATAL, SessionState.RECOVERING),
    ((SessionState.RECOVERING,), SmEvent.RECOVERED, ATTEMPTS_OK, None),
    ((SessionState.RECOVERING,), SmEvent.RECOVERY_EXHAUSTED, ATTEMPTS_EXCEEDED, SessionState.ERROR),
    (tuple(SessionState), SmEvent.ERROR_RAISED, FATAL, SessionState.ERROR),
    (tuple(SessionState), SmEvent.STOP_REQUESTED, None, SessionState.STOPPED),
    (_TERMINAL, SmEvent.SESSION_CLOSED, REPORT_READY, SessionState.IDLE),
)


def expected_pairs() -> set[tuple[SessionState, SmEvent, str | None]]:
    pairs: set[tuple[SessionState, SmEvent, str | None]] = set()
    for sources, event, guard, _to in ARCH_5_1:
        for source in sources:
            pairs.add((source, event, guard))
    return pairs


def legal_state_events() -> set[tuple[SessionState, SmEvent]]:
    return {(state, event) for state, event, _guard in expected_pairs()}

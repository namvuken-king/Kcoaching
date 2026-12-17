"""Transition table from SYSTEM_ARCHITECTURE §5.1. Leaves stand in for IN_GAME.*."""

from dataclasses import dataclass

from tft_automation.shared.enums import SessionState, SmEvent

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
DATASET_EXHAUSTED = "dataset_exhausted"
NOT_FATAL = "not_fatal"
ATTEMPTS_OK = "attempts_ok"
ATTEMPTS_EXCEEDED = "attempts_exceeded"
FATAL = "fatal"
REPORT_READY = "report_ready"
OBSERVE_RESYNC = "observe_resync"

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


@dataclass(frozen=True)
class TransitionRule:
    """One row. Empty ``sources`` means any state. ``to_state`` None uses ``resume_state``."""

    event: SmEvent
    to_state: SessionState | None
    guard_id: str | None
    sources: tuple[SessionState, ...]


RULES: tuple[TransitionRule, ...] = (
    TransitionRule(
        SmEvent.START_SESSION, SessionState.INITIALIZING, CONFIG_VALID, (SessionState.IDLE,)
    ),
    TransitionRule(
        SmEvent.INIT_OK, SessionState.QUEUEING, STARTUP_OK, (SessionState.INITIALIZING,)
    ),
    TransitionRule(SmEvent.INIT_FAILED, SessionState.ERROR, None, (SessionState.INITIALIZING,)),
    TransitionRule(
        SmEvent.MATCH_FOUND, SessionState.LOADING, MATCHES_REMAINING, (SessionState.QUEUEING,)
    ),
    TransitionRule(SmEvent.MATCH_LOADED, SessionState.PLANNING, None, (SessionState.LOADING,)),
    TransitionRule(
        SmEvent.AUGMENT_OFFERED,
        SessionState.AUGMENT_SELECT,
        OFFERED_AUGMENTS,
        (SessionState.PLANNING,),
    ),
    TransitionRule(
        SmEvent.AUGMENT_CHOSEN,
        SessionState.PLANNING,
        AUGMENT_RESOLVED,
        (SessionState.AUGMENT_SELECT,),
    ),
    TransitionRule(
        SmEvent.COMBAT_START, SessionState.COMBAT, PHASE_COMBAT, (SessionState.PLANNING,)
    ),
    TransitionRule(SmEvent.COMBAT_END, SessionState.PLANNING, None, (SessionState.COMBAT,)),
    TransitionRule(
        SmEvent.CAROUSEL_START, SessionState.CAROUSEL, CAROUSEL_ROUND, (SessionState.COMBAT,)
    ),
    TransitionRule(SmEvent.CAROUSEL_END, SessionState.PLANNING, None, (SessionState.CAROUSEL,)),
    TransitionRule(SmEvent.MATCH_ENDED, SessionState.GAME_OVER, MATCH_OVER, _IN_GAME),
    TransitionRule(
        SmEvent.MATCH_ENDED,
        SessionState.SESSION_END,
        DATASET_EXHAUSTED,
        (SessionState.QUEUEING, SessionState.LOADING),
    ),
    TransitionRule(
        SmEvent.SURRENDER_TRIGGERED, SessionState.GAME_OVER, SURRENDER_ALLOWED, _IN_GAME
    ),
    TransitionRule(
        SmEvent.RESULT_READY, SessionState.RECORDING, RESULT_BUILT, (SessionState.GAME_OVER,)
    ),
    TransitionRule(
        SmEvent.RESULT_RECORDED, SessionState.SESSION_END, ADVISE_LIMIT, (SessionState.RECORDING,)
    ),
    TransitionRule(
        SmEvent.RESULT_RECORDED, SessionState.SESSION_END, LIMIT_REACHED, (SessionState.RECORDING,)
    ),
    TransitionRule(
        SmEvent.RESULT_RECORDED,
        SessionState.SESSION_END,
        DATASET_EXHAUSTED,
        (SessionState.RECORDING,),
    ),
    TransitionRule(
        SmEvent.RESULT_RECORDED, SessionState.QUEUEING, MATCHES_REMAINING, (SessionState.RECORDING,)
    ),
    TransitionRule(SmEvent.ERROR_RAISED, SessionState.RECOVERING, NOT_FATAL, _RECOVER_FROM),
    TransitionRule(SmEvent.RECOVERED, None, ATTEMPTS_OK, (SessionState.RECOVERING,)),
    TransitionRule(
        SmEvent.RECOVERY_EXHAUSTED,
        SessionState.ERROR,
        ATTEMPTS_EXCEEDED,
        (SessionState.RECOVERING,),
    ),
    TransitionRule(SmEvent.ERROR_RAISED, SessionState.ERROR, FATAL, ()),
    TransitionRule(SmEvent.STOP_REQUESTED, SessionState.STOPPED, None, ()),
    TransitionRule(SmEvent.SESSION_CLOSED, SessionState.IDLE, REPORT_READY, _TERMINAL),
)


def select_rule(
    state: SessionState,
    event: SmEvent,
    guards: dict[str, bool],
) -> TransitionRule | None:
    """Specific sources win over the any-state rows. The first passing guard wins."""
    specific: list[TransitionRule] = []
    generic: list[TransitionRule] = []
    for rule in RULES:
        if rule.event is not event:
            continue
        if not rule.sources:
            generic.append(rule)
        elif state in rule.sources:
            specific.append(rule)
    for rule in (*specific, *generic):
        if rule.guard_id is None or guards.get(rule.guard_id, False):
            return rule
    return None


def rule_cases() -> tuple[tuple[TransitionRule, SessionState], ...]:
    """Every table row expanded to each source, including any-state rows."""
    cases: list[tuple[TransitionRule, SessionState]] = []
    for rule in RULES:
        sources = rule.sources or tuple(SessionState)
        for source in sources:
            cases.append((rule, source))
    return tuple(cases)

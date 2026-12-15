"""SessionStateMachine. Drive raises on an illegal pair; observe marks a resync."""

from dataclasses import dataclass

from tft_automation.session_manager.transitions import (
    OBSERVE_RESYNC,
    select_rule,
)
from tft_automation.shared.enums import (
    ErrorClass,
    ErrorCode,
    SessionState,
    SmEvent,
    StateMachineMode,
)
from tft_automation.shared.errors import TftError


@dataclass(frozen=True)
class Transition:
    from_state: SessionState
    to_state: SessionState
    event: SmEvent
    guard_id: str | None


class SessionStateMachine:
    """Owns the current state. IN_GAME resumes land on PLANNING."""

    def __init__(self, mode: StateMachineMode) -> None:
        self.mode = mode
        self.state = SessionState.IDLE
        self.resume_state: SessionState | None = None
        self.resync = False

    def dispatch(self, event: SmEvent, guards: dict[str, bool] | None = None) -> Transition:
        table = guards or {}
        rule = select_rule(self.state, event, table)
        if rule is None:
            return self._illegal(event)
        previous = self.state
        target = self.resume_state if rule.to_state is None else rule.to_state
        if target is None:
            return self._illegal(event)
        if target is SessionState.IN_GAME:
            target = SessionState.PLANNING
        if target is SessionState.RECOVERING and previous is not SessionState.RECOVERING:
            self.resume_state = previous
        self.state = target
        self.resync = False
        return Transition(
            from_state=previous,
            to_state=target,
            event=event,
            guard_id=rule.guard_id,
        )

    def align(self, state: SessionState) -> None:
        """Observe-only jump after OBSERVE_RESYNC. Drive has no align path."""
        if self.mode is not StateMachineMode.OBSERVE:
            raise TftError(
                ErrorCode.ILLEGAL_TRANSITION,
                ErrorClass.RECOVERABLE,
                {"align": state.value},
                message="drive mode cannot align",
            )
        self.state = state
        self.resync = False

    def _illegal(self, event: SmEvent) -> Transition:
        if self.mode is StateMachineMode.OBSERVE:
            self.resync = True
            return Transition(self.state, self.state, event, OBSERVE_RESYNC)
        raise TftError(
            ErrorCode.ILLEGAL_TRANSITION,
            ErrorClass.RECOVERABLE,
            {"from": self.state.value, "event": event.value},
            message=f"illegal transition {self.state.value} + {event.value}",
        )

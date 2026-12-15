"""Every SYSTEM_ARCHITECTURE §5.1 row, for drive and observe."""

import pytest

from tft_automation.session_manager.state_machine import SessionStateMachine
from tft_automation.session_manager.transitions import (
    OBSERVE_RESYNC,
    RULES,
    TransitionRule,
    rule_cases,
)
from tft_automation.shared.enums import ErrorCode, SessionState, SmEvent, StateMachineMode
from tft_automation.shared.errors import TftError

pytestmark = pytest.mark.unit

_CASES = rule_cases()


def _case_id(rule: TransitionRule, source: SessionState) -> str:
    guard = rule.guard_id or "none"
    return f"{source.value}-{rule.event.value}-{guard}"


@pytest.mark.parametrize("mode", [StateMachineMode.DRIVE, StateMachineMode.OBSERVE])
@pytest.mark.parametrize(("rule", "source"), _CASES, ids=[_case_id(*item) for item in _CASES])
def test_transition_table(
    mode: StateMachineMode,
    rule: TransitionRule,
    source: SessionState,
) -> None:
    machine = SessionStateMachine(mode)
    machine.state = source
    guards: dict[str, bool] = {}
    if rule.guard_id is not None:
        guards[rule.guard_id] = True
    if rule.to_state is None:
        machine.resume_state = SessionState.COMBAT
    transition = machine.dispatch(rule.event, guards)
    expected = SessionState.COMBAT if rule.to_state is None else rule.to_state
    if expected is SessionState.IN_GAME:
        expected = SessionState.PLANNING
    assert transition.from_state is source
    assert transition.to_state is expected
    assert transition.event is rule.event
    assert machine.state is expected
    if expected is SessionState.RECOVERING:
        assert machine.resume_state is source


def test_table_covers_every_event() -> None:
    assert {rule.event for rule in RULES} == set(SmEvent)


def test_drive_illegal_transition_raises() -> None:
    machine = SessionStateMachine(StateMachineMode.DRIVE)
    with pytest.raises(TftError) as caught:
        machine.dispatch(SmEvent.MATCH_LOADED, {})
    assert caught.value.code is ErrorCode.ILLEGAL_TRANSITION
    assert machine.state is SessionState.IDLE


def test_observe_illegal_transition_resyncs() -> None:
    machine = SessionStateMachine(StateMachineMode.OBSERVE)
    transition = machine.dispatch(SmEvent.MATCH_LOADED, {})
    assert machine.resync is True
    assert transition.guard_id == OBSERVE_RESYNC
    assert machine.state is SessionState.IDLE
    machine.align(SessionState.PLANNING)
    assert machine.state is SessionState.PLANNING
    assert machine.resync is False


def test_drive_cannot_align() -> None:
    machine = SessionStateMachine(StateMachineMode.DRIVE)
    with pytest.raises(TftError) as caught:
        machine.align(SessionState.PLANNING)
    assert caught.value.code is ErrorCode.ILLEGAL_TRANSITION

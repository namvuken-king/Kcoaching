"""Transition table vs SYSTEM_ARCHITECTURE §5.1 fixture (not vs RULES itself)."""

import pytest
from tests.unit.session_manager.arch_5_1_fixture import (
    ARCH_5_1,
    expected_pairs,
    legal_state_events,
)

from tft_automation.session_manager.state_machine import SessionStateMachine
from tft_automation.session_manager.transitions import OBSERVE_RESYNC, RULES, select_rule
from tft_automation.shared.enums import ErrorCode, SessionState, SmEvent, StateMachineMode
from tft_automation.shared.errors import TftError

pytestmark = pytest.mark.unit


def _expand() -> list[tuple[SessionState, SmEvent, str | None, SessionState | None]]:
    rows: list[tuple[SessionState, SmEvent, str | None, SessionState | None]] = []
    for sources, event, guard, to_state in ARCH_5_1:
        for source in sources:
            rows.append((source, event, guard, to_state))
    return rows


_ROWS = _expand()
_GUARDED = [row for row in _ROWS if row[2] is not None]


def _case_id(source: SessionState, event: SmEvent, guard: str | None) -> str:
    return f"{source.value}-{event.value}-{guard or 'none'}"


@pytest.mark.parametrize("mode", [StateMachineMode.DRIVE, StateMachineMode.OBSERVE])
@pytest.mark.parametrize(
    ("source", "event", "guard", "to_state"),
    _ROWS,
    ids=[_case_id(s, e, g) for s, e, g, _t in _ROWS],
)
def test_arch_5_1_row(
    mode: StateMachineMode,
    source: SessionState,
    event: SmEvent,
    guard: str | None,
    to_state: SessionState | None,
) -> None:
    machine = SessionStateMachine(mode)
    machine.state = source
    machine.resume_state = SessionState.COMBAT
    guards = {guard: True} if guard is not None else {}
    # Competing RESULT_RECORDED guards must not all be true.
    if event is SmEvent.RESULT_RECORDED:
        guards = {
            "advise_limit": guard == "advise_limit",
            "limit_reached": guard == "limit_reached",
            "matches_remaining": guard == "matches_remaining",
        }
    if event is SmEvent.ERROR_RAISED:
        guards = {"fatal": guard == "fatal", "not_fatal": guard == "not_fatal"}
    transition = machine.dispatch(event, guards)
    expected = SessionState.COMBAT if to_state is None else to_state
    if expected is SessionState.IN_GAME:
        expected = SessionState.PLANNING
    assert transition.from_state is source
    assert transition.to_state is expected
    assert transition.event is event
    assert machine.state is expected


@pytest.mark.parametrize("mode", [StateMachineMode.DRIVE, StateMachineMode.OBSERVE])
@pytest.mark.parametrize(
    ("source", "event", "guard", "to_state"),
    _GUARDED,
    ids=[f"guard-false-{_case_id(s, e, g)}" for s, e, g, _t in _GUARDED],
)
def test_required_guard_false_is_illegal(
    mode: StateMachineMode,
    source: SessionState,
    event: SmEvent,
    guard: str | None,
    to_state: SessionState | None,
) -> None:
    del to_state
    assert guard is not None
    machine = SessionStateMachine(mode)
    machine.state = source
    guards = {guard: False}
    if mode is StateMachineMode.DRIVE:
        with pytest.raises(TftError) as caught:
            machine.dispatch(event, guards)
        assert caught.value.code is ErrorCode.ILLEGAL_TRANSITION
        assert machine.state is source
    else:
        transition = machine.dispatch(event, guards)
        assert machine.resync is True
        assert transition.guard_id == OBSERVE_RESYNC


def test_rules_cover_every_arch_5_1_pair() -> None:
    """Production RULES must implement the fixture; fixture does not read RULES to build cases."""
    covered = {
        (source, rule.event, rule.guard_id)
        for rule in RULES
        for source in (rule.sources or tuple(SessionState))
    }
    missing = expected_pairs() - covered
    assert missing == set()


def test_illegal_matrix_drive_and_observe() -> None:
    legal = legal_state_events()
    for state in SessionState:
        for event in SmEvent:
            if (state, event) in legal:
                continue
            # Any-state rows make STOP and FATAL ERROR legal everywhere.
            if event is SmEvent.STOP_REQUESTED:
                continue
            if event is SmEvent.ERROR_RAISED:
                continue
            drive = SessionStateMachine(StateMachineMode.DRIVE)
            drive.state = state
            with pytest.raises(TftError) as caught:
                drive.dispatch(event, {})
            assert caught.value.code is ErrorCode.ILLEGAL_TRANSITION
            observe = SessionStateMachine(StateMachineMode.OBSERVE)
            observe.state = state
            transition = observe.dispatch(event, {})
            assert observe.resync is True
            assert transition.guard_id == OBSERVE_RESYNC


def test_select_rule_none_when_guard_fails() -> None:
    assert select_rule(SessionState.QUEUEING, SmEvent.MATCH_FOUND, {}) is None
    assert (
        select_rule(SessionState.QUEUEING, SmEvent.MATCH_FOUND, {"matches_remaining": False})
        is None
    )


def test_drive_cannot_align() -> None:
    machine = SessionStateMachine(StateMachineMode.DRIVE)
    with pytest.raises(TftError):
        machine.align(SessionState.PLANNING)

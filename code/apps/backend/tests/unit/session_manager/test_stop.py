"""E-04: STOP from each in-progress state yields STOPPED and an INCOMPLETE match."""

from pathlib import Path

import pytest
from tests.fakes.harness import manager_for

from tft_automation.shared.enums import SessionEndReason, SessionState, StopSource

pytestmark = pytest.mark.unit

_STATES = [
    SessionState.QUEUEING,
    SessionState.LOADING,
    SessionState.PLANNING,
    SessionState.AUGMENT_SELECT,
    SessionState.COMBAT,
    SessionState.CAROUSEL,
    SessionState.GAME_OVER,
    SessionState.RECORDING,
    SessionState.RECOVERING,
]


@pytest.mark.parametrize("state", _STATES)
def test_stop_from_each_state(tmp_path: Path, state: SessionState) -> None:
    manager, fake, _sink = manager_for(tmp_path)
    manager.adopt_state(state, match_id=f"m-{state.value}")
    manager.stop(StopSource.API, "e-04")
    manager.stop(StopSource.DASHBOARD, "again")
    record = manager.run_until_idle()
    assert record.session_end_reason is SessionEndReason.STOPPED
    assert record.state is SessionState.STOPPED
    assert record.stop_info is not None
    assert record.stop_info.source == StopSource.API.value
    assert fake.executed == 0
    _stored, matches = manager.repository.load_session(record.session_id)
    assert len(matches) == 1
    assert matches[0].status == "INCOMPLETE"
    assert matches[0].match_end_reason.value == "STOPPED"
    manager.stop(StopSource.API, "after")
    assert manager.status().running is False


def test_idle_stop_leaves_the_machine_idle(tmp_path: Path) -> None:
    manager, _fake, _sink = manager_for(tmp_path)
    manager.stop(StopSource.API, "idle")
    manager.stop(StopSource.HOTKEY, "idle-again")
    assert manager.machine.state is SessionState.IDLE
    assert manager.running is False
    assert manager.status().session_id is None

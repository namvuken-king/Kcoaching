"""Observe resync walks sync_path, and a frame observation calls the recognizer."""

from pathlib import Path

import pytest
from tests.decision_factory import game
from tests.fakes.harness import event_types, manager_for

from tft_automation.shared.contracts.observation import Frame, FrameObservation
from tft_automation.shared.contracts.wiring import AdapterContext
from tft_automation.shared.enums import (
    ErrorCode,
    Mode,
    Phase,
    SessionState,
    SmEvent,
    StateMachineMode,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.game_state import GameState

pytestmark = pytest.mark.unit


class _Frames:
    adapter_type = Mode.REPLAY

    def __init__(self, frame: Frame) -> None:
        self.frame = frame

    def open(self, ctx: AdapterContext) -> None:
        del ctx

    def close(self) -> None:
        return None

    def observe(self, plan: object | None = None) -> FrameObservation:
        del plan
        return FrameObservation(kind="frame", frame=self.frame)

    def match_lifecycle(self) -> "_Frames":
        return self

    def poll(self) -> tuple[str, ...]:
        return ()


class _Recognizer:
    def __init__(self, state: GameState) -> None:
        self.state = state
        self.calls = 0

    def recognize(self, frame: Frame, prev: GameState | None, plan: object | None) -> "_Recognizer":
        del frame, prev, plan
        self.calls += 1
        return self


def test_observe_resync_follows_sync_path(tmp_path: Path) -> None:
    observe, _fake, sink = manager_for(tmp_path, mode=StateMachineMode.OBSERVE)
    observe.adopt_state(SessionState.PLANNING, match_id="m-observe")
    observe._loop._last_state = game(phase=Phase.COMBAT)  # type: ignore[attr-defined]
    observe.notify(SmEvent.MATCH_FOUND)
    assert "OBSERVE_RESYNC" in event_types(sink)
    assert "STATE_TRANSITION" in event_types(sink)
    assert observe.machine.state is SessionState.COMBAT


def test_frame_observation_uses_recognizer(tmp_path: Path) -> None:
    manager, _fake, _sink = manager_for(tmp_path, mode=StateMachineMode.OBSERVE)
    frame = Frame(frame_id="f", ts="2026-01-01T00:00:00+00:00", width=4, height=4, data_ref=None)
    recognizer = _Recognizer(game(phase=Phase.CAROUSEL))
    manager._loop._source = _Frames(frame)  # type: ignore[assignment]
    manager._loop._recognizer = recognizer  # type: ignore[assignment]
    state = manager._loop._observe()
    assert recognizer.calls == 1
    assert state.phase is Phase.CAROUSEL
    manager._loop._recognizer = None
    with pytest.raises(TftError) as caught:
        manager._loop._observe()
    assert caught.value.code is ErrorCode.NO_VALID_STATE

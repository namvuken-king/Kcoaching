"""ExecutableAdapter double. Session tests inject faults through it."""

from __future__ import annotations

from collections.abc import Callable

from tft_automation.shared.contracts.observation import StateObservation
from tft_automation.shared.contracts.wiring import AdapterContext, MatchHandle
from tft_automation.shared.enums import ErrorClass, ErrorCode, MatchEndReason, Mode, Phase
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.actions import ActionResult
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.results import MatchResult


class FakeExecutableAdapter:
    """Records start_match and can raise on observe, tick, or execute."""

    adapter_type = Mode.SIMULATOR

    def __init__(self) -> None:
        self.started: list[int] = []
        self.executed = 0
        self.ticks = 0
        self.observe_calls = 0
        self.closed = False
        self.opened = False
        self.signals: list[str] = []
        self.phase = Phase.LOBBY
        self.fail_observe: list[TftError] = []
        self.fail_tick: list[TftError] = []
        self.execute_error: TftError | None = None
        self.freeze = False
        self.state_tick = 1
        self.session_id = "s"
        self.match_id = "m"
        self.spectating = False
        self.started_mid_match = False
        self.result: MatchResult | None = None
        self.on_tick: Callable[[FakeExecutableAdapter], None] | None = None
        self.on_start: Callable[[FakeExecutableAdapter], None] | None = None

    def open(self, ctx: AdapterContext) -> None:
        self.opened = True
        self.session_id = ctx.session_id

    def close(self) -> None:
        self.closed = True

    def start_match(self, seed: int) -> MatchHandle:
        self.started.append(seed)
        self.match_id = f"m{len(self.started)}"
        self.phase = Phase.LOBBY
        if self.on_start is not None:
            self.on_start(self)
        return MatchHandle(match_id=self.match_id, seed=seed)

    def observe(self, plan: object | None = None) -> StateObservation:
        del plan
        if self.fail_observe:
            raise self.fail_observe.pop(0)
        self.observe_calls += 1
        return StateObservation(kind="state", state=self.game_state())

    def match_lifecycle(self) -> FakeExecutableAdapter:
        return self

    def poll(self) -> tuple[str, ...]:
        found = tuple(self.signals)
        self.signals.clear()
        return found

    def tick(self) -> None:
        if self.fail_tick:
            raise self.fail_tick.pop(0)
        self.ticks += 1
        if not self.freeze:
            self.state_tick += 1
        if self.on_tick is not None:
            self.on_tick(self)

    def execute(self, intent: object) -> ActionResult:
        self.executed += 1
        if self.execute_error is not None:
            raise self.execute_error
        intent_id = getattr(intent, "intent_id", "i")
        return ActionResult(intent_id=str(intent_id), status="EXECUTED", executed_tick=0)

    def match_result(self) -> MatchResult | None:
        if self.result is not None:
            return self.result
        if self.phase is not Phase.GAME_OVER:
            return None
        return sample_result(self.match_id, self.session_id)

    def game_state(self) -> GameState:
        return GameState(
            source=Mode.SIMULATOR,
            session_id=self.session_id,
            match_id=self.match_id,
            tick=self.state_tick,
            ts="2026-01-01T00:00:00+00:00",
            phase=self.phase,
            spectating=self.spectating,
            started_mid_match=self.started_mid_match,
        )


def sample_result(match_id: str, session_id: str) -> MatchResult:
    return MatchResult(
        match_id=match_id,
        session_id=session_id,
        index=1,
        mode=Mode.SIMULATOR,
        seed=1,
        started_at="2026-01-01T00:00:00+00:00",
        ended_at="2026-01-01T00:00:01+00:00",
        duration_s=1,
        status="COMPLETE",
        match_end_reason=MatchEndReason.ELIMINATED,
    )


def timeout_error() -> TftError:
    return TftError(ErrorCode.ADAPTER_TIMEOUT, ErrorClass.TRANSIENT, {}, message="timeout")


def capture_error() -> TftError:
    return TftError(
        ErrorCode.FRAME_CAPTURE_FAILED,
        ErrorClass.TRANSIENT,
        {},
        message="capture failed",
    )


def inconsistent_error() -> TftError:
    return TftError(
        ErrorCode.STATE_INCONSISTENT,
        ErrorClass.RECOVERABLE,
        {},
        message="inconsistent",
    )

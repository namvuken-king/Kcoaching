"""SessionManager owns the state machine, the tick loop, and session finalization."""

from collections.abc import Callable
from datetime import datetime

from tft_automation.action_controller.controller import ActionController
from tft_automation.app_logging.logger import EventLogger
from tft_automation.config.schema_app import AppConfig
from tft_automation.reporting.repository import ResultRepository
from tft_automation.safety_guard.guard import SafetyGuard
from tft_automation.session_manager.loop import SessionLoop, Subscriber
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.session_manager.state_machine import SessionStateMachine
from tft_automation.session_manager.status import SessionStatus
from tft_automation.shared.contracts.protocols import GameSource
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import (
    AdvisorFeature,
    SessionState,
    SmEvent,
    StateMachineMode,
    StopSource,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.session import SessionRecord


class SessionManager:
    """Start, stop, and inspect one session. The loop checks StopSignal on every tick."""

    def __init__(
        self,
        *,
        config: AppConfig,
        config_hash: str,
        guard: SafetyGuard,
        logger: EventLogger,
        source: GameSource,
        repository: ResultRepository,
        pipeline: DecisionPipeline,
        controller: ActionController,
        mode: StateMachineMode,
        enabled_features: tuple[AdvisorFeature, ...] = (),
        clock: Callable[[], datetime] | None = None,
        max_steps: int = 200_000,
        recognizer: object | None = None,
        scheduler: object | None = None,
    ) -> None:
        self._loop = SessionLoop(
            config=config,
            config_hash=config_hash,
            guard=guard,
            logger=logger,
            source=source,
            repository=repository,
            pipeline=pipeline,
            controller=controller,
            mode=mode,
            enabled_features=enabled_features,
            clock=clock,
            max_steps=max_steps,
            recognizer=recognizer,  # type: ignore[arg-type]
            scheduler=scheduler,  # type: ignore[arg-type]
        )

    @property
    def machine(self) -> SessionStateMachine:
        return self._loop.machine

    @property
    def running(self) -> bool:
        return self._loop.running

    @property
    def repository(self) -> ResultRepository:
        return self._loop.repository

    @property
    def spectating(self) -> bool:
        return self._loop.flags.spectating

    @property
    def started_mid_match(self) -> bool:
        return self._loop.flags.started_mid_match

    def start(self, request: StartSessionRequest) -> SessionRecord:
        return self._loop.start(request)

    def stop(self, source: StopSource, reason: str) -> None:
        self._loop.request_stop(source, reason)

    def run_until_idle(self) -> SessionRecord:
        return self._loop.run_until_idle()

    def last_game(self) -> GameState | None:
        return self._loop._last_state

    def status(self) -> SessionStatus:
        record = self._loop.record
        return SessionStatus(
            session_id=None if record is None else record.session_id,
            state=self._loop.status_state(),
            matches_done=0 if record is None else record.matches_done,
            session_end_reason=None if record is None else record.session_end_reason,
            running=self._loop.running,
            mode=self._loop.machine.mode,
        )

    def subscribe(self, callback: Subscriber) -> Callable[[], None]:
        return self._loop.subscribe(callback)

    def adopt_state(self, state: SessionState, *, match_id: str) -> None:
        """Open a session and park the machine. Used to prove STOP from each state."""
        self._loop.adopt(state, match_id=match_id)

    def notify(self, event: SmEvent, guards: dict[str, bool] | None = None) -> None:
        """Dispatch one event. Drive illegal pairs enter recovery; observe pairs resync."""
        self._loop._dispatch(event, {} if guards is None else guards)

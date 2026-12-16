"""Session lifecycle. Phase steps and fault handling live in sibling modules."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime

from tft_automation.action_controller.controller import ActionController
from tft_automation.app_logging.logger import EventLogger
from tft_automation.app_logging.ulid import new_ulid
from tft_automation.config.schema_app import AppConfig
from tft_automation.reporting.repository import ResultRepository
from tft_automation.safety_guard.guard import SafetyGuard
from tft_automation.session_manager.faults import FaultOps
from tft_automation.session_manager.notes import LiveFlags, note_observation
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.session_manager.recovery import RecoveryCoordinator
from tft_automation.session_manager.resync import apply_observe_resync
from tft_automation.session_manager.state_machine import SessionStateMachine, Transition
from tft_automation.session_manager.steps import StepOps
from tft_automation.session_manager.transitions import (
    CONFIG_VALID,
    OBSERVE_RESYNC,
    STARTUP_OK,
)
from tft_automation.session_manager.vision import _Recognizer, _Scheduler, build_plan, read_state
from tft_automation.shared.contracts.protocols import GameSource
from tft_automation.shared.contracts.wiring import AdapterContext, StartSessionRequest
from tft_automation.shared.enums import (
    AdvisorFeature,
    ErrorClass,
    ErrorCode,
    Level,
    Mode,
    Phase,
    SessionEndReason,
    SessionState,
    SmEvent,
    StateMachineMode,
    StopSource,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.session import SessionRecord, StopInfo

_TERMINAL = {SessionState.SESSION_END, SessionState.ERROR, SessionState.STOPPED}
Notice = dict[str, object]
Subscriber = Callable[[Notice], None]


class SessionLoop(StepOps, FaultOps):
    """Drive or observe until the machine returns to IDLE."""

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
        recognizer: _Recognizer | None = None,
        scheduler: _Scheduler | None = None,
    ) -> None:
        self._config = config
        self._config_hash = config_hash
        self._guard = guard
        self._base_logger = logger
        self._logger = logger
        self._source = source
        self._repository = repository
        self._pipeline = pipeline
        self._controller = controller
        self._clock = clock or (lambda: datetime.now(UTC))
        self._max_steps = max_steps
        self._recognizer = recognizer
        self._scheduler = scheduler
        self._features = enabled_features
        self.machine = SessionStateMachine(mode)
        self._recovery = RecoveryCoordinator(config.recovery, guard.stop)
        self._subscribers: list[Subscriber] = []
        self._clear_run()

    def _clear_run(self) -> None:
        self._halt_requested = False
        self._running = False
        self._record = None
        self._session_id = ""
        self._match_id = None
        self._match_seed = None
        self._match_index = 0
        self._match_open = False
        self._matches_done = 0
        self._advised = 0
        self._match_ids = []
        self._recorded_id = None
        self._signals = []
        self._last_state = None
        self._pending = None
        self._stable_marker = None
        self._stable_for = 0.0
        self._phase_elapsed = 0.0
        self._rejections = 0
        self._errors = 0
        self._match_recoveries = 0
        self._end_reason = SessionEndReason.COMPLETED
        self._stop_info = None
        self._error = None
        self._saved = False
        self._in_error = False
        self._started_at = ""
        self._virtual = 0.0
        self._request_seeds = None
        self._milestones_emitted = set()
        self.machine.resume_state = None
        self.flags = LiveFlags()
        self._recovery = RecoveryCoordinator(self._config.recovery, self._guard.stop)
        self._logger = self._base_logger

    @property
    def running(self) -> bool:
        return self._running

    @property
    def record(self) -> SessionRecord | None:
        return self._record

    @property
    def repository(self) -> ResultRepository:
        return self._repository

    def subscribe(self, callback: Subscriber) -> Callable[[], None]:
        self._subscribers.append(callback)

        def unsubscribe() -> None:
            if callback in self._subscribers:
                self._subscribers.remove(callback)

        return unsubscribe

    def request_stop(self, source: StopSource, reason: str) -> None:
        if self._halt_requested:
            return
        self._stop_info = StopInfo(source=source.value, reason=reason, at=self._clock().isoformat())
        self._halt_requested = True
        active = self._running or self.machine.state not in {SessionState.IDLE, *_TERMINAL}
        if active:
            self._guard.request_stop(source, reason)

    def status_state(self) -> SessionState:
        if self._running:
            return self.machine.state
        if self._record is not None and self._record.session_end_reason is not None:
            return self._record.state
        return self.machine.state

    def start(self, request: StartSessionRequest) -> SessionRecord:
        if self._running:
            raise TftError(
                ErrorCode.SAFETY_VIOLATION,
                ErrorClass.FATAL,
                {"reason": "session_already_running"},
                message="a session is already running",
            )
        if self.machine.state is not SessionState.IDLE:
            raise TftError(
                ErrorCode.ILLEGAL_TRANSITION,
                ErrorClass.RECOVERABLE,
                {"from": self.machine.state.value},
                message="start requires IDLE",
            )
        self._clear_run()
        self._running = True
        try:
            self._open(request)
            self._pump()
        finally:
            self._running = False
        if self._record is None:
            raise TftError(
                ErrorCode.CFG_INVALID,
                ErrorClass.FATAL,
                {},
                message="session produced no record",
            )
        return self._record

    def run_until_idle(self) -> SessionRecord:
        """Pump a session opened by ``adopt``. ``start`` pumps on its own."""
        self._running = True
        try:
            self._pump()
        finally:
            self._running = False
        return self._require_record()

    def adopt(self, state: SessionState, *, match_id: str) -> None:
        """Place an opened session into ``state`` so STOP can be tested without a full match."""
        if self._record is None:
            self._open(StartSessionRequest())
        self.machine.state = state
        self._match_open = True
        self._match_id = match_id
        self._match_index = max(self._match_index, 1)
        self._match_seed = self._config.session.seed_start
        self._started_at = self._started_at or self._clock().isoformat()

    def _open(self, request: StartSessionRequest) -> None:
        self._request_seeds = request.seeds
        self._session_id = "ses_" + new_ulid(int(self._clock().timestamp() * 1000))
        self._logger = self._base_logger.child(
            module="session_manager",
            session_id=self._session_id,
        )
        self._record = self._new_record()
        self._dispatch(SmEvent.START_SESSION, {CONFIG_VALID: True})
        try:
            self._source.open(AdapterContext(self._session_id, self._config_hash))
            self._dispatch(SmEvent.INIT_OK, {STARTUP_OK: True})
            self._emit(EventType.SESSION_STARTED, {"session_id": self._session_id})
        except TftError as exc:
            self._fail_init(exc)
        except Exception as exc:
            self._fail_init(_unexpected(exc))

    def _pump(self) -> None:
        steps = 0
        while self.machine.state is not SessionState.IDLE:
            steps += 1
            if steps > self._max_steps:
                self._on_error(
                    TftError(
                        ErrorCode.RECOVERY_EXHAUSTED,
                        ErrorClass.FATAL,
                        {"steps": steps},
                        message="session step budget exhausted",
                    )
                )
                self._close()
                return
            self._step()

    def _step(self) -> None:
        # §5.1: STOP_REQUESTED also applies from SESSION_END and ERROR (not only in-progress).
        if self._halt_requested and self.machine.state not in {
            SessionState.STOPPED,
            SessionState.IDLE,
        }:
            self._enter_stop()
            return
        if self.machine.state in _TERMINAL:
            self._close()
            return
        try:
            self._step_body()
        except TftError as exc:
            self._on_error(exc)
        else:
            self._recovery.reset_transient()

    def _dispatch(self, event: SmEvent, guards: dict[str, bool]) -> Transition | None:
        try:
            transition = self.machine.dispatch(event, guards)
        except TftError as exc:
            if exc.code is ErrorCode.ILLEGAL_TRANSITION and not self._in_error:
                self._on_error(exc)
                return None
            raise
        if transition.guard_id == OBSERVE_RESYNC:
            self._emit(
                EventType.OBSERVE_RESYNC,
                {"event": event.value, "state": self.machine.state.value},
                level=Level.WARN,
            )
            apply_observe_resync(self.machine, self._last_state, self._emit_transition)
            return transition
        self._phase_elapsed = 0.0
        self._emit(
            EventType.STATE_TRANSITION,
            {
                "from": transition.from_state.value,
                "to": transition.to_state.value,
                "event": event.value,
            },
        )
        return transition

    def _observe(self) -> GameState:
        phase = Phase.UNKNOWN if self._last_state is None else self._last_state.phase
        stage = None
        if self._last_state is not None and self._last_state.stage is not None:
            stage = self._last_state.stage.label
        plan = build_plan(self._scheduler, phase, stage)
        state = read_state(self._source, plan, self._recognizer, self._last_state)
        note_observation(self.flags, state, self.machine.mode)
        self._last_state = state
        return state

    def _emit_transition(self, event: SmEvent, previous: SessionState, nxt: SessionState) -> None:
        self._phase_elapsed = 0.0
        self._emit(
            EventType.STATE_TRANSITION,
            {"from": previous.value, "to": nxt.value, "event": event.value},
        )

    def _remember(self, match_id: str) -> None:
        self._recorded_id = match_id
        if match_id not in self._match_ids:
            self._match_ids.append(match_id)
            self._matches_done += 1

    def _new_record(self) -> SessionRecord:
        live = self._config.adapter.type is Mode.LIVE_ADVISOR
        tft_set = self._config.data_catalog.tft_set or "unknown"
        return SessionRecord(
            session_id=self._session_id,
            environment=self._config.environment,
            adapter_type=self._config.adapter.type,
            policy_profile=self._config.policy.profile,
            enabled_features=self._features,
            config_hash=self._config_hash,
            scenario_id=_scenario_id(self._config.scenario.path),
            tft_set=tft_set,
            max_matches=None if live else self._config.session.max_matches_per_session,
            advise_limit=self._config.live.max_matches_advised if live else None,
            advised_matches=0,
            surrender_at_stage=self._config.scenario.surrender_at_stage,
            started_at=self._clock().isoformat(),
            ended_at=None,
            state=self.machine.state,
            session_end_reason=None,
            matches_done=0,
            match_ids=(),
        )

    def _fail_init(self, error: TftError) -> None:
        self._error = error
        self._end_reason = SessionEndReason.ERROR
        self._emit(EventType.ERROR_RAISED, {"error_code": error.code.value}, level=Level.ERROR)
        self._dispatch(SmEvent.INIT_FAILED, {})

    def _close_source(self) -> None:
        try:
            self._source.close()
        except Exception as exc:
            self._emit(
                EventType.ERROR_RAISED,
                {"error_code": "close", "type": type(exc).__name__},
                level=Level.WARN,
            )

    def _require_record(self) -> SessionRecord:
        if self._record is None:
            raise TftError(ErrorCode.CFG_INVALID, ErrorClass.FATAL, {}, message="missing session")
        return self._record

    def _emit(
        self,
        event_type: EventType,
        payload: Mapping[str, object],
        *,
        level: Level = Level.INFO,
    ) -> None:
        body = dict(payload)
        self._logger.emit(event_type, body, level=level, session_state=self.machine.state)
        notice: Notice = {
            "type": event_type.value,
            "state": self.machine.state.value,
            "payload": body,
        }
        for callback in tuple(self._subscribers):
            try:
                callback(notice)
            except Exception:
                self._logger.emit(
                    EventType.ERROR_RAISED,
                    {"reason_code": "subscriber_failed"},
                    level=Level.WARN,
                )


def _scenario_id(path: str) -> str:
    name = path.replace("\\", "/").rstrip("/").split("/")[-1]
    return name.rsplit(".", 1)[0] if "." in name else (name or "default")


def _unexpected(exc: Exception) -> TftError:
    return TftError(
        ErrorCode.SAFETY_VIOLATION,
        ErrorClass.FATAL,
        {"unexpected": type(exc).__name__},
        message=str(exc),
    )

"""The only caller of execute or publish. Pipeline order is MODULE_SPECIFICATION §8."""

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic

from tft_automation.action_controller.conflicts import losers
from tft_automation.action_controller.preconditions import Budget, commit, rejection
from tft_automation.action_controller.routing import (
    feature_of,
    priority_adjust,
    to_suggestion,
    weak_inputs,
)
from tft_automation.app_logging.logger import EventLogger
from tft_automation.config.schema_session import ActionConfig
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.shared.contracts.protocols import AdvisorOutput, ExecutableAdapter
from tft_automation.shared.contracts.protocols import FeaturePolicy as FeatureView
from tft_automation.shared.enums import ErrorClass, ErrorCode, ExecutionMode, Level, Mode
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.actions import (
    ActionIntent,
    ActionResult,
    Suggestion,
    SurrenderParams,
)
from tft_automation.shared.models.game_state import GameState

_FEATURE_OFF = "FEATURE_DISABLED_BY_POLICY"


@dataclass
class _Row:
    index: int
    intent: ActionIntent
    result: ActionResult | None = None


class _Silent:
    def publish(self, suggestion: Suggestion) -> None:
        del suggestion


class ActionController:
    """Validate, order, and route intents. Consecutive-rejection limits stay in Session Manager."""

    def __init__(
        self,
        *,
        mode: ExecutionMode,
        executor: ExecutableAdapter | None,
        output: AdvisorOutput | None,
        gate: SafetyGate,
        features: FeatureView,
        cfg: ActionConfig,
        log: EventLogger | None = None,
        suggestion_ttl_ms: int = 4000,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if (mode is ExecutionMode.EXECUTE) != (executor is not None):
            raise TftError(
                ErrorCode.SAFETY_VIOLATION,
                ErrorClass.FATAL,
                {"mode": mode.value, "executor": executor is not None},
                message="EXECUTE requires an executor and SUGGEST_ONLY forbids one",
            )
        if mode is ExecutionMode.EXECUTE and executor is not None:
            adapter_type = getattr(executor, "adapter_type", None)
            if adapter_type is not Mode.SIMULATOR:
                raise TftError(
                    ErrorCode.SAFETY_VIOLATION,
                    ErrorClass.FATAL,
                    {
                        "mode": mode.value,
                        "adapter_type": None if adapter_type is None else str(adapter_type),
                    },
                    message="EXECUTE only accepts a simulator executor",
                )
        self.mode = mode
        self._executor = executor
        self._output: AdvisorOutput = _Silent() if output is None else output
        self._gate = gate
        self._features = features
        self._cfg = cfg
        self._log = None if log is None else log.child(module="action_controller")
        self._ttl = suggestion_ttl_ms
        self._clock = monotonic if clock is None else clock
        self._cancelled = False
        self._last_tick: int | None = None
        self._last_at = 0.0
        self.routed: list[str] = []
        if self._log is not None and mode is ExecutionMode.EXECUTE:
            self._log.emit(
                EventType.SAFETY_CHECK_PASSED,
                {"guard": "execute_simulator_only", "mode": mode.value},
                level=Level.INFO,
            )

    @property
    def cancelled(self) -> bool:
        return self._cancelled

    def cancel_all(self, reason: str = "") -> None:
        """STOP and recovery call this. Later submit calls return CANCELLED."""
        del reason
        self._cancelled = True

    def submit(
        self,
        intents: tuple[ActionIntent, ...],
        state: GameState,
    ) -> tuple[ActionResult, ...]:
        if not intents:
            return ()
        if self._cancelled or self._gate.is_stopped():
            rows = tuple(
                _Row(index, item, _cancelled(item, "stopped")) for index, item in enumerate(intents)
            )
            self._record(rows, state.tick)
            return tuple(_require(row) for row in rows)
        rows = tuple(_Row(index, intent) for index, intent in enumerate(intents))
        self._conflicts(rows)
        self._stale(rows, state)
        ordered = self._ordered(rows, state)
        self._project(ordered, state)
        self._rate(ordered, state.tick)
        self._gate_and_permit(ordered)
        self._route(ordered, state)
        self._record(rows, state.tick)
        return tuple(_require(row) for row in rows)

    def _conflicts(self, rows: tuple[_Row, ...]) -> None:
        intents = tuple(row.intent for row in rows)
        for index in losers(intents, self._cfg.conflict_resolution):
            rows[index].result = _cancelled(rows[index].intent, "conflict")

    def _stale(self, rows: tuple[_Row, ...], state: GameState) -> None:
        for row in rows:
            if row.result is not None:
                continue
            intent = row.intent
            expired = intent.expires_tick < state.tick
            moved = intent.based_on_state_hash != state.state_hash
            if expired or moved:
                row.result = _rejected(intent, ErrorCode.INTENT_REJECTED_STALE, "stale")

    def _ordered(self, rows: tuple[_Row, ...], state: GameState) -> list[_Row]:
        pending = [row for row in rows if row.result is None]
        pending.sort(
            key=lambda row: (
                -priority_adjust(row.intent, state, self.mode),
                row.index,
            )
        )
        return pending

    def _project(self, rows: list[_Row], state: GameState) -> None:
        budget = Budget.from_state(state)
        for row in rows:
            detail = rejection(row.intent, state, budget)
            if detail is None:
                commit(row.intent, state, budget)
                continue
            row.result = _rejected(row.intent, ErrorCode.INTENT_REJECTED_PRECONDITION, detail)

    def _rate(self, rows: list[_Row], tick: int) -> None:
        open_rows = [row for row in rows if row.result is None]
        if not open_rows:
            return
        if not self._interval_open(tick):
            for row in open_rows:
                row.result = _rejected(row.intent, ErrorCode.INTENT_REJECTED_RATE_LIMIT, "interval")
            return
        limit = self._cfg.max_intents_per_tick
        kept = 0
        for row in open_rows:
            if kept >= limit:
                row.result = _rejected(row.intent, ErrorCode.INTENT_REJECTED_RATE_LIMIT, "tick")
                continue
            kept += 1
        if kept:
            self._last_tick = tick
            self._last_at = self._clock()

    def _interval_open(self, tick: int) -> bool:
        if self._cfg.min_interval_ms <= 0 or self._last_tick is None or tick != self._last_tick:
            return True
        elapsed_ms = (self._clock() - self._last_at) * 1000
        return elapsed_ms >= self._cfg.min_interval_ms

    def _gate_and_permit(self, rows: list[_Row]) -> None:
        logged: set[str] = set()
        for row in rows:
            if row.result is not None:
                continue
            if self.mode is ExecutionMode.SUGGEST_ONLY:
                blocked = self._feature_block(row.intent, logged)
                if blocked is not None:
                    row.result = blocked
                    continue
            if not self._gate.permit(row.intent, self.mode):
                row.result = _cancelled(row.intent, "permit")

    def _feature_block(self, intent: ActionIntent, logged: set[str]) -> ActionResult | None:
        feature = feature_of(intent)
        if feature is None or self._features.allows(feature):
            return None
        if feature.value not in logged:
            logged.add(feature.value)
            self._emit(
                EventType.FEATURE_DISABLED_BY_POLICY,
                {"feature": feature.value, "intent_id": intent.intent_id},
                level=Level.INFO,
            )
        return _cancelled(intent, _FEATURE_OFF)

    def _route(self, rows: list[_Row], state: GameState) -> None:
        surrendered = False
        cleared = False
        for row in rows:
            if row.result is not None:
                continue
            if surrendered:
                row.result = _cancelled(row.intent, "surrender")
                continue
            if self._stopped_before_dispatch(row.intent):
                row.result = _cancelled(row.intent, "stopped")
                continue
            if self.mode is ExecutionMode.SUGGEST_ONLY and state.spectating:
                row.result = _cancelled(row.intent, "spectating")
                cleared = True
                continue
            row.result = self._dispatch(row.intent, state)
            if row.result.status in {"EXECUTED", "SUGGESTED"}:
                self.routed.append(row.intent.intent_id)
            if row.result.status == "EXECUTED" and isinstance(row.intent.params, SurrenderParams):
                surrendered = True
        if cleared:
            clear = getattr(self._output, "suggestion_clear", None)
            if callable(clear):
                clear()

    def _stopped_before_dispatch(self, intent: ActionIntent) -> bool:
        """Re-check STOP/permit immediately before each dispatch (MODULE_SPEC §8)."""
        if self._cancelled or self._gate.is_stopped():
            return True
        return not self._gate.permit(intent, self.mode)

    def _dispatch(self, intent: ActionIntent, state: GameState) -> ActionResult:
        if self.mode is ExecutionMode.EXECUTE:
            return self._execute(intent)
        suggestion = to_suggestion(intent, state, self._ttl)
        self._output.publish(suggestion)
        if weak_inputs(intent, state):
            self._emit(
                EventType.SUGGESTION_PUBLISHED,
                {
                    "intent_id": intent.intent_id,
                    "message_key": suggestion.message_key,
                    "weak": True,
                },
                level=Level.WARN,
            )
        return ActionResult(intent_id=intent.intent_id, status="SUGGESTED")

    def _execute(self, intent: ActionIntent) -> ActionResult:
        executor = self._executor
        if executor is None:
            raise TftError(
                ErrorCode.SAFETY_VIOLATION,
                ErrorClass.FATAL,
                {},
                message="EXECUTE has no executor",
            )
        try:
            return executor.execute(intent)
        except TftError as exc:
            return ActionResult(
                intent_id=intent.intent_id,
                status="FAILED",
                error_code=exc.code,
                detail=exc.error_class.value,
            )
        except Exception as exc:
            self._emit(
                EventType.INTENT_FAILED,
                {
                    "intent_id": intent.intent_id,
                    "error_code": ErrorCode.STATE_INCONSISTENT.value,
                    "detail": type(exc).__name__,
                },
                level=Level.WARN,
            )
            return ActionResult(
                intent_id=intent.intent_id,
                status="FAILED",
                error_code=ErrorCode.STATE_INCONSISTENT,
                detail=type(exc).__name__,
            )

    def _record(self, rows: tuple[_Row, ...], tick: int) -> None:
        for row in rows:
            result = _require(row)
            if result.status == "REJECTED":
                self._emit(
                    EventType.INTENT_REJECTED,
                    {
                        "intent_id": row.intent.intent_id,
                        "error_code": _code(result),
                        "detail": result.detail,
                    },
                    tick=tick,
                )
            elif result.status == "CANCELLED":
                self._emit(
                    EventType.INTENT_REJECTED,
                    {
                        "intent_id": row.intent.intent_id,
                        "status": "CANCELLED",
                        "reason": result.detail or "",
                    },
                    tick=tick,
                )
            elif result.status == "FAILED":
                self._emit(
                    EventType.INTENT_FAILED,
                    {"intent_id": row.intent.intent_id, "error_code": _code(result)},
                    level=Level.WARN,
                    tick=tick,
                )
            elif result.status == "EXECUTED":
                self._emit(
                    EventType.INTENT_EXECUTED,
                    {"intent_id": row.intent.intent_id},
                    tick=tick,
                )
            elif result.status == "SUGGESTED":
                self._emit(
                    EventType.SUGGESTION_PUBLISHED,
                    {"intent_id": row.intent.intent_id},
                    tick=tick,
                )

    def _emit(
        self,
        event_type: EventType,
        payload: dict[str, object],
        *,
        level: Level = Level.INFO,
        tick: int | None = None,
    ) -> None:
        if self._log is None:
            return
        self._log.emit(event_type, payload, level=level, tick=tick)


def _cancelled(intent: ActionIntent, detail: str) -> ActionResult:
    return ActionResult(intent_id=intent.intent_id, status="CANCELLED", detail=detail)


def _rejected(intent: ActionIntent, code: ErrorCode, detail: str) -> ActionResult:
    return ActionResult(
        intent_id=intent.intent_id,
        status="REJECTED",
        error_code=code,
        detail=detail,
    )


def _require(row: _Row) -> ActionResult:
    if row.result is None:
        raise TftError(
            ErrorCode.STATE_INCONSISTENT,
            ErrorClass.RECOVERABLE,
            {"intent_id": row.intent.intent_id},
            message="intent left the pipeline without a result",
        )
    return row.result


def _code(result: ActionResult) -> str:
    if result.error_code is None:
        return ""
    return result.error_code.value

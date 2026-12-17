"""Recovery entry, STOP, and session close."""

from pathlib import Path

from tft_automation.session_manager.fields import LoopFields
from tft_automation.session_manager.finalize import finalize_session
from tft_automation.session_manager.results import incomplete_match
from tft_automation.session_manager.transitions import FATAL, NOT_FATAL, REPORT_READY
from tft_automation.shared.enums import (
    ErrorClass,
    ErrorCode,
    Level,
    SessionEndReason,
    SessionState,
    SmEvent,
    StopSource,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.session import StopInfo

_QUEUE_FAULTS = {ErrorCode.QUEUE_TIMEOUT, ErrorCode.MATCH_LOAD_TIMEOUT}
_TERMINAL = {SessionState.SESSION_END, SessionState.ERROR, SessionState.STOPPED}


class FaultOps(LoopFields):
    """Turns a TftError into a retry, RECOVERING, ERROR, or STOPPED."""

    def _on_error(self, error: TftError) -> None:
        if self._in_error:
            return
        self._in_error = True
        try:
            if self._halt_requested or error.code is ErrorCode.STOP_REQUESTED:
                self._enter_stop()
                return
            self._errors += 1
            self._error = error
            kind = self._recovery.classify(error)
            payload: dict[str, object] = {
                "error_code": error.code.value,
                "error_class": kind.value,
            }
            for key in ("seconds", "budget"):
                if key in error.context:
                    payload[key] = error.context[key]
            self._emit(EventType.ERROR_RAISED, payload, level=Level.ERROR)
            if error.code is ErrorCode.NO_VALID_STATE:
                self._valid_watchdog.reset()
                self._emit(
                    EventType.NO_VALID_STATE,
                    {**payload, "watchdog_reset": True},
                    level=Level.WARN,
                )
            if kind is ErrorClass.FATAL:
                self._end_reason = SessionEndReason.ERROR
                self._dispatch(SmEvent.ERROR_RAISED, {FATAL: True, NOT_FATAL: False})
                return
            if kind is ErrorClass.TRANSIENT and self._recovery.consume_transient():
                return
            if self._halt_requested:
                self._enter_stop()
                return
            before = self._recovery.recoveries_count
            self._recovery.begin(self._virtual)
            self._match_recoveries += self._recovery.recoveries_count - before
            self._emit(EventType.RECOVERY_STARTED, {"attempts": self._recovery.attempts})
            self._dispatch(SmEvent.ERROR_RAISED, {NOT_FATAL: True, FATAL: False})
            if error.code in _QUEUE_FAULTS:
                self.machine.resume_state = SessionState.QUEUEING
                self._match_open = False
        finally:
            self._in_error = False

    def _enter_stop(self) -> None:
        self._controller.cancel_all()
        self._save_incomplete()
        self._end_reason = SessionEndReason.STOPPED
        if self._stop_info is None:
            self._stop_info = StopInfo(
                source=StopSource.INTERNAL.value,
                reason="stop",
                at=self._clock().isoformat(),
            )
        self._emit(EventType.STOP_COMPLETED, {"source": self._stop_info.source})
        if self.machine.state is not SessionState.STOPPED:
            self._dispatch(SmEvent.STOP_REQUESTED, {})

    def _close(self) -> None:
        if not self._saved:
            if self.machine.state is SessionState.STOPPED:
                self._end_reason = SessionEndReason.STOPPED
            self._record = finalize_session(
                self._require_record(),
                reason=self._end_reason,
                state=self.machine.state,
                repository=self._repository,
                logger=self._logger,
                clock=self._clock,
                matches_done=self._matches_done,
                match_ids=tuple(self._match_ids),
                advised_matches=self._advised,
                stop_info=self._stop_info,
                error=self._error,
            )
            self._saved = True
            self._publish_reports()
            self._close_source()
        if self.machine.state in _TERMINAL:
            self._dispatch(SmEvent.SESSION_CLOSED, {REPORT_READY: True})

    def _save_incomplete(self) -> None:
        if self._match_id is None or self._recorded_id == self._match_id:
            return
        result = incomplete_match(
            match_id=self._match_id,
            session_id=self._session_id,
            index=max(self._match_index, 1),
            mode=self._config.adapter.type,
            seed=self._match_seed,
            started_at=self._started_at or self._clock().isoformat(),
            ended_at=self._clock().isoformat(),
            state=self._last_state,
            errors_count=self._errors,
            recoveries_count=self._match_recoveries,
        )
        try:
            self._repository.save_match_result(result)
        except TftError as exc:
            self._emit(
                EventType.ERROR_RAISED,
                {"error_code": exc.code.value, "where": "incomplete"},
                level=Level.ERROR,
            )
            return
        self._remember(result.match_id)

    def _publish_reports(self) -> None:
        record = self._record
        if record is None or record.session_id == "":
            return
        try:
            from tft_automation.reporting.generator import ReportGenerator

            output = _report_dir(self._repository.root, self._config.reporting.output_dir)
            ReportGenerator(self._repository, output).generate(
                record.session_id,
                self._config.reporting.formats,
            )
            self._emit(EventType.REPORT_GENERATED, {"session_id": record.session_id})
        except Exception as exc:
            self._emit(
                EventType.ERROR_RAISED,
                {"error_code": "report", "type": type(exc).__name__},
                level=Level.ERROR,
            )


def _report_dir(results_root: Path, configured: str) -> Path:
    path = Path(configured)
    if path.is_absolute():
        return path
    return results_root.parent / path.name

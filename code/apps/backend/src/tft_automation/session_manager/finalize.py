"""Shared finalize for SESSION_END, ERROR, and STOPPED."""

from collections.abc import Callable
from datetime import datetime

from tft_automation.app_logging.logger import EventLogger
from tft_automation.reporting.repository import ResultRepository
from tft_automation.shared.enums import Level, SessionEndReason, SessionState
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.session import ErrorInfo, SessionRecord, StopInfo


def finalize_session(
    record: SessionRecord,
    *,
    reason: SessionEndReason,
    state: SessionState,
    repository: ResultRepository,
    logger: EventLogger,
    clock: Callable[[], datetime],
    matches_done: int,
    match_ids: tuple[str, ...],
    advised_matches: int,
    stop_info: StopInfo | None,
    error: TftError | None,
) -> SessionRecord:
    """Save the session, flush the log, and emit SESSION_ENDED."""
    ended = record.model_copy(
        update={
            "state": state,
            "session_end_reason": reason,
            "ended_at": clock().isoformat(),
            "matches_done": matches_done,
            "match_ids": match_ids,
            "advised_matches": advised_matches,
            "stop_info": stop_info,
            "error_info": None
            if error is None
            else ErrorInfo(code=error.code, message=str(error)),
        }
    )
    try:
        repository.save_session_record(ended)
    except TftError as exc:
        logger.emit(
            EventType.ERROR_RAISED,
            {"error_code": exc.code.value, "where": "session_record"},
            level=Level.ERROR,
            session_state=state,
        )
    logger.emit(
        EventType.SESSION_ENDED,
        {
            "session_end_reason": reason.value,
            "matches_done": matches_done,
        },
        session_state=state,
    )
    logger.flush()
    return ended

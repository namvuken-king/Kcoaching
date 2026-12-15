"""Snapshot returned by SessionManager.status and the REST API."""

from tft_automation.shared.enums import SessionEndReason, SessionState, StateMachineMode
from tft_automation.shared.models.base import ApiModel


class SessionStatus(ApiModel):
    session_id: str | None = None
    state: SessionState
    matches_done: int = 0
    session_end_reason: SessionEndReason | None = None
    running: bool = False
    mode: StateMachineMode

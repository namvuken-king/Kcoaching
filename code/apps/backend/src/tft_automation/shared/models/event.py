"""Structured event written by EventLogger (DATA_FLOW §2.5)."""

from typing import Any, Literal

from pydantic import Field

from tft_automation.shared.constants import SCHEMA_VERSION
from tft_automation.shared.enums import Level, SessionState
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.base import ApiModel


class Event(ApiModel):
    schema_version: Literal[2] = SCHEMA_VERSION
    event_id: str = Field(min_length=1)
    ts: str = Field(min_length=1)
    session_id: str | None = None
    match_id: str | None = None
    tick: int | None = Field(default=None, ge=0)
    module: str = Field(min_length=1)
    level: Level
    type: EventType
    session_state: SessionState | None = None
    correlation_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

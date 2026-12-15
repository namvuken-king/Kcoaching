"""Narrow logger used by the match. Catalog lookups do not emit events."""

from collections.abc import Mapping
from typing import Any, Protocol

from tft_automation.app_logging.logger import EventLogger
from tft_automation.shared.enums import Level
from tft_automation.shared.event_types import EventType


class SimLog(Protocol):
    def emit(
        self,
        event_type: EventType,
        payload: Mapping[str, Any] | None = None,
        *,
        level: Level = Level.INFO,
        tick: int | None = None,
    ) -> None: ...


class NullSimLog:
    def emit(
        self,
        event_type: EventType,
        payload: Mapping[str, Any] | None = None,
        *,
        level: Level = Level.INFO,
        tick: int | None = None,
    ) -> None:
        _ = (event_type, payload, level, tick)


class LoggerSimLog:
    def __init__(self, logger: EventLogger) -> None:
        self._logger = logger

    def emit(
        self,
        event_type: EventType,
        payload: Mapping[str, Any] | None = None,
        *,
        level: Level = Level.INFO,
        tick: int | None = None,
    ) -> None:
        self._logger.emit(event_type, payload, level=level, tick=tick)

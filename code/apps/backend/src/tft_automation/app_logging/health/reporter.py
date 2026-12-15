"""Periodic HEALTH_SUMMARY. Probes are callbacks so this package imports nobody else."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from tft_automation.app_logging.logger import EventLogger
from tft_automation.shared.enums import Level
from tft_automation.shared.event_types import EventType


class HealthReporter:
    """Emits HEALTH_SUMMARY when the configured interval has elapsed."""

    def __init__(
        self,
        logger: EventLogger,
        *,
        interval_seconds: float,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be > 0")
        self._logger = logger
        self._interval = interval_seconds
        self._clock = clock or (lambda: datetime.now(UTC))
        self._probes: dict[str, Callable[[], Mapping[str, Any]]] = {}
        self._last: datetime | None = None

    def register(self, name: str, probe: Callable[[], Mapping[str, Any]]) -> None:
        self._probes[name] = probe

    def maybe_emit(self) -> bool:
        now = self._clock()
        if self._last is not None and (now - self._last).total_seconds() < self._interval:
            return False
        payload = {name: dict(probe()) for name, probe in self._probes.items()}
        self._logger.emit(EventType.HEALTH_SUMMARY, payload, level=Level.INFO)
        self._last = now
        return True

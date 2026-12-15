"""SafetyGuard: stop, run limit, gate, and the P0 startup checks."""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from tft_automation.app_logging.logger import EventLogger
from tft_automation.config.schema_app import AppConfig
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.safety_guard.startup import collect_startup_violations
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.contracts.wiring import Wiring
from tft_automation.shared.enums import (
    ErrorClass,
    ErrorCode,
    Level,
    Mode,
    RunLimitStatus,
    StopSource,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType


@dataclass(frozen=True)
class StopRequest:
    source: StopSource
    reason: str
    at: str


class SafetyGuard:
    def __init__(
        self,
        config: AppConfig,
        *,
        logger: EventLogger | None = None,
        clock: Callable[[], datetime] | None = None,
        stop: StopSignal | None = None,
    ) -> None:
        self._config = config
        self._logger = logger
        self._clock = clock or (lambda: datetime.now(UTC))
        self._stop = stop or StopSignal()
        self._lock = threading.Lock()
        self._request: StopRequest | None = None

    @property
    def stop(self) -> StopSignal:
        return self._stop

    @property
    def config(self) -> AppConfig:
        return self._config

    def request_stop(self, source: StopSource, reason: str) -> None:
        """First caller wins. Later calls still leave the signal set."""
        with self._lock:
            first = self._request is None
            if first:
                self._request = StopRequest(
                    source=source, reason=reason, at=self._clock().isoformat()
                )
            self._stop.set()
        if first and self._logger is not None:
            self._logger.emit(
                EventType.STOP_REQUESTED,
                {"source": source.value, "reason": reason},
                level=Level.WARN,
            )

    def stop_request(self) -> StopRequest | None:
        with self._lock:
            return self._request

    def check_run_limit(self, matches_done: int) -> RunLimitStatus:
        """Live ignores max_matches (RV-04). ADVISE_LIMIT is a session field, not this check."""
        if matches_done < 0:
            raise TftError(
                ErrorCode.CFG_INVALID,
                ErrorClass.FATAL,
                {"matches_done": matches_done},
                message="matches_done must be >= 0",
            )
        if self._config.adapter.type is Mode.LIVE_ADVISOR:
            return RunLimitStatus.OK
        if matches_done >= self._config.session.max_matches_per_session:
            return RunLimitStatus.LIMIT_REACHED
        return RunLimitStatus.OK

    def gate(self) -> SafetyGate:
        return SafetyGate(self._stop)

    def assert_startup(self, config: AppConfig, wiring: Wiring) -> None:
        violations = collect_startup_violations(config, wiring, self._stop)
        if not violations:
            if self._logger is not None:
                self._logger.emit(
                    EventType.SAFETY_CHECK_PASSED,
                    {"adapter": config.adapter.type.value},
                )
            return
        rules = [item.guard_id for item in violations]
        if self._logger is not None:
            self._logger.emit(
                EventType.SAFETY_VIOLATION,
                {"rules": rules},
                level=Level.ERROR,
            )
        raise TftError(
            ErrorCode.SAFETY_VIOLATION,
            ErrorClass.FATAL,
            {
                "rules": rules,
                "errors": [{"rule": item.guard_id, "message": item.message} for item in violations],
            },
            message="; ".join(f"{item.guard_id}: {item.message}" for item in violations),
        )

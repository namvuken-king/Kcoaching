"""Classify failures and count recovery attempts. STOP cancels the wait (F-11)."""

from collections.abc import Callable

from tft_automation.config.schema_session import RecoveryConfig
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError


class RecoveryCoordinator:
    """Transient retries stay in the current state. Recoverable work enters RECOVERING."""

    def __init__(
        self,
        config: RecoveryConfig,
        stop: StopSignal,
        *,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        self._config = config
        self._stop = stop
        self._sleeper = sleeper
        self.attempts = 0
        self.recoveries_count = 0
        self._transient_used = 0
        self._origin: float | None = None

    def classify(self, error: TftError) -> ErrorClass:
        if error.code is ErrorCode.STOP_REQUESTED:
            return ErrorClass.FATAL
        return error.error_class

    def reset_transient(self) -> None:
        self._transient_used = 0

    def consume_transient(self) -> bool:
        """Return True when the caller should retry without changing state."""
        if self._transient_used >= self._config.transient_retries:
            self._transient_used = 0
            return False
        self._transient_used += 1
        return self._wait()

    def begin(self, now: float) -> None:
        if self._origin is None:
            self._origin = now
        self.attempts += 1
        self.recoveries_count += 1
        self._transient_used = 0

    def exhausted(self, now: float) -> bool:
        if self.attempts > self._config.max_attempts:
            return True
        if self._origin is None:
            return False
        return (now - self._origin) > self._config.max_total_seconds

    def _wait(self) -> bool:
        delay = self._config.backoff_ms / 1000
        if delay <= 0 or self._sleeper is None:
            return not self._stop.is_set()
        waited = 0.0
        step = min(delay, 0.05)
        while waited < delay:
            if self._stop.is_set():
                return False
            self._sleeper(step)
            waited += step
        return not self._stop.is_set()

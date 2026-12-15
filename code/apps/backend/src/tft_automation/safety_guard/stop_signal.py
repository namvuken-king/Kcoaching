"""Thread-safe stop flag. set() is idempotent and is never cleared."""

import threading


class StopSignal:
    def __init__(self) -> None:
        self._event = threading.Event()

    def is_set(self) -> bool:
        return self._event.is_set()

    def set(self) -> None:
        self._event.set()

    def wait(self, timeout: float | None = None) -> bool:
        return self._event.wait(timeout)

    def self_check(self) -> bool:
        """Dry-run: wait(0) agrees with is_set and does not set the production flag."""
        return self.wait(0) is self.is_set()

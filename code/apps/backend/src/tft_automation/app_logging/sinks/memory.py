"""In-memory sink for tests."""

import threading

from tft_automation.shared.models.event import Event


class InMemorySink:
    def __init__(self) -> None:
        self._events: list[Event] = []
        self._lock = threading.Lock()

    def write(self, event: Event) -> None:
        with self._lock:
            self._events.append(event)

    def snapshot(self) -> tuple[Event, ...]:
        with self._lock:
            return tuple(self._events)

    def flush(self) -> None:
        return None

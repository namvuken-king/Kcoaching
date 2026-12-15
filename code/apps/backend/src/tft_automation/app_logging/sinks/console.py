"""Line-oriented console sink."""

import threading
from typing import TextIO

from tft_automation.shared.models.event import Event


class ConsoleSink:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._lock = threading.Lock()

    def write(self, event: Event) -> None:
        line = event.model_dump_json() + "\n"
        with self._lock:
            self._stream.write(line)
            self._stream.flush()

    def flush(self) -> None:
        with self._lock:
            self._stream.flush()

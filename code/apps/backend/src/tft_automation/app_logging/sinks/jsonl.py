"""JSONL file sink with size rotation and a cap that drops the older half."""

import threading
from pathlib import Path

from tft_automation.shared.models.event import Event


class JsonlFileSink:
    """``rotation_bytes`` and ``cap_bytes`` come from logging.rotation_mb and main_log_cap_mb."""

    def __init__(self, path: Path, *, rotation_bytes: int, max_files: int, cap_bytes: int) -> None:
        if rotation_bytes <= 0 or max_files < 1 or cap_bytes <= 0:
            raise ValueError("rotation and cap must be positive and max_files must be >= 1")
        self._path = path
        self._rotation_bytes = rotation_bytes
        self._max_files = max_files
        self._cap_bytes = cap_bytes
        self._lock = threading.Lock()

    def write(self, event: Event) -> None:
        payload = (event.model_dump_json() + "\n").encode("utf-8")
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            current = self._path.stat().st_size if self._path.exists() else 0
            if current > 0 and current + len(payload) > self._rotation_bytes:
                self._rotate()
            with self._path.open("ab") as handle:
                handle.write(payload)
            self._trim()

    def flush(self) -> None:
        return None

    def _backup(self, index: int) -> Path:
        return self._path.with_name(f"{self._path.name}.{index}")

    def _rotate(self) -> None:
        if self._max_files <= 1:
            if self._path.exists():
                self._path.unlink()
            return
        oldest = self._backup(self._max_files - 1)
        if oldest.exists():
            oldest.unlink()
        for index in range(self._max_files - 2, 0, -1):
            source = self._backup(index)
            if source.exists():
                source.replace(self._backup(index + 1))
        if self._path.exists():
            self._path.replace(self._backup(1))

    def _trim(self) -> None:
        while self._path.exists() and self._path.stat().st_size > self._cap_bytes:
            data = self._path.read_bytes()
            if len(data) <= self._cap_bytes:
                return
            half = data[len(data) // 2 :]
            newline = half.find(b"\n")
            if newline >= 0:
                half = half[newline + 1 :]
            if not half or len(half) >= len(data):
                self._path.write_bytes(data[-self._cap_bytes :])
                return
            self._path.write_bytes(half)

"""Crash records go through the same redact keys as the event log (R-12)."""

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tft_automation.app_logging.redact import redact_mapping


class CrashHandler:
    def __init__(self, directory: Path, *, redact_keys: frozenset[str]) -> None:
        self._directory = directory
        self._keys = redact_keys

    def record(
        self,
        exc: BaseException,
        *,
        ram_available_mb: float | None = None,
        context: Mapping[str, Any] | None = None,
        when: datetime | None = None,
    ) -> Path:
        self._directory.mkdir(parents=True, exist_ok=True)
        moment = when or datetime.now(UTC)
        payload: dict[str, Any] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "ram_available_mb": ram_available_mb,
            "context": redact_mapping(dict(context or {}), self._keys),
        }
        path = self._directory / f"{moment.strftime('%Y%m%dT%H%M%S%fZ')}.json"
        path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
        return path

    def hook(self) -> Any:
        """Return an excepthook that records and does not re-raise into the caller."""

        def _hook(exc_type: type[BaseException], exc: BaseException, traceback: object) -> None:
            del exc_type, traceback
            self.record(exc)

        return _hook

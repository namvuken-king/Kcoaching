"""EventLogger. Sink errors are counted and do not propagate to the caller."""

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

from tft_automation.app_logging.options import LoggerOptions
from tft_automation.app_logging.redact import mask_debug, redact_mapping
from tft_automation.app_logging.ulid import new_ulid
from tft_automation.shared.enums import Level, SessionState
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.event import Event

_RANK: dict[Level, int] = {Level.DEBUG: 10, Level.INFO: 20, Level.WARN: 30, Level.ERROR: 40}


class EventSink(Protocol):
    def write(self, event: Event) -> None: ...

    def flush(self) -> None: ...


@dataclass
class _LoggerState:
    options: LoggerOptions
    sinks: list[EventSink]
    console: EventSink
    lock: threading.Lock = field(default_factory=threading.Lock)
    failures: int = 0
    last_failure: str = ""
    debug_samples: dict[str, int] = field(default_factory=dict)


class EventLogger:
    """Structured logger. Children share sinks, failure counts, and sample caps."""

    def __init__(
        self,
        sinks: Sequence[EventSink],
        options: LoggerOptions,
        *,
        module: str,
        console: EventSink,
        clock: Callable[[], datetime] | None = None,
        session_id: str | None = None,
        match_id: str | None = None,
        state: _LoggerState | None = None,
    ) -> None:
        self._module = module
        self._session_id = session_id
        self._match_id = match_id
        self._clock = clock or (lambda: datetime.now(UTC))
        self._state = state or _LoggerState(options=options, sinks=list(sinks), console=console)

    @property
    def failure_count(self) -> int:
        return self._state.failures

    @property
    def last_failure(self) -> str:
        return self._state.last_failure

    def child(
        self,
        *,
        module: str,
        session_id: str | None = None,
        match_id: str | None = None,
    ) -> "EventLogger":
        return EventLogger(
            self._state.sinks,
            self._state.options,
            module=module,
            console=self._state.console,
            clock=self._clock,
            session_id=self._session_id if session_id is None else session_id,
            match_id=self._match_id if match_id is None else match_id,
            state=self._state,
        )

    def emit(
        self,
        event_type: EventType,
        payload: Mapping[str, Any] | None = None,
        *,
        level: Level = Level.INFO,
        tick: int | None = None,
        session_state: SessionState | None = None,
        correlation_id: str | None = None,
    ) -> None:
        if _RANK[level] < _RANK[self._state.options.level]:
            return
        with self._state.lock:
            event = self._build(
                event_type,
                dict(payload or {}),
                level=level,
                tick=tick,
                session_state=session_state,
                correlation_id=correlation_id,
            )
            for sink in self._state.sinks:
                try:
                    sink.write(event)
                except Exception as exc:
                    self._note_failure(exc)

    def flush(self) -> None:
        with self._state.lock:
            for sink in self._state.sinks:
                try:
                    sink.flush()
                except Exception as exc:
                    self._note_failure(exc)

    def _build(
        self,
        event_type: EventType,
        payload: dict[str, Any],
        *,
        level: Level,
        tick: int | None,
        session_state: SessionState | None,
        correlation_id: str | None,
    ) -> Event:
        moment = self._clock()
        return Event(
            event_id=new_ulid(int(moment.timestamp() * 1000)),
            ts=moment.isoformat(),
            session_id=self._session_id,
            match_id=self._match_id,
            tick=tick,
            module=self._module,
            level=level,
            type=event_type,
            session_state=session_state,
            correlation_id=correlation_id,
            payload=self._prepare(payload, level=level),
        )

    def _prepare(self, payload: Mapping[str, Any], *, level: Level) -> dict[str, Any]:
        redacted = redact_mapping(payload, self._state.options.redact_keys)
        if level is not Level.DEBUG:
            return redacted
        match_key = self._match_id or ""
        count = self._state.debug_samples.get(match_key, 0)
        if count >= self._state.options.max_payload_samples_per_match:
            return {"_sample": "…"}
        self._state.debug_samples[match_key] = count + 1
        return mask_debug(redacted, self._state.options.payload_sample_allow)

    def _note_failure(self, exc: Exception) -> None:
        self._state.failures += 1
        self._state.last_failure = f"{type(exc).__name__}: {exc}"
        if self._state.failures != self._state.options.max_sink_failures:
            return
        notice = self._build(
            EventType.ERROR_RAISED,
            {"reason_code": "log_sink_failure", "count": self._state.failures},
            level=Level.WARN,
            tick=None,
            session_state=None,
            correlation_id=None,
        )
        try:
            self._state.console.write(notice)
        except Exception as console_exc:
            self._state.failures += 1
            self._state.last_failure = f"{type(console_exc).__name__}: {console_exc}"

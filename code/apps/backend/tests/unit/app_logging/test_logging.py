"""Event logger, sinks, redaction, health summary, and crash records."""

import json
import threading
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path

import pytest

from tft_automation.app_logging.crash.handler import CrashHandler
from tft_automation.app_logging.health.reporter import HealthReporter
from tft_automation.app_logging.logger import EventLogger
from tft_automation.app_logging.options import LoggerOptions
from tft_automation.app_logging.redact import mask_debug, redact_mapping
from tft_automation.app_logging.sinks import ConsoleSink, InMemorySink, JsonlFileSink
from tft_automation.app_logging.ulid import new_ulid
from tft_automation.shared.enums import Level, SessionState
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.event import Event

pytestmark = pytest.mark.unit


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


class _Boom:
    def __init__(self, *, fail_flush: bool = False) -> None:
        self.fail_flush = fail_flush
        self.writes = 0

    def write(self, event: Event) -> None:
        self.writes += 1
        raise RuntimeError("disk")

    def flush(self) -> None:
        if self.fail_flush:
            raise RuntimeError("flush")


def _options(**updates: object) -> LoggerOptions:
    payload: dict[str, object] = {
        "level": Level.DEBUG,
        "redact_keys": frozenset({"player_name"}),
        "payload_sample_allow": frozenset({"tick", "phase", "reason_code"}),
        "max_payload_samples_per_match": 2,
        "max_sink_failures": 2,
    }
    payload.update(updates)
    return LoggerOptions(**payload)  # type: ignore[arg-type]


def _logger(sinks: list[object], **updates: object) -> tuple[EventLogger, InMemorySink, _Clock]:
    memory = InMemorySink()
    clock = _Clock()
    logger = EventLogger(
        [*sinks, memory],  # type: ignore[list-item]
        _options(**updates),
        module="test",
        console=memory,
        clock=clock,
        session_id="s",
        match_id="m",
    )
    return logger, memory, clock


def test_redact_nested_and_mask_debug() -> None:
    payload = {
        "player_name": "A",
        "tick": 1,
        "nested": {"player_name": "B", "items": [{"player_name": "C"}]},
    }
    redacted = redact_mapping(payload, frozenset({"player_name"}))
    assert redacted["player_name"] == "[REDACTED]"
    assert redacted["nested"]["player_name"] == "[REDACTED]"
    masked = mask_debug(redacted, frozenset({"tick", "nested"}))
    assert masked["player_name"] == "[REDACTED]"
    assert masked["tick"] == 1
    assert masked["nested"]["items"] == "…"


def test_level_filter_redact_and_sample_cap() -> None:
    logger, memory, _clock = _logger([])
    logger.emit(EventType.HEALTH_SUMMARY, {"queue": 1, "player_name": "A"}, level=Level.INFO)
    info = memory.snapshot()[0]
    assert info.payload["queue"] == 1
    assert info.payload["player_name"] == "[REDACTED]"
    logger.emit(EventType.RECOGNITION_RESULT, {"tick": 1, "board": "secret"}, level=Level.DEBUG)
    debug = memory.snapshot()[1]
    assert debug.payload["tick"] == 1
    assert debug.payload["board"] == "…"
    child = logger.child(module="child")
    child.emit(EventType.RECOGNITION_RESULT, {"phase": "PLANNING"}, level=Level.DEBUG)
    child.emit(EventType.RECOGNITION_RESULT, {"phase": "COMBAT"}, level=Level.DEBUG)
    capped = memory.snapshot()[-1]
    assert capped.payload == {"_sample": "…"}
    quiet, quiet_memory, _clock = _logger([], level=Level.WARN)
    quiet.emit(EventType.CONFIG_LOADED, level=Level.INFO)
    assert quiet_memory.snapshot() == ()


def test_sink_failures_do_not_escape() -> None:
    boom = _Boom()
    logger, memory, _clock = _logger([boom])
    logger.emit(EventType.CONFIG_LOADED, {"reason_code": "ok"})
    logger.emit(EventType.CONFIG_LOADED, {"reason_code": "ok"})
    assert logger.failure_count == 2
    assert "disk" in logger.last_failure
    notices = [event for event in memory.snapshot() if event.type is EventType.ERROR_RAISED]
    assert notices[0].payload["reason_code"] == "log_sink_failure"
    logger.flush()
    boom_flush = _Boom(fail_flush=True)
    flushing, _memory, _clock = _logger([boom_flush])
    flushing.flush()
    assert flushing.failure_count == 1


def test_console_failure_is_counted() -> None:
    class _DeadConsole:
        def write(self, event: Event) -> None:
            raise RuntimeError("console")

        def flush(self) -> None:
            return None

    memory = InMemorySink()
    logger = EventLogger(
        [_Boom()],
        _options(max_sink_failures=1),
        module="test",
        console=_DeadConsole(),
        clock=_Clock(),
    )
    logger.emit(EventType.CONFIG_LOADED)
    assert logger.failure_count == 2
    assert memory.snapshot() == ()


def test_threads_emit() -> None:
    logger, memory, _clock = _logger([])
    threads = [
        threading.Thread(target=lambda: logger.emit(EventType.STOP_REQUESTED)) for _ in range(8)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(memory.snapshot()) == 8


def test_jsonl_rotates_and_trims(tmp_path: Path) -> None:
    path = tmp_path / "logs" / "events.jsonl"
    sink = JsonlFileSink(path, rotation_bytes=80, max_files=3, cap_bytes=10_000_000)
    logger, _memory, clock = _logger([sink])
    for _ in range(4):
        clock.now += timedelta(seconds=1)
        logger.emit(EventType.CONFIG_LOADED, {"reason_code": "x" * 40})
    assert path.exists()
    assert path.with_name("events.jsonl.1").exists()
    sink.flush()
    single = tmp_path / "one.jsonl"
    lone = EventLogger(
        [JsonlFileSink(single, rotation_bytes=40, max_files=1, cap_bytes=10_000_000)],
        _options(),
        module="t",
        console=InMemorySink(),
        clock=clock,
    )
    lone.emit(EventType.CONFIG_LOADED, {"reason_code": "a" * 30})
    lone.emit(EventType.CONFIG_LOADED, {"reason_code": "b" * 30})
    assert single.exists()
    capped = tmp_path / "cap.jsonl"
    capped_sink = JsonlFileSink(capped, rotation_bytes=10_000_000, max_files=2, cap_bytes=50)
    cap_logger = EventLogger(
        [capped_sink], _options(), module="t", console=InMemorySink(), clock=clock
    )
    cap_logger.emit(EventType.CONFIG_LOADED, {"reason_code": "c" * 80})
    assert capped.stat().st_size <= 50
    with pytest.raises(ValueError):
        JsonlFileSink(path, rotation_bytes=0, max_files=1, cap_bytes=1)
    stream = StringIO()
    console = ConsoleSink(stream)
    logger, _memory, _clock = _logger([console])
    logger.emit(EventType.CONFIG_LOADED, level=Level.INFO, tick=1, session_state=SessionState.IDLE)
    console.flush()
    assert "CONFIG_LOADED" in stream.getvalue()


def test_health_and_crash(tmp_path: Path) -> None:
    logger, memory, clock = _logger([])
    reporter = HealthReporter(logger, interval_seconds=10, clock=clock)
    reporter.register("capture", lambda: {"open": True, "player_name": "A"})
    assert reporter.maybe_emit() is True
    assert reporter.maybe_emit() is False
    clock.now += timedelta(seconds=10)
    assert reporter.maybe_emit() is True
    summary = [event for event in memory.snapshot() if event.type is EventType.HEALTH_SUMMARY][-1]
    assert summary.payload["capture"]["open"] is True
    assert summary.payload["capture"]["player_name"] == "[REDACTED]"
    with pytest.raises(ValueError):
        HealthReporter(logger, interval_seconds=0)
    handler = CrashHandler(tmp_path, redact_keys=frozenset({"player_name"}))
    path = handler.record(
        RuntimeError("boom"), ram_available_mb=128, context={"player_name": "A", "tick": 1}
    )
    body = json.loads(path.read_text(encoding="utf-8"))
    assert body["context"]["player_name"] == "[REDACTED]"
    assert body["ram_available_mb"] == 128
    handler.hook()(RuntimeError, RuntimeError("hooked"), None)
    assert any(item.suffix == ".json" for item in tmp_path.iterdir())


def test_ulid_shape() -> None:
    first = new_ulid(0)
    second = new_ulid(1)
    assert len(first) == 26
    assert len(second) == 26
    assert first != second
    assert set(first) <= set("0123456789ABCDEFGHJKMNPQRSTVWXYZ")
    with pytest.raises(ValueError):
        new_ulid(-1)
    with pytest.raises(ValueError):
        new_ulid(2**48)

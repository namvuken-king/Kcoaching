"""Structured event logging. Callers do not print."""

from tft_automation.app_logging.logger import EventLogger, EventSink
from tft_automation.app_logging.options import LoggerOptions
from tft_automation.app_logging.sinks import ConsoleSink, InMemorySink, JsonlFileSink

__all__ = [
    "ConsoleSink",
    "EventLogger",
    "EventSink",
    "InMemorySink",
    "JsonlFileSink",
    "LoggerOptions",
]

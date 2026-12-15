"""Log sinks. A failing sink must not escape the logger."""

from tft_automation.app_logging.sinks.console import ConsoleSink
from tft_automation.app_logging.sinks.jsonl import JsonlFileSink
from tft_automation.app_logging.sinks.memory import InMemorySink

__all__ = ["ConsoleSink", "InMemorySink", "JsonlFileSink"]

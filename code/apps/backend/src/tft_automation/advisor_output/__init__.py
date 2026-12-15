"""Advisor sinks. They publish message_key plus params and never touch the game."""

from tft_automation.advisor_output.sinks import (
    LogAdvisorOutput,
    NullAdvisorOutput,
    RecordingAdvisorOutput,
)

__all__ = ["LogAdvisorOutput", "NullAdvisorOutput", "RecordingAdvisorOutput"]

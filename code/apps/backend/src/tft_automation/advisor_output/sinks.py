"""Log, null, and recording sinks for AdvisorOutput."""

from tft_automation.app_logging.logger import EventLogger
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.actions import Suggestion


class NullAdvisorOutput:
    """Drops suggestions. EXECUTE mode uses this because nothing is published."""

    def publish(self, suggestion: Suggestion) -> None:
        del suggestion


class LogAdvisorOutput:
    """Writes SUGGESTION_PUBLISHED. Display text stays a message_key."""

    def __init__(self, log: EventLogger) -> None:
        self._log = log.child(module="advisor_output")

    def publish(self, suggestion: Suggestion) -> None:
        self._log.emit(
            EventType.SUGGESTION_PUBLISHED,
            {
                "suggestion_id": suggestion.suggestion_id,
                "message_key": suggestion.message_key,
                "feature": suggestion.feature.value,
            },
        )

    def suggestion_clear(self) -> None:
        self._log.emit(EventType.SUGGESTION_PUBLISHED, {"message_key": "suggest.clear"})


class RecordingAdvisorOutput:
    """Test double. ``publish`` appends; ``suggestion_clear`` counts spectating clears."""

    def __init__(self) -> None:
        self.published: list[Suggestion] = []
        self.cleared = 0

    def publish(self, suggestion: Suggestion) -> None:
        self.published.append(suggestion)

    def suggestion_clear(self) -> None:
        self.cleared += 1

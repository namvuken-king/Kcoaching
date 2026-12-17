"""Replay dataset exhaustion -> COMPLETED / CLIP_END (DATA_FLOW section 2.3-2.4)."""

from tft_automation.session_manager.fields import LoopFields
from tft_automation.session_manager.transitions import DATASET_EXHAUSTED
from tft_automation.shared.enums import MatchEndReason, SessionEndReason, SmEvent
from tft_automation.shared.event_types import EventType


class DatasetEndOps(LoopFields):
    """Shared by StepOps when ReplayAdapter.dataset_exhausted is set."""

    def _dataset_exhausted(self) -> bool:
        return bool(getattr(self._source, "dataset_exhausted", False))

    def _end_on_dataset(self) -> bool:
        """Controlled COMPLETED when the replay clip ends outside RECORDING."""
        if not self._dataset_exhausted():
            return False
        self._end_reason = SessionEndReason.COMPLETED
        self._emit(
            EventType.MATCH_ENDED,
            {
                "reason": "dataset_exhausted",
                "session_end_reason": SessionEndReason.COMPLETED.value,
                "match_end_reason": MatchEndReason.CLIP_END.value,
            },
        )
        self._dispatch(SmEvent.MATCH_ENDED, {DATASET_EXHAUSTED: True})
        return True

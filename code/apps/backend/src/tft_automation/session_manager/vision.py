"""Turn an observation into a GameState. Frames go through the injected recognizer."""

from typing import Protocol

from tft_automation.shared.contracts.observation import Frame, ScanPlan
from tft_automation.shared.contracts.protocols import GameSource
from tft_automation.shared.enums import ErrorClass, ErrorCode, Phase
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.game_state import GameState


class _Recognized(Protocol):
    @property
    def state(self) -> GameState: ...


class _Recognizer(Protocol):
    def recognize(
        self,
        frame: Frame,
        prev: GameState | None,
        plan: ScanPlan | None,
    ) -> _Recognized: ...


class _Scheduler(Protocol):
    def plan(self, phase: Phase, stage_label: str | None) -> ScanPlan: ...


def build_plan(
    scheduler: _Scheduler | None,
    phase: Phase,
    stage_label: str | None,
) -> ScanPlan | None:
    if scheduler is None:
        return None
    return scheduler.plan(phase, stage_label)


def read_state(
    source: GameSource,
    plan: ScanPlan | None,
    recognizer: _Recognizer | None,
    prev: GameState | None,
) -> GameState:
    """Use a state observation as-is. A frame needs a recognizer (F-22 path)."""
    observed = source.observe(plan)
    if observed.kind == "state":
        return observed.state
    if recognizer is None:
        raise TftError(
            ErrorCode.NO_VALID_STATE,
            ErrorClass.RECOVERABLE,
            {"kind": observed.kind, "reason": "missing_recognizer"},
            message="frame observation requires a recognizer",
        )
    return recognizer.recognize(observed.frame, prev, plan).state

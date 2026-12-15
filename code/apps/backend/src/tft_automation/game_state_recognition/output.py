"""Recognition result types. Thresholds stay in config (RV-06)."""

from typing import Any

from pydantic import Field

from tft_automation.shared.models.base import ApiModel
from tft_automation.shared.models.game_state import GameState


class FrameStats(ApiModel):
    latency_ms: float = Field(ge=0)
    skipped: bool
    profile: str
    weak_fields: tuple[str, ...] = ()


class RecognitionWarning(ApiModel):
    code: str
    detail: dict[str, Any] = Field(default_factory=dict)


class RecognitionOutput(ApiModel):
    state: GameState
    stats: FrameStats
    warnings: tuple[RecognitionWarning, ...] = ()

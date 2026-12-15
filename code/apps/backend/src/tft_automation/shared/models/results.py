"""MatchResult, round timeline, and recognition stats (DATA_FLOW §2.3)."""

from typing import Any, Literal

from pydantic import Field

from tft_automation.shared.constants import SCHEMA_VERSION
from tft_automation.shared.enums import ActionType, MatchEndReason, MilestoneKind, Mode
from tft_automation.shared.models.base import ApiModel


class RoundMilestone(ApiModel):
    stage: str = Field(min_length=1)
    kind: MilestoneKind
    detail: dict[str, Any] = Field(default_factory=dict)
    tick: int = Field(ge=0)
    ts: str = Field(min_length=1)
    derived: bool = False


class RecognitionStats(ApiModel):
    frames: int = Field(ge=0)
    low_conf_frames: int = Field(ge=0)
    weak_field_rate: dict[str, float] = Field(default_factory=dict)
    field_accuracy: dict[str, float] | None = None
    latency_ms_p50: float = Field(ge=0)
    latency_ms_p95: float = Field(ge=0)
    perf_profile_switches: int = Field(ge=0)
    inference_restarts: int = Field(ge=0)


class MatchResult(ApiModel):
    schema_version: Literal[2] = SCHEMA_VERSION
    match_id: str = Field(min_length=1)
    session_id: str = Field(min_length=1)
    index: int = Field(ge=1)
    mode: Mode
    seed: int | None = None
    clip_id: str | None = None
    started_at: str = Field(min_length=1)
    ended_at: str = Field(min_length=1)
    duration_s: float = Field(ge=0)
    status: str = Field(pattern="^(COMPLETE|INCOMPLETE)$")
    match_end_reason: MatchEndReason
    placement: int | None = Field(default=None, ge=1, le=8)
    hp_final: int | None = Field(default=None, ge=0)
    final_stage: str | None = None
    actions: dict[ActionType, int] = Field(default_factory=dict)
    rejected_intents: int = Field(default=0, ge=0)
    errors_count: int = Field(default=0, ge=0)
    recoveries_count: int = Field(default=0, ge=0)
    augments_chosen: tuple[str, ...] = ()
    gold_spent: int | None = Field(default=None, ge=0)
    timeline: tuple[RoundMilestone, ...] = ()
    recognition: RecognitionStats | None = None

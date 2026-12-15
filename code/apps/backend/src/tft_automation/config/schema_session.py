"""Session, safety, and action sections of the app config."""

import re
from typing import Literal

from pydantic import Field, field_validator

from tft_automation.shared.enums import Level, Mode, PolicyProfile
from tft_automation.shared.models.base import ApiModel

_HOTKEY_SHAPE = re.compile(r"^(?:(?:ctrl|alt|shift|win)\+){0,3}[a-z0-9]+$", re.IGNORECASE)


class AdapterConfig(ApiModel):
    type: Mode


class PolicyConfig(ApiModel):
    profile: PolicyProfile
    riot_approval_ref: str | None
    overwolf_approval_ref: str | None


class SessionConfig(ApiModel):
    max_matches_per_session: int
    seed_start: int = Field(ge=0)
    seeds: tuple[int, ...] | None
    inter_match_delay_ms: int = Field(ge=0)


class ScenarioConfig(ApiModel):
    path: str = Field(min_length=1)
    surrender_at_stage: str | None
    strict_catalog_refs: bool


class TimeoutConfig(ApiModel):
    queue_seconds: int = Field(gt=0)
    load_seconds: int = Field(gt=0)


class MonitoringConfig(ApiModel):
    stale_state_seconds: int = Field(gt=0)
    game_over_confirm_ticks: int = Field(ge=1)


class RecoveryConfig(ApiModel):
    max_attempts: int = Field(ge=0)
    transient_retries: int = Field(ge=0)
    backoff_ms: int = Field(ge=0)
    max_total_seconds: int = Field(ge=0)


class ActionConfig(ApiModel):
    max_intents_per_tick: int = Field(ge=1)
    min_interval_ms: int = Field(ge=0)
    max_consecutive_rejections: int = Field(ge=1)
    intent_ttl_ticks: int = Field(ge=1)
    conflict_resolution: Literal["priority", "first_wins"]


class SafetyConfig(ApiModel):
    emergency_stop_hotkey: str | None
    stop_latency_budget_ms: int
    live_read_only: bool
    enforce_import_scan: bool
    input_denylist_file: str = Field(min_length=1)
    riot_policy_acknowledged: bool

    @field_validator("emergency_stop_hotkey")
    @classmethod
    def _hotkey_syntax(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if cleaned == "":
            return None
        if _HOTKEY_SHAPE.fullmatch(cleaned) is None:
            raise ValueError("emergency_stop_hotkey must be a modifier chord")
        return cleaned


class DashboardConfig(ApiModel):
    push_interval_ms: int = Field(ge=50)
    min_event_level: Level

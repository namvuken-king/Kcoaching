"""SessionRecord. ADVISE_LIMIT ends the session when the advised-match count is reached (v2.1)."""

from typing import Literal

from pydantic import Field, model_validator

from tft_automation.shared.constants import SCHEMA_VERSION
from tft_automation.shared.enums import (
    AdvisorFeature,
    EnvironmentName,
    ErrorCode,
    Mode,
    PolicyProfile,
    SessionEndReason,
    SessionState,
)
from tft_automation.shared.models.base import ApiModel


class StopInfo(ApiModel):
    source: str = Field(min_length=1)
    reason: str
    at: str = Field(min_length=1)


class ErrorInfo(ApiModel):
    code: ErrorCode
    message: str


class SessionRecord(ApiModel):
    """Live keeps ``max_matches`` null (RV-04). ``advise_limit`` is the only live cap.

    When match N of ``live.max_matches_advised`` is recorded, the session ends at once
    with ``session_end_reason=ADVISE_LIMIT``. That behavior is stored here; the session
    manager applies it in a later phase.
    """

    schema_version: Literal[2] = SCHEMA_VERSION
    session_id: str = Field(min_length=1)
    environment: EnvironmentName
    adapter_type: Mode
    policy_profile: PolicyProfile
    enabled_features: tuple[AdvisorFeature, ...] = ()
    config_hash: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    tft_set: str = Field(min_length=1)
    max_matches: int | None = Field(default=None, ge=1)
    advise_limit: int | None = Field(default=None, ge=1)
    advised_matches: int = Field(ge=0)
    surrender_at_stage: str | None = None
    started_at: str = Field(min_length=1)
    ended_at: str | None = None
    state: SessionState
    session_end_reason: SessionEndReason | None = None
    matches_done: int = Field(ge=0)
    match_ids: tuple[str, ...] = ()
    stop_info: StopInfo | None = None
    error_info: ErrorInfo | None = None

    @model_validator(mode="after")
    def _advise_limit_is_explicit(self) -> "SessionRecord":
        if self.session_end_reason is SessionEndReason.ADVISE_LIMIT and self.advise_limit is None:
            raise ValueError("ADVISE_LIMIT requires advise_limit")
        if self.adapter_type is Mode.LIVE_ADVISOR and self.max_matches is not None:
            raise ValueError("live sessions keep max_matches null")
        return self

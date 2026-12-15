"""Live capture and window locator settings."""

import re
from typing import Literal

from pydantic import Field, field_validator

from tft_automation.shared.models.base import ApiModel

_RESOLUTION = re.compile(r"^[1-9][0-9]*x[1-9][0-9]*$")


class GepConfig(ApiModel):
    ingest_ws_path: str = Field(min_length=1)
    stale_seconds: int = Field(gt=0)


class LiveConfig(ApiModel):
    max_matches_advised: int | None = Field(ge=1)
    state_source: Literal["vision", "gep", "hybrid"]
    gep: GepConfig


class CaptureConfig(ApiModel):
    backend: Literal["mss"]
    target: Literal["window", "monitor"]
    dpi_aware: bool
    mode: Literal["region", "full_frame"]
    window_title_pattern: str = Field(min_length=1)
    queue_size: int = Field(ge=1)
    resolution: str
    language: str = Field(min_length=1)
    reopen_backoff_ms: int = Field(ge=0)
    reopen_log_every: int = Field(ge=1)

    @field_validator("window_title_pattern")
    @classmethod
    def _compiles(cls, value: str) -> str:
        try:
            re.compile(value)
        except re.error as exc:
            raise ValueError("window_title_pattern must be a valid regular expression") from exc
        return value

    @field_validator("resolution")
    @classmethod
    def _resolution(cls, value: str) -> str:
        if _RESOLUTION.fullmatch(value) is None:
            raise ValueError("resolution must look like 1920x1080")
        return value


class WindowLocatorConfig(ApiModel):
    poll_ms: int = Field(ge=200)
    require_borderless: bool

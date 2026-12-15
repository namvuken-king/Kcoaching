"""Logging, reporting, privacy, clip recorder, and the separated game.cfg tool."""

from typing import Literal

from pydantic import Field, model_validator

from tft_automation.shared.enums import Level
from tft_automation.shared.models.base import ApiModel


class LoggingConfig(ApiModel):
    level: Level
    dir: str = Field(min_length=1)
    rotation_mb: int = Field(ge=1)
    max_files: int = Field(ge=1)
    main_log_cap_mb: int = Field(ge=1)
    console: bool
    redact_keys: tuple[str, ...]
    max_sink_failures: int = Field(ge=1)
    health_summary_seconds: int = Field(ge=5)
    payload_sample_allow: tuple[str, ...]
    max_payload_samples_per_match: int = Field(ge=0)
    crash_log: bool

    @model_validator(mode="after")
    def _cap_covers_rotation(self) -> "LoggingConfig":
        if self.main_log_cap_mb < self.rotation_mb:
            raise ValueError("main_log_cap_mb must be >= rotation_mb")
        return self


class ReportingConfig(ApiModel):
    formats: tuple[Literal["json", "md", "html"], ...]
    output_dir: str = Field(min_length=1)
    results_dir: str = Field(min_length=1)


class StorageConfig(ApiModel):
    write_retries: int = Field(ge=0)


class PrivacyConfig(ApiModel):
    store_frames: bool
    mask_player_names: bool
    retention_days: int = Field(ge=0)
    recordings_dir: str = Field(min_length=1)


class GameConfigToolConfig(ApiModel):
    enabled: bool
    game_dir: str | None
    config_file: str = Field(min_length=1)
    allowed_keys: tuple[str, ...]
    target_window_mode: Literal["borderless"]
    process_names: tuple[str, ...]
    backup_dir: str = Field(min_length=1)
    require_confirmation: bool


class ClipRecorderConfig(ApiModel):
    enabled: bool
    format: Literal["png_sequence", "mp4"]
    max_clip_minutes: int = Field(gt=0)
    max_disk_mb: int = Field(gt=0)


class DataCatalogConfig(ApiModel):
    """TODO(OQ-06): tft_set is required outside the test environment (V-14)."""

    tft_set: str | None
    source: Literal["local", "community_dragon", "data_dragon"]
    cache_dir: str = Field(min_length=1)
    version: str = Field(min_length=1)
    alias_file: str = Field(min_length=1)
    fail_on_unknown_key: bool

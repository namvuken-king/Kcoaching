"""Recognition, replay, and quality gates. Thresholds come from YAML (RV-06)."""

import re
from typing import Literal

from pydantic import Field, field_validator

from tft_automation.shared.models.base import ApiModel

_RESOLUTION = r"^[1-9][0-9]*x[1-9][0-9]*$"


class ScanConfig(ApiModel):
    core_cards_ms: int
    item_tray_ms: int
    confirm_ms: int
    relax_ms: int
    use_frame_signature: bool
    thumbnail_cache: bool


class PerfConfig(ApiModel):
    auto_low_profile: bool
    auto_low_median_ms: int = Field(gt=0)
    auto_low_samples: int = Field(ge=1)
    idle_release_seconds: int = Field(ge=0)


class InferenceConfig(ApiModel):
    engine: Literal["onnxruntime"]
    device: Literal["cpu", "gpu"]
    cpu_fallback: bool
    timeout_ms: int = Field(gt=0)
    watchdog_ms: int = Field(gt=0)
    max_restarts: int = Field(ge=0)


class AnchorConfig(ApiModel):
    learn: bool
    store_dir: str = Field(min_length=1)


class RecognitionConfig(ApiModel):
    layout_profile: str = Field(min_length=1)
    layout_normalized_size: str
    ocr_engine: Literal["easyocr", "paddleocr", "tesseract"]
    templates_dir: str = Field(min_length=1)
    models_dir: str = Field(min_length=1)
    min_field_confidence: float = Field(ge=0, le=1)
    min_margin: float = Field(ge=0, le=1)
    name_match_threshold: float = Field(ge=0, le=1)
    confirm_frames: int = Field(ge=1)
    confirm_frames_core: int = Field(ge=1)
    max_low_conf_frames: int = Field(ge=1)
    allow_derived_stage: bool
    no_valid_state_seconds: int = Field(gt=0)
    scan: ScanConfig
    perf: PerfConfig
    inference: InferenceConfig
    anchor: AnchorConfig

    @field_validator("layout_normalized_size")
    @classmethod
    def _size(cls, value: str) -> str:
        if re.fullmatch(_RESOLUTION, value) is None:
            raise ValueError("layout_normalized_size must look like 1920x1080")
        return value


class ReplayConfig(ApiModel):
    dataset_dir: str = Field(min_length=1)
    speed: float = Field(gt=0)
    require_labels: bool
    playback: Literal["frames", "labeled_state"]


class AccuracyConfig(ApiModel):
    stage_round: float = Field(ge=0, le=1)
    gold_hp_level: float = Field(ge=0, le=1)
    shop_champion: float = Field(ge=0, le=1)
    augment_name: float = Field(ge=0, le=1)
    board_position: float = Field(ge=0, le=1)
    item: float = Field(ge=0, le=1)
    phase: float = Field(ge=0, le=1)
    max_weak_rate: float = Field(ge=0, le=1)


class QualityConfig(ApiModel):
    """TODO(OQ-08): these NFR targets are config defaults, not code constants."""

    coverage_overall: float = Field(ge=0, le=1)
    coverage_core: float = Field(ge=0, le=1)
    max_file_lines: int = Field(ge=1)
    sim_tick_p95_ms: int = Field(gt=0)
    decision_p95_ms: int = Field(gt=0)
    live_latency_p95_ms: int = Field(gt=0)
    live_cpu_core_pct: float = Field(ge=0, le=100)
    soak_completion_rate: float = Field(ge=0, le=1)
    worker_restart_seconds: int = Field(gt=0)
    calibration_error_max: float = Field(ge=0, le=1)
    no_guess_min: float = Field(ge=0, le=1)
    accuracy: AccuracyConfig

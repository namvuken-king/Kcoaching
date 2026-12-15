"""Advisor features, overlay, and API bind settings."""

from typing import Literal

from pydantic import Field

from tft_automation.shared.models.base import ApiModel

AdvisorTarget = Literal["log", "dashboard", "overlay"]


class AdvisorFeatures(ApiModel):
    static_reference: bool
    post_game_report: bool
    augment_hint: bool
    shop_marks: bool
    item_craft: bool
    board_hint: bool
    economy_hint: bool
    carousel: bool
    item_select: bool
    milestone_notice: bool


class AdvisorConfig(ApiModel):
    targets: tuple[AdvisorTarget, ...]
    suggestion_ttl_ms: int = Field(ge=500)
    max_visible: int = Field(ge=1, le=8)
    features: AdvisorFeatures


class OverlayConfig(ApiModel):
    enabled: bool
    backend: Literal["window", "overwolf"]
    click_through: bool
    exclude_from_capture: bool
    anchor_scale: Literal["height_1080"]
    hide_when_covering_selection: bool
    context_isolation: bool
    node_integration: bool


class ApiConfig(ApiModel):
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    allow_remote: bool
    allowed_origins: tuple[str, ...]

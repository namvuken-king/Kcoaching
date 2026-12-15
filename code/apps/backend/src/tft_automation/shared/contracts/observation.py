"""Observation, frame, scan plan, and client rect. Adapters exchange these types."""

from typing import Annotated, Literal

from pydantic import Field

from tft_automation.shared.enums import Phase
from tft_automation.shared.models.base import ApiModel
from tft_automation.shared.models.game_state import GameState


class ClientRect(ApiModel):
    x: int
    y: int
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class ClientInfo(ApiModel):
    rect: ClientRect
    dpi_scale: float = Field(gt=0)
    monitor: int = Field(ge=0)
    borderless: bool
    pid: int = Field(ge=0)


class ScanPlan(ApiModel):
    """Regions and cadence for one capture. Session Manager builds this from the scheduler."""

    phase: Phase
    regions: tuple[str, ...]
    detectors: tuple[str, ...]
    next_due_ms: int = Field(ge=0)
    client_rect: ClientInfo | None = None


class Frame(ApiModel):
    """Reference to a captured image. Pixel buffers stay outside the model."""

    frame_id: str = Field(min_length=1)
    ts: str = Field(min_length=1)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    data_ref: str | None = None


class StateObservation(ApiModel):
    kind: Literal["state"]
    state: GameState


class FrameObservation(ApiModel):
    kind: Literal["frame"]
    frame: Frame


Observation = Annotated[StateObservation | FrameObservation, Field(discriminator="kind")]

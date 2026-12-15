"""FieldReading carries evidence for one recognized value (DATA_FLOW §2.1)."""

from typing import Any

from pydantic import Field

from tft_automation.shared.enums import ReadingSource
from tft_automation.shared.models.base import ApiModel


class FieldReading(ApiModel):
    """Non-generic so JSON Schema can describe heterogeneous reading values."""

    value: Any = None
    confidence: float = Field(ge=0, le=1)
    second_best: Any = None
    margin: float | None = Field(default=None, ge=0, le=1)
    weak: bool
    derived: bool = False
    source: ReadingSource | None = None

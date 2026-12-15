"""Replay label rows. Field names follow the public state shape (R-08).

TODO(OQ-06): real frames are self-labeled. This model is the line format only.
"""

from pydantic import Field, model_validator

from tft_automation.shared.enums import Phase
from tft_automation.shared.models.base import ApiModel
from tft_automation.shared.stage import StagePoint


class LabeledState(ApiModel):
    """Ground truth for one frame. Absent values are null, not guesses."""

    phase: Phase
    stage: str | None = None
    gold: int | None = Field(default=None, ge=0)
    hp: int | None = Field(default=None, ge=0)
    level: int | None = Field(default=None, ge=1)
    shop: tuple[str | None, ...] = ()
    board: dict[str, str] = Field(default_factory=dict)
    bench: tuple[str | None, ...] = ()
    augments: tuple[str | None, ...] = ()
    carousel: tuple[str | None, ...] = ()
    item_choices: tuple[str | None, ...] = ()
    items: tuple[str, ...] = ()
    spectating: bool = False
    started_mid_match: bool = False
    player_name: str | None = None

    @model_validator(mode="after")
    def _stage_label(self) -> "LabeledState":
        if self.stage is not None:
            StagePoint.parse(self.stage)
        return self


class LabelRecord(ApiModel):
    """One ``labels.jsonl`` line: ``{frame_id, labeled_state, notes}``."""

    frame_id: str = Field(min_length=1)
    labeled_state: LabeledState
    notes: str = ""
    split: str = "test"


def parse_label_line(line: str) -> LabelRecord:
    """Parse one JSON object. Callers own the file IO."""
    return LabelRecord.model_validate_json(line)


def redact_player_name(record: LabelRecord) -> LabelRecord:
    """Replace a stored player name. Notes are left unchanged."""
    name = record.labeled_state.player_name
    if name is None or name == "":
        return record
    hidden = record.labeled_state.model_copy(update={"player_name": "***"})
    return record.model_copy(update={"labeled_state": hidden})

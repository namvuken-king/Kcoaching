"""Stage fallback from level, plus spectating and mid-match flags (R-06)."""

from tft_automation.shared.enums import ReadingSource
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.readings import FieldReading
from tft_automation.shared.stage import StagePoint


def infer_stage(
    readings: dict[str, FieldReading],
    table: dict[str, str],
    *,
    allow_derived: bool,
    prev: GameState | None,
) -> tuple[dict[str, FieldReading], tuple[str, ...], bool, bool]:
    """Fill a missing stage from level when the layout table and the flag allow it."""
    updated = dict(readings)
    derived: list[str] = []
    stage = updated.get("stage")
    level = updated.get("level")
    stage_missing = stage is None or stage.weak or stage.value is None
    if stage_missing and allow_derived and level is not None and not level.weak:
        label = table.get(str(level.value))
        if label is not None:
            StagePoint.parse(label)
            updated["stage"] = FieldReading(
                value=label,
                confidence=1.0,
                second_best=None,
                margin=1.0,
                weak=False,
                derived=True,
                source=ReadingSource.DERIVED,
            )
            derived.append("stage")
    spectating = _flag_on(updated.get("spectating"))
    started = _started(updated.get("stage"), prev)
    return updated, tuple(derived), spectating, started


def _flag_on(reading: FieldReading | None) -> bool:
    return reading is not None and not reading.weak and reading.value == "flag_on"


def _started(stage: FieldReading | None, prev: GameState | None) -> bool:
    if prev is not None:
        return prev.started_mid_match
    if stage is None or stage.weak or not isinstance(stage.value, str):
        return False
    point = StagePoint.parse(stage.value)
    return point != StagePoint(1, 1)

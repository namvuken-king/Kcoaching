"""Confirm a value for N frames. Weak and null readings are never promoted (R-05)."""

from tft_automation.shared.enums import ReadingSource
from tft_automation.shared.models.readings import FieldReading


class StateSmoother:
    """The first strong value is published. A later change waits for N agreements."""

    def __init__(self, confirm_frames: int, confirm_frames_core: int) -> None:
        self._confirm = confirm_frames
        self._confirm_core = confirm_frames_core
        self._confirmed: dict[str, object] = {}
        self._pending: dict[str, tuple[object, int]] = {}

    def reset(self) -> None:
        self._confirmed.clear()
        self._pending.clear()

    def apply(self, readings: dict[str, FieldReading]) -> dict[str, FieldReading]:
        output: dict[str, FieldReading] = {}
        for key, reading in readings.items():
            need = self._confirm_core if key.startswith("augment") else self._confirm
            output[key] = self._one(key, reading, need)
        return output

    def _one(self, key: str, reading: FieldReading, need: int) -> FieldReading:
        if reading.weak or reading.value is None:
            self._pending.pop(key, None)
            held = self._confirmed.get(key)
            if held is None:
                return reading
            return _hold(reading, held)
        if key not in self._confirmed:
            self._confirmed[key] = reading.value
            self._pending.pop(key, None)
            return reading
        if reading.value == self._confirmed[key]:
            self._pending.pop(key, None)
            return reading
        pending, count = self._pending.get(key, (reading.value, 0))
        count = count + 1 if pending == reading.value else 1
        pending = reading.value
        if count >= need:
            self._confirmed[key] = pending
            self._pending.pop(key, None)
            return reading
        self._pending[key] = (pending, count)
        return _hold(reading, self._confirmed[key])


def _hold(reading: FieldReading, value: object) -> FieldReading:
    source = reading.source if reading.source is not None else ReadingSource.VISION
    return FieldReading(
        value=value,
        confidence=reading.confidence,
        second_best=reading.value,
        margin=reading.margin,
        weak=False,
        derived=reading.derived,
        source=source,
    )

"""Virtual match clock. Wall sleep is injected and stays off in tests and the demo."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

# Fixed origin so timestamps do not depend on the wall clock. Tests ignore them anyway.
_EPOCH = datetime(2026, 1, 1, tzinfo=UTC)


class Clock:
    """Realtime sleeps one tick; accelerated divides that interval by ``speed_multiplier``."""

    def __init__(
        self,
        *,
        tick_rate_hz: int,
        clock_mode: str,
        speed_multiplier: float,
        sleeper: Callable[[float], None] | None,
    ) -> None:
        self.tick_rate_hz = tick_rate_hz
        self.clock_mode = clock_mode
        self.speed_multiplier = speed_multiplier
        self._sleeper = sleeper
        self.tick = 0

    def advance(self) -> None:
        self.tick += 1
        if self._sleeper is None:
            return
        interval = 1.0 / self.tick_rate_hz
        if self.clock_mode == "accelerated":
            interval = interval / self.speed_multiplier
        self._sleeper(interval)

    def iso_at(self, tick: int) -> str:
        moment = _EPOCH + timedelta(seconds=tick / self.tick_rate_hz)
        return moment.isoformat()

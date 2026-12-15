"""Per-match dependencies. Coefficients come from config and the catalog."""

from dataclasses import dataclass, field

from tft_automation.config.schema_simulator import CombatConfig
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.simulator.clock import Clock
from tft_automation.simulator.logutil import SimLog
from tft_automation.simulator.rng import Rng


@dataclass
class SignalQueue:
    """MATCH_FOUND / MATCH_LOADED / MATCH_ENDED, polled by the adapter."""

    _pending: list[str] = field(default_factory=list)

    def push(self, name: str) -> None:
        self._pending.append(name)

    def poll(self) -> tuple[str, ...]:
        found = tuple(self._pending)
        self._pending.clear()
        return found


@dataclass
class SimContext:
    catalog: LocalCatalog
    combat: CombatConfig
    tick_rate_hz: int
    queue_ticks: int
    load_ticks: int
    planning_ticks: int
    combat_ticks: int
    carousel_ticks: int
    augment_ticks: int
    item_ticks: int
    offer_count: int
    noise_pct: float
    surrender_at: str | None
    bot_count: int
    rng: Rng
    clock: Clock
    log: SimLog
    signals: SignalQueue

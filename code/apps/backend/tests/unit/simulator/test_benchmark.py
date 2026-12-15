"""B-01: simulator tick p95 stays within quality.sim_tick_p95_ms."""

import time

import pytest
from tests.support import CODE_ROOT, load

from tft_automation.data_catalog.loader import load_catalog
from tft_automation.shared.contracts.wiring import AdapterContext
from tft_automation.simulator.adapter import SimulatorAdapter

pytestmark = [pytest.mark.unit, pytest.mark.benchmark]

_SHORT = {
    "simulator.planning_seconds": 1,
    "simulator.combat_seconds": 1,
    "simulator.carousel_seconds": 1,
    "simulator.augment_select_seconds": 1,
    "simulator.queue_ticks": 0,
    "simulator.load_ticks": 0,
    "simulator.action_latency_ticks": 0,
    "simulator.fault_injection.enabled": False,
}


def test_tick_p95_meets_budget() -> None:
    loaded = load("test", _SHORT)
    catalog = load_catalog(loaded.config.data_catalog, CODE_ROOT)
    adapter = SimulatorAdapter(loaded.config, catalog)
    adapter.open(
        AdapterContext(session_id="ses_20260101000000_b01", config_hash=loaded.config_hash)
    )
    adapter.start_match(1)
    samples: list[float] = []
    for _ in range(80):
        started = time.perf_counter()
        adapter.tick()
        samples.append((time.perf_counter() - started) * 1000)
        if adapter.observe().state.phase.value == "GAME_OVER":
            break
    samples.sort()
    index = min(len(samples) - 1, int(len(samples) * 0.95))
    assert samples[index] <= loaded.config.quality.sim_tick_p95_ms

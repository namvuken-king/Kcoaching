"""E-02 realtime sanity: one shortened match, wall ≈ virtual ± tolerance from fixture."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
import yaml
from tests.support import CONFIG_DIR

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import SessionEndReason

pytestmark = [pytest.mark.e2e, pytest.mark.benchmark]

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "p4_e02_realtime.yaml"


def _params() -> dict[str, object]:
    return yaml.safe_load(_FIXTURE.read_text(encoding="utf-8"))


def test_e02_realtime_one_match_within_tolerance(tmp_path: Path) -> None:
    params = _params()
    sim = dict(params["simulator"])
    session = dict(params["session"])
    scenario = dict(params["scenario"])
    tolerance = float(params["tolerance_ratio"])
    seed = int(params["seed"])
    overrides: dict[str, object] = {
        "session.max_matches_per_session": session["max_matches_per_session"],
        "scenario.surrender_at_stage": scenario["surrender_at_stage"],
        "logging.dir": str(tmp_path / "logs"),
        "logging.console": False,
        "recovery.backoff_ms": 0,
    }
    for key, value in sim.items():
        if key == "fault_injection":
            overrides["simulator.fault_injection.enabled"] = value["enabled"]
            continue
        overrides[f"simulator.{key}"] = value

    sink = InMemorySink()
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=overrides,
        sinks=[sink],
    )
    assert ready.loaded.config.simulator.clock_mode == "realtime"
    # Real sleeper so wall time tracks the virtual clock.
    runtime = build_simulator_runtime(
        ready,
        results_dir=tmp_path / "results",
        sleeper=time.sleep,
    )
    started = time.perf_counter()
    record = runtime.manager.start(StartSessionRequest(seeds=(seed,)))
    wall_s = time.perf_counter() - started
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    _stored, matches = runtime.repository.load_session(record.session_id)
    assert len(matches) == 1
    virtual_s = float(matches[0].duration_s)
    assert virtual_s > 0
    ratio = abs(wall_s - virtual_s) / virtual_s
    assert ratio <= tolerance, f"wall={wall_s:.3f}s virtual={virtual_s:.3f}s ratio={ratio:.4f}"
    # Stash measured runtime on the temp path for the gate report.
    (tmp_path / "e02_timing.txt").write_text(
        f"wall_s={wall_s:.3f}\nvirtual_s={virtual_s:.3f}\nratio={ratio:.4f}\n",
        encoding="utf-8",
    )

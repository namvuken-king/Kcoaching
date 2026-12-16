"""E-05 soak: N seeds x max_matches_per_session all reach LIMIT_REACHED (NFR-06)."""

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

pytestmark = [pytest.mark.e2e, pytest.mark.soak]

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "p4_e05_soak.yaml"


def _params() -> dict[str, object]:
    return yaml.safe_load(_FIXTURE.read_text(encoding="utf-8"))


def test_e05_soak_all_sessions_limit_reached(tmp_path: Path) -> None:
    params = _params()
    sim = dict(params["simulator"])
    session = dict(params["session"])
    seed_count = int(params["seed_count"])
    seed_start = int(params["seed_start"])
    matches = int(session["max_matches_per_session"])
    min_ratio = float(params["completion_ratio_min"])

    overrides: dict[str, object] = {
        "session.max_matches_per_session": matches,
        "logging.console": False,
        "recovery.backoff_ms": 0,
        "simulator.fault_injection.enabled": False,
    }
    for key, value in sim.items():
        if key == "fault_injection":
            overrides["simulator.fault_injection.enabled"] = value["enabled"]
            continue
        overrides[f"simulator.{key}"] = value

    completed = 0
    started = time.perf_counter()
    for offset in range(seed_count):
        base = seed_start + offset
        seeds = tuple(base + step * 10_000 for step in range(matches))
        sink = InMemorySink()
        run_overrides = dict(overrides)
        run_overrides["logging.dir"] = str(tmp_path / "logs" / f"seed_{base}")
        ready = bootstrap_simulator(
            "test",
            config_dir=CONFIG_DIR,
            environ={},
            overrides=run_overrides,
            sinks=[sink],
        )
        runtime = build_simulator_runtime(
            ready,
            results_dir=tmp_path / "results" / f"seed_{base}",
            sleeper=None,
        )
        record = runtime.manager.start(StartSessionRequest(seeds=seeds))
        if (
            record.session_end_reason is SessionEndReason.LIMIT_REACHED
            and record.matches_done == matches
        ):
            completed += 1
        else:
            pytest.fail(
                f"seed={base} end={record.session_end_reason} matches={record.matches_done}"
            )
    elapsed = time.perf_counter() - started
    ratio = completed / seed_count
    assert ratio >= min_ratio
    assert completed == seed_count
    (tmp_path / "e05_timing.txt").write_text(
        f"sessions={seed_count}\nmatches_each={matches}\n"
        f"completed={completed}\nratio={ratio:.4f}\nelapsed_s={elapsed:.3f}\n",
        encoding="utf-8",
    )

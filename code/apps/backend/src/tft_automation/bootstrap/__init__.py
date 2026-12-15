"""Composition root. Simulator and replay branches can boot a guard or a session."""

from tft_automation.bootstrap.replay import (
    ReplayBoot,
    ReplayRuntime,
    bootstrap_replay,
    build_replay_runtime,
)
from tft_automation.bootstrap.runtime import SimulatorRuntime, build_simulator_runtime, open_api
from tft_automation.bootstrap.simulator import SimulatorBoot, bootstrap_simulator

__all__ = [
    "ReplayBoot",
    "ReplayRuntime",
    "SimulatorBoot",
    "SimulatorRuntime",
    "bootstrap_replay",
    "bootstrap_simulator",
    "build_replay_runtime",
    "build_simulator_runtime",
    "open_api",
]

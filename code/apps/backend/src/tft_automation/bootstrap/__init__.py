"""Composition root. P0 builds the simulator branch only."""

from tft_automation.bootstrap.simulator import SimulatorBoot, bootstrap_simulator

__all__ = ["SimulatorBoot", "bootstrap_simulator"]

"""Tick-driven TFT-like match. It does not drive a real game client."""

from tft_automation.simulator.adapter import SimulatorAdapter
from tft_automation.simulator.scripted import run_scripted_match

__all__ = ["SimulatorAdapter", "run_scripted_match"]

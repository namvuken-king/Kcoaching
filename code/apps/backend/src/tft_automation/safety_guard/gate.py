"""SafetyGate consulted by Action Controller before any execute or publish."""

from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.enums import ExecutionMode
from tft_automation.shared.models.actions import ActionIntent


class SafetyGate:
    def __init__(self, stop: StopSignal) -> None:
        self._stop = stop

    def is_stopped(self) -> bool:
        return self._stop.is_set()

    def permit(self, intent: ActionIntent, mode: ExecutionMode) -> bool:
        """P0: a raised stop rejects every intent. Routing by mode lands with Action Controller."""
        _ = (intent, mode)
        return not self.is_stopped()

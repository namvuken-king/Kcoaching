"""Hybrid game-state recognition. Template NCC is the default path (R-02)."""

from tft_automation.game_state_recognition.contract import ModelContractChecker
from tft_automation.game_state_recognition.evaluator import aggregate, compare_state
from tft_automation.game_state_recognition.layout import LayoutProfile, load_layout
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.game_state_recognition.scan import ScanScheduler
from tft_automation.game_state_recognition.worker import InferenceWorker

__all__ = [
    "GameStateRecognizer",
    "InferenceWorker",
    "LayoutProfile",
    "ModelContractChecker",
    "ScanScheduler",
    "aggregate",
    "compare_state",
    "load_layout",
]

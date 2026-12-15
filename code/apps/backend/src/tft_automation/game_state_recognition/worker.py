"""InferenceWorker stub. Template matching stays primary when no ONNX model is loaded.

TODO(OQ-06): a real classifier is only trained on self-labeled frames (R-10).
"""

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tft_automation.config.schema_recognition import InferenceConfig
from tft_automation.shared.enums import ErrorCode
from tft_automation.shared.errors import TftError, error_class_for

Runner = Callable[[Any], dict[str, object]]


class InferenceWorker:
    """Timeout, watchdog, and restart counters. No model means the call is unused."""

    def __init__(
        self,
        config: InferenceConfig,
        models_dir: Path,
        *,
        runner: Runner | None = None,
    ) -> None:
        self._config = config
        self.restarts = 0
        self.cpu_fallback = config.cpu_fallback
        self.device = config.device
        self.unused = True
        self._runner = runner
        self._model = _first_onnx(models_dir)
        if runner is not None:
            self.unused = False
            return
        if self._model is None:
            return
        if not _onnx_available():
            self.cpu_fallback = True
            return
        self.unused = False
        self._runner = _empty_session

    def infer(self, payload: Any) -> dict[str, object]:
        """Return {} when unused. A hung or crashing runner counts as a restart."""
        if self.unused or self._runner is None:
            return {}
        box: dict[str, object] = {}

        def _run() -> None:
            try:
                box["value"] = self._runner(payload) if self._runner is not None else {}
            except Exception as exc:
                box["error"] = exc

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()
        thread.join(self._config.timeout_ms / 1000)
        if thread.is_alive():
            self._restart()
            raise TftError(
                ErrorCode.INFERENCE_TIMEOUT,
                error_class_for(ErrorCode.INFERENCE_TIMEOUT),
                {"restarts": self.restarts},
                message="inference timed out",
            )
        error = box.get("error")
        if isinstance(error, Exception):
            self._restart()
            if self.restarts > self._config.max_restarts:
                raise TftError(
                    ErrorCode.INFERENCE_WORKER_CRASHED,
                    error_class_for(ErrorCode.INFERENCE_WORKER_CRASHED),
                    {"restarts": self.restarts},
                    message="inference worker crashed",
                )
            return {}
        value = box.get("value")
        if isinstance(value, dict):
            return value
        return {}

    def _restart(self) -> None:
        self.restarts += 1
        self.cpu_fallback = True
        self.device = "cpu"


def _first_onnx(directory: Path) -> Path | None:
    if not directory.is_dir():
        return None
    found = sorted(directory.glob("*.onnx"))
    if not found:
        return None
    return found[0]


def _onnx_available() -> bool:
    try:
        import onnxruntime as ort
    except ImportError:
        return False
    return hasattr(ort, "InferenceSession")


def _empty_session(_payload: Any) -> dict[str, object]:
    return {}

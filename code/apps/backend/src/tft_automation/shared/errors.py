"""TftError carries a stable ErrorCode, class, and context. It is not a bare Exception."""

from collections.abc import Mapping

from tft_automation.shared.enums import ErrorClass, ErrorCode

_ERROR_CLASS: dict[ErrorCode, ErrorClass] = {
    ErrorCode.CFG_INVALID: ErrorClass.FATAL,
    ErrorCode.SAFETY_VIOLATION: ErrorClass.FATAL,
    ErrorCode.SCENARIO_INVALID: ErrorClass.FATAL,
    ErrorCode.CATALOG_MISSING: ErrorClass.FATAL,
    ErrorCode.DATASET_NOT_FOUND: ErrorClass.FATAL,
    ErrorCode.CLIP_UNREADABLE: ErrorClass.RECOVERABLE,
    ErrorCode.ADAPTER_TIMEOUT: ErrorClass.TRANSIENT,
    ErrorCode.ADAPTER_UNAVAILABLE: ErrorClass.TRANSIENT,
    ErrorCode.FRAME_CAPTURE_FAILED: ErrorClass.TRANSIENT,
    ErrorCode.RECOGNITION_LOW_CONFIDENCE: ErrorClass.TRANSIENT,
    ErrorCode.STATE_INCONSISTENT: ErrorClass.RECOVERABLE,
    ErrorCode.STATE_STALE: ErrorClass.RECOVERABLE,
    ErrorCode.ILLEGAL_TRANSITION: ErrorClass.RECOVERABLE,
    ErrorCode.QUEUE_TIMEOUT: ErrorClass.RECOVERABLE,
    ErrorCode.MATCH_LOAD_TIMEOUT: ErrorClass.RECOVERABLE,
    ErrorCode.INTENT_REJECTED_STALE: ErrorClass.TRANSIENT,
    ErrorCode.INTENT_REJECTED_PRECONDITION: ErrorClass.TRANSIENT,
    ErrorCode.INTENT_REJECTED_RATE_LIMIT: ErrorClass.TRANSIENT,
    ErrorCode.RECOVERY_EXHAUSTED: ErrorClass.FATAL,
    ErrorCode.STORAGE_WRITE_FAILED: ErrorClass.RECOVERABLE,
    ErrorCode.SIM_INVARIANT_BROKEN: ErrorClass.FATAL,
    ErrorCode.STOP_REQUESTED: ErrorClass.FATAL,
    ErrorCode.MODEL_CONTRACT_MISMATCH: ErrorClass.FATAL,
    ErrorCode.INFERENCE_TIMEOUT: ErrorClass.TRANSIENT,
    ErrorCode.INFERENCE_WORKER_CRASHED: ErrorClass.RECOVERABLE,
    ErrorCode.NO_VALID_STATE: ErrorClass.RECOVERABLE,
}


def error_class_for(code: ErrorCode) -> ErrorClass:
    """Return the default class for an error code. Every code is mapped."""
    return _ERROR_CLASS[code]


class TftError(Exception):
    """Project error. ``error_class`` is the specification field ``cls``."""

    def __init__(
        self,
        code: ErrorCode,
        error_class: ErrorClass,
        context: Mapping[str, object] | None = None,
        message: str | None = None,
    ) -> None:
        self.code = code
        self.error_class = error_class
        self.context: dict[str, object] = dict(context or {})
        super().__init__(message or f"{code.value}: {error_class.value}")

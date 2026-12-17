"""Tiny helpers for SessionLoop construction and failure wrapping."""

from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError


def scenario_id(path: str) -> str:
    name = path.replace("\\", "/").rstrip("/").split("/")[-1]
    return name.rsplit(".", 1)[0] if "." in name else (name or "default")


def unexpected(exc: Exception) -> TftError:
    return TftError(
        ErrorCode.SAFETY_VIOLATION,
        ErrorClass.FATAL,
        {"unexpected": type(exc).__name__},
        message=str(exc),
    )

"""Catalog failures use CATALOG_MISSING. Unknown keys are tracked, not emitted."""

from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError


def catalog_missing(message: str, **context: object) -> TftError:
    """Fatal catalog error. ``problems`` lists every cross-check that failed."""
    return TftError(ErrorCode.CATALOG_MISSING, ErrorClass.FATAL, context, message=message)

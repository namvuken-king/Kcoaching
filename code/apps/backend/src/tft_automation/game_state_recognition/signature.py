"""Frame signature and a small thumbnail cache (R-04)."""

import hashlib
from typing import Any

from tft_automation.game_state_recognition.pixels import resize_nearest


def frame_signature(pixels: Any) -> str:
    """Hash a 16x16 thumbnail. Identical frames share a signature."""
    small = resize_nearest(pixels, 16, 16)
    return hashlib.sha256(bytes(small.data)).hexdigest()


class ThumbnailCache:
    """Remember the last signature so a duplicate frame can skip inference."""

    def __init__(self, *, enabled: bool) -> None:
        self.enabled = enabled
        self._last: str | None = None
        self._stored: dict[str, str] = {}

    def reset(self) -> None:
        self._last = None
        self._stored.clear()

    def seen(self, signature: str) -> bool:
        if not self.enabled:
            return False
        return signature == self._last or signature in self._stored

    def remember(self, signature: str) -> None:
        if not self.enabled:
            return
        self._last = signature
        self._stored[signature] = signature

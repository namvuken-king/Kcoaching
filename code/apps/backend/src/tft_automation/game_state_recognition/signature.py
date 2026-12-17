"""Frame signature and a small thumbnail cache (R-04).

Design (P5 H1): skip inference only when the signature matches the *immediate
predecessor* (``_last``). A 16x16 thumbnail can collide across distinct frames,
so caching raw by every remembered signature would return another frame's
readings. Adjacent identity is safe: same signature as the prior frame means
the same pixels we just inferred. Do not disable ``thumbnail_cache`` to paper
over this — keep the cache on and restrict skip to the adjacent case.
"""

import hashlib
from typing import Any

from tft_automation.game_state_recognition.pixels import resize_nearest


def frame_signature(pixels: Any) -> str:
    """Hash a 16x16 thumbnail. Identical frames share a signature."""
    small = resize_nearest(pixels, 16, 16)
    return hashlib.sha256(bytes(small.data)).hexdigest()


class ThumbnailCache:
    """Remember the last signature so a duplicate *adjacent* frame can skip."""

    def __init__(self, *, enabled: bool) -> None:
        self.enabled = enabled
        self._last: str | None = None
        self._stored: set[str] = set()

    def reset(self) -> None:
        self._last = None
        self._stored.clear()

    def seen(self, signature: str) -> bool:
        """True only when this signature is the immediate predecessor (H1)."""
        if not self.enabled:
            return False
        return signature == self._last

    def remember(self, signature: str) -> None:
        if not self.enabled:
            return
        self._last = signature
        self._stored.add(signature)

    @property
    def last(self) -> str | None:
        return self._last

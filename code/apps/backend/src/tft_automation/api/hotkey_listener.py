"""Listen-only emergency STOP. This file is the denylist exception (SAFETY §5, S-12).

It may call ``pynput.keyboard.GlobalHotKeys`` and nothing that injects keys or mouse input.
"""

import warnings
from collections.abc import Callable
from typing import Protocol, cast


class HotkeyHandle(Protocol):
    def stop(self) -> None:
        """Release the listener. A no-op handle ignores this."""


class _Idle:
    def stop(self) -> None:
        return None


class _Running:
    def __init__(self, listener: object) -> None:
        self._listener = listener

    def stop(self) -> None:
        stop = getattr(self._listener, "stop", None)
        if callable(stop):
            stop()


def to_pynput(hotkey: str) -> str:
    """Turn ``ctrl+shift+f12`` into the GlobalHotKeys chord ``<ctrl>+<shift>+<f12>``."""
    parts: list[str] = []
    for part in hotkey.lower().split("+"):
        if part in {"ctrl", "alt", "shift", "cmd", "win"} or len(part) > 1:
            parts.append(f"<{part}>")
        else:
            parts.append(part)
    return "+".join(parts)


def listen_for_stop(
    hotkey: str | None,
    on_stop: Callable[[], None],
    *,
    factory: Callable[[dict[str, Callable[[], None]]], object] | None = None,
) -> HotkeyHandle:
    """Start a listen-only hotkey, or return a no-op when it is unset or pynput is missing."""
    if hotkey is None or hotkey.strip() == "":
        return _Idle()
    chord = to_pynput(hotkey)
    builder = factory if factory is not None else _load_global_hotkeys()
    if builder is None:
        return _Idle()
    listener = builder({chord: on_stop})
    start = getattr(listener, "start", None)
    if callable(start):
        start()
    return _Running(listener)


def _load_global_hotkeys() -> Callable[[dict[str, Callable[[], None]]], object] | None:
    try:
        from pynput.keyboard import GlobalHotKeys
    except ImportError:
        warnings.warn(
            "pynput is not installed; emergency stop hotkey is disabled",
            RuntimeWarning,
            stacklevel=2,
        )
        return None
    loaded: Callable[[dict[str, Callable[[], None]]], object] = cast(
        Callable[[dict[str, Callable[[], None]]], object],
        GlobalHotKeys,
    )
    return loaded

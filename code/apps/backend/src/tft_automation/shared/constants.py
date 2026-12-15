"""Safety constants that config cannot override (CONFIGURATION §5)."""

from typing import Final, Literal

SCHEMA_VERSION: Final[Literal[2]] = 2
PACKAGE_VERSION: Final[str] = "0.1.0"
# Live sessions are observe-only. There is no config key for these flags.
DRIVE_ENABLED_LIVE: Final[Literal[False]] = False
LIVE_HAS_EXECUTE: Final[Literal[False]] = False

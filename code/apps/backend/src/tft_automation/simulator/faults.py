"""Fault injection is honored only when the process environment is test."""

from tft_automation.shared.enums import EnvironmentName

_PROFILES = frozenset({"reject_actions", "weak_fields", "frozen_state", "break_invariant"})


def fault_profile(
    *,
    environment: EnvironmentName,
    enabled: bool,
    profile: str | None,
) -> str | None:
    """Return the active profile. Anything outside test, or an unknown name, is ignored."""
    if not enabled or profile is None or environment is not EnvironmentName.TEST:
        return None
    if profile not in _PROFILES:
        return None
    return profile

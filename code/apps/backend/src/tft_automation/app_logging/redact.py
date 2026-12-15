"""Redact sensitive keys and mask debug samples that are outside the allowlist."""

from collections.abc import Mapping
from typing import Any


def redact_mapping(payload: Mapping[str, Any], keys: frozenset[str]) -> dict[str, Any]:
    redacted: dict[str, Any] = {}
    for key, value in payload.items():
        if key in keys:
            redacted[key] = "[REDACTED]"
        else:
            redacted[key] = _redact_value(value, keys)
    return redacted


def mask_debug(payload: Mapping[str, Any], allow: frozenset[str]) -> dict[str, Any]:
    """Keep allowlisted debug values. Sensitive values already replaced stay redacted."""
    masked: dict[str, Any] = {}
    for key, value in payload.items():
        if value == "[REDACTED]":
            masked[key] = value
        elif key not in allow:
            masked[key] = "…"
        elif isinstance(value, dict):
            masked[key] = mask_debug(value, allow)
        else:
            masked[key] = value
    return masked


def _redact_value(value: Any, keys: frozenset[str]) -> Any:
    if isinstance(value, dict):
        return redact_mapping(value, keys)
    if isinstance(value, list):
        return [_redact_value(item, keys) for item in value]
    return value

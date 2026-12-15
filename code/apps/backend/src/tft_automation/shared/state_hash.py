"""Stable hash of decision content. Tick, timestamp, frame ref, and readings are excluded."""

import hashlib
import json
from collections.abc import Mapping
from typing import Any

_EXCLUDE = frozenset({"state_hash", "ts", "tick", "frame_ref", "readings"})


def hash_decision_payload(payload: Mapping[str, Any]) -> str:
    """SHA-256 of canonical JSON for the decision-relevant GameState fields."""
    data = {key: value for key, value in payload.items() if key not in _EXCLUDE}
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

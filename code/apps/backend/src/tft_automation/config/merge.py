"""Deep merge and TFTA__ / dotted-override application."""

import copy
import json
import re
from collections.abc import Mapping
from typing import Any

_PREFIX = "TFTA__"


def deep_merge(base: dict[str, Any], overlay: Mapping[str, Any]) -> dict[str, Any]:
    """Overlay wins. Nested mappings merge. Lists and scalars replace."""
    merged: dict[str, Any] = copy.deepcopy(base)
    for key, value in overlay.items():
        current = merged.get(key)
        if isinstance(current, dict) and isinstance(value, dict):
            merged[key] = deep_merge(current, value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def assign_path(tree: dict[str, Any], parts: list[str], value: Any) -> None:
    node = tree
    for part in parts[:-1]:
        child = node.get(part)
        if not isinstance(child, dict):
            child = {}
            node[part] = child
        node = child
    node[parts[-1]] = value


def coerce_scalar(raw: str) -> Any:
    """Parse an environment or --set value. JSON arrays and objects are accepted."""
    text = raw.strip()
    lowered = text.lower()
    if lowered in {"null", "none", "~"}:
        return None
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if text.startswith(("[", "{")):
        loaded: Any = json.loads(text)
        return loaded
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)
    if re.fullmatch(r"[+-]?(?:\d+\.\d+|\.\d+)", text):
        return float(text)
    return text


def apply_environ(tree: dict[str, Any], environ: Mapping[str, str]) -> None:
    """Apply TFTA__SECTION__KEY variables. Names are lowercased onto YAML keys."""
    for key, raw in environ.items():
        if not key.startswith(_PREFIX):
            continue
        parts = [part.lower() for part in key[len(_PREFIX) :].split("__") if part]
        if len(parts) < 2:
            continue
        assign_path(tree, parts, coerce_scalar(raw))


def apply_overrides(tree: dict[str, Any], overrides: Mapping[str, Any]) -> None:
    """Dotted keys set a leaf. A dict value deep-merges into that section."""
    for key, value in overrides.items():
        if "." in key:
            assign_path(tree, key.split("."), value)
            continue
        current = tree.get(key)
        if isinstance(current, dict) and isinstance(value, dict):
            tree[key] = deep_merge(current, value)
        else:
            tree[key] = value

"""Load base.yaml, then the environment file, then TFTA__ variables, then overrides."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from tft_automation.config.hashing import config_hash
from tft_automation.config.merge import apply_environ, apply_overrides, deep_merge
from tft_automation.config.rules import Violation, evaluate_rules, live_match_warnings
from tft_automation.config.schema_app import AppConfig
from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError, error_class_for

_ENV_FILES: dict[str, str] = {
    "dev": "dev.yaml",
    "test": "test.yaml",
    "sim": "sim.yaml",
    "live-advisor": "live-advisor.yaml",
}


@dataclass(frozen=True)
class LoadedConfig:
    """Resolved config plus the hash recorded on SessionRecord and CONFIG_LOADED."""

    config: AppConfig
    config_hash: str
    warnings: tuple[str, ...]
    code_root: Path


def default_config_dir() -> Path:
    """Locate ``code/config`` from this file, or from TFTA_CONFIG_DIR when set."""
    override = os.environ.get("TFTA_CONFIG_DIR")
    if override:
        return Path(override)
    candidate = Path(__file__).resolve().parents[5] / "config"
    if (candidate / "base.yaml").is_file():
        return candidate
    raise TftError(
        ErrorCode.CFG_INVALID,
        ErrorClass.FATAL,
        {
            "rules": ["SCHEMA"],
            "errors": [{"rule": "SCHEMA", "message": "config directory not found"}],
        },
        message="config directory not found",
    )


def load_config(
    environment: str,
    *,
    config_dir: Path | None = None,
    environ: Mapping[str, str] | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> LoadedConfig:
    """Validate the merged document. All problems are returned in one TftError."""
    directory = config_dir if config_dir is not None else default_config_dir()
    if environment not in _ENV_FILES:
        raise _invalid("SCHEMA", f"unknown environment {environment!r}")
    base = _read_yaml(directory / "base.yaml")
    merged = deep_merge(base, _read_yaml(directory / _ENV_FILES[environment]))
    apply_environ(merged, os.environ if environ is None else environ)
    if overrides:
        apply_overrides(merged, overrides)
    try:
        config = AppConfig.model_validate(merged)
    except ValidationError as exc:
        raise _from_validation(exc) from exc
    violations = evaluate_rules(config, directory.parent)
    if violations:
        raise _from_violations(violations)
    baseline = _baseline_max_matches(base)
    return LoadedConfig(
        config=config,
        config_hash=config_hash(config),
        warnings=live_match_warnings(config, baseline),
        code_root=directory.parent,
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise _invalid("SCHEMA", f"missing config file {path.name}")
    try:
        loaded: object = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise _invalid("SCHEMA", f"invalid YAML in {path.name}") from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise _invalid("SCHEMA", f"{path.name} must be a mapping")
    return {str(key): value for key, value in loaded.items()}


def _baseline_max_matches(base: Mapping[str, Any]) -> int:
    session = base.get("session")
    if not isinstance(session, dict) or "max_matches_per_session" not in session:
        raise _invalid("SCHEMA", "base.yaml is missing session.max_matches_per_session")
    return int(session["max_matches_per_session"])


def _invalid(rule_id: str, message: str) -> TftError:
    return TftError(
        ErrorCode.CFG_INVALID,
        ErrorClass.FATAL,
        {"rules": [rule_id], "errors": [{"rule": rule_id, "message": message}]},
        message=message,
    )


def _from_validation(exc: ValidationError) -> TftError:
    rules: list[str] = []
    errors: list[dict[str, object]] = []
    for item in exc.errors():
        rule_id = "V-16" if item["type"] == "extra_forbidden" else "SCHEMA"
        rules.append(rule_id)
        errors.append(
            {
                "rule": rule_id,
                "loc": [str(part) for part in item["loc"]],
                "message": item["msg"],
            }
        )
    return TftError(
        ErrorCode.CFG_INVALID,
        ErrorClass.FATAL,
        {"rules": rules, "errors": errors},
        message="; ".join(str(error["message"]) for error in errors),
    )


def _from_violations(violations: list[Violation]) -> TftError:
    safety = any(item.code is ErrorCode.SAFETY_VIOLATION for item in violations)
    code = ErrorCode.SAFETY_VIOLATION if safety else ErrorCode.CFG_INVALID
    return TftError(
        code,
        error_class_for(code),
        {
            "rules": [item.rule_id for item in violations],
            "errors": [{"rule": item.rule_id, "message": item.message} for item in violations],
        },
        message="; ".join(f"{item.rule_id}: {item.message}" for item in violations),
    )

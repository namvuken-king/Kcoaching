"""Loaders and wiring builders shared by unit and safety tests."""

from pathlib import Path

from tft_automation.config.loader import LoadedConfig, load_config
from tft_automation.config.schema_app import AppConfig
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.shared.contracts.wiring import Capabilities, Wiring
from tft_automation.shared.enums import ExecutionMode, Mode, StateMachineMode

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
CODE_ROOT = CONFIG_DIR.parent


def load(
    environment: str,
    overrides: dict[str, object] | None = None,
    environ: dict[str, str] | None = None,
) -> LoadedConfig:
    return load_config(
        environment,
        config_dir=CONFIG_DIR,
        environ={} if environ is None else environ,
        overrides=overrides,
    )


def wiring_for(config: AppConfig) -> Wiring:
    policy = FeaturePolicy.from_config(config)
    simulator = config.adapter.type is Mode.SIMULATOR
    return Wiring(
        adapter_type=config.adapter.type,
        executor=None,
        read_only=None,
        action_mode=ExecutionMode.EXECUTE if simulator else ExecutionMode.SUGGEST_ONLY,
        state_machine_mode=StateMachineMode.DRIVE if simulator else StateMachineMode.OBSERVE,
        capabilities=Capabilities(can_surrender=simulator),
        policy_profile=policy.profile,
        enabled_features=policy.enabled(),
        overlay=None,
    )

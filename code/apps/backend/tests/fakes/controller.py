"""ActionController builders for session tests that do not exercise the pipeline."""

from tft_automation.action_controller.controller import ActionController
from tft_automation.advisor_output import NullAdvisorOutput
from tft_automation.app_logging.logger import EventLogger
from tft_automation.config.schema_app import AppConfig
from tft_automation.config.schema_session import ActionConfig
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.safety_guard.guard import SafetyGuard
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.contracts.protocols import ExecutableAdapter
from tft_automation.shared.enums import ExecutionMode, PolicyProfile


def make_controller(
    mode: ExecutionMode,
    *,
    executor: ExecutableAdapter | None,
    config: AppConfig | None = None,
    guard: SafetyGuard | None = None,
    policy: FeaturePolicy | None = None,
    log: EventLogger | None = None,
) -> ActionController:
    cfg = _action(config)
    gate = SafetyGate(StopSignal()) if guard is None else guard.gate()
    features = policy
    if features is None:
        features = FeaturePolicy(PolicyProfile.STUDY_ONLY, frozenset())
    return ActionController(
        mode=mode,
        executor=executor,
        output=NullAdvisorOutput(),
        gate=gate,
        features=features,
        cfg=cfg,
        log=log,
    )


def _action(config: AppConfig | None) -> ActionConfig:
    if config is not None:
        return config.action
    return ActionConfig(
        max_intents_per_tick=3,
        min_interval_ms=0,
        max_consecutive_rejections=5,
        intent_ttl_ticks=5,
        conflict_resolution="priority",
    )

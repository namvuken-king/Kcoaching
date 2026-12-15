"""Root app config. Every CONFIGURATION §6 key is a field. Unknown keys are rejected."""

from tft_automation.config.schema_advisor import AdvisorConfig, ApiConfig, OverlayConfig
from tft_automation.config.schema_live import CaptureConfig, LiveConfig, WindowLocatorConfig
from tft_automation.config.schema_ops import (
    ClipRecorderConfig,
    DataCatalogConfig,
    GameConfigToolConfig,
    LoggingConfig,
    PrivacyConfig,
    ReportingConfig,
    StorageConfig,
)
from tft_automation.config.schema_recognition import QualityConfig, RecognitionConfig, ReplayConfig
from tft_automation.config.schema_session import (
    ActionConfig,
    AdapterConfig,
    DashboardConfig,
    MonitoringConfig,
    PolicyConfig,
    RecoveryConfig,
    SafetyConfig,
    ScenarioConfig,
    SessionConfig,
    TimeoutConfig,
)
from tft_automation.config.schema_simulator import SimulatorConfig
from tft_automation.shared.enums import EnvironmentName
from tft_automation.shared.models.base import ApiModel


class AppConfig(ApiModel):
    """Frozen configuration after base, environment, env vars, and overrides merge."""

    environment: EnvironmentName
    adapter: AdapterConfig
    policy: PolicyConfig
    session: SessionConfig
    scenario: ScenarioConfig
    timeouts: TimeoutConfig
    monitoring: MonitoringConfig
    recovery: RecoveryConfig
    action: ActionConfig
    safety: SafetyConfig
    live: LiveConfig
    capture: CaptureConfig
    window_locator: WindowLocatorConfig
    recognition: RecognitionConfig
    replay: ReplayConfig
    simulator: SimulatorConfig
    advisor: AdvisorConfig
    overlay: OverlayConfig
    dashboard: DashboardConfig
    api: ApiConfig
    logging: LoggingConfig
    reporting: ReportingConfig
    storage: StorageConfig
    privacy: PrivacyConfig
    game_config_tool: GameConfigToolConfig
    clip_recorder: ClipRecorderConfig
    quality: QualityConfig
    data_catalog: DataCatalogConfig

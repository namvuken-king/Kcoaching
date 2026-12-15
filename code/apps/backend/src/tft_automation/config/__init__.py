"""Configuration loader. The result is frozen after validation."""

from tft_automation.config.loader import LoadedConfig, load_config
from tft_automation.config.schema_app import AppConfig

__all__ = ["AppConfig", "LoadedConfig", "load_config"]

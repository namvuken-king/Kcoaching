"""Logger settings copied from the logging section so sinks stay configurable."""

from dataclasses import dataclass

from tft_automation.config.schema_ops import LoggingConfig
from tft_automation.shared.enums import Level


@dataclass(frozen=True)
class LoggerOptions:
    level: Level
    redact_keys: frozenset[str]
    payload_sample_allow: frozenset[str]
    max_payload_samples_per_match: int
    max_sink_failures: int

    @classmethod
    def from_section(cls, section: LoggingConfig) -> "LoggerOptions":
        return cls(
            level=section.level,
            redact_keys=frozenset(section.redact_keys),
            payload_sample_allow=frozenset(section.payload_sample_allow),
            max_payload_samples_per_match=section.max_payload_samples_per_match,
            max_sink_failures=section.max_sink_failures,
        )

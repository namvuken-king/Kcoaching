"""Simulator composition root. The session loop and executor wiring arrive in P2."""

import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tft_automation.app_logging.logger import EventLogger, EventSink
from tft_automation.app_logging.options import LoggerOptions
from tft_automation.app_logging.sinks import ConsoleSink, JsonlFileSink
from tft_automation.config.loader import LoadedConfig, load_config
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.safety_guard.guard import SafetyGuard
from tft_automation.shared.contracts.wiring import Capabilities, Wiring
from tft_automation.shared.enums import ErrorClass, ErrorCode, ExecutionMode, Mode, StateMachineMode
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType


@dataclass(frozen=True)
class SimulatorBoot:
    """Objects the simulator branch can hold before a session exists."""

    loaded: LoadedConfig
    policy: FeaturePolicy
    logger: EventLogger
    guard: SafetyGuard
    wiring: Wiring


def bootstrap_simulator(
    environment: str,
    *,
    config_dir: Path | None = None,
    environ: Mapping[str, str] | None = None,
    overrides: Mapping[str, Any] | None = None,
    sinks: Sequence[EventSink] | None = None,
    clock: Callable[[], datetime] | None = None,
) -> SimulatorBoot:
    """Load config, build FeaturePolicy, logging, and the startup guard.

    The executable adapter stays None until the P2 session loop.
    P1 builds it from the demo and tests.
    This entry rejects every non-simulator adapter.
    """
    moment = clock or (lambda: datetime.now(UTC))
    loaded = load_config(environment, config_dir=config_dir, environ=environ, overrides=overrides)
    if loaded.config.adapter.type is not Mode.SIMULATOR:
        raise TftError(
            ErrorCode.CFG_INVALID,
            ErrorClass.FATAL,
            {"rules": ["SCHEMA"], "adapter": loaded.config.adapter.type.value},
            message="bootstrap_simulator only builds the simulator branch",
        )
    policy = FeaturePolicy.from_config(loaded.config)
    logger = _logger(loaded, sinks, moment)
    logger.emit(
        EventType.CONFIG_LOADED,
        {
            "config_hash": loaded.config_hash,
            "environment": loaded.config.environment.value,
        },
    )
    guard = SafetyGuard(loaded.config, logger=logger, clock=moment)
    wiring = Wiring(
        adapter_type=Mode.SIMULATOR,
        executor=None,
        read_only=None,
        action_mode=ExecutionMode.EXECUTE,
        state_machine_mode=StateMachineMode.DRIVE,
        capabilities=Capabilities(can_surrender=True),
        policy_profile=policy.profile,
        enabled_features=policy.enabled(),
        overlay=None,
    )
    guard.assert_startup(loaded.config, wiring)
    return SimulatorBoot(loaded=loaded, policy=policy, logger=logger, guard=guard, wiring=wiring)


def _logger(
    loaded: LoadedConfig,
    sinks: Sequence[EventSink] | None,
    clock: Callable[[], datetime],
) -> EventLogger:
    options = LoggerOptions.from_section(loaded.config.logging)
    fallback = ConsoleSink(sys.stderr)
    if sinks is None:
        log_dir = _resolve(loaded.code_root, loaded.config.logging.dir)
        chosen: list[EventSink] = [
            JsonlFileSink(
                log_dir / "events.jsonl",
                rotation_bytes=loaded.config.logging.rotation_mb * 1024 * 1024,
                max_files=loaded.config.logging.max_files,
                cap_bytes=loaded.config.logging.main_log_cap_mb * 1024 * 1024,
            )
        ]
        if loaded.config.logging.console:
            chosen.append(ConsoleSink(sys.stderr))
        sink_list: Sequence[EventSink] = chosen
    else:
        sink_list = sinks
    return EventLogger(sink_list, options, module="bootstrap", console=fallback, clock=clock)


def _resolve(root: Path, configured: str) -> Path:
    path = Path(configured)
    if path.is_absolute():
        return path
    return root / path

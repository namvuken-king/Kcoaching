"""Replay composition root. Executor stays null and the machine stays in observe mode."""

import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tft_automation.action_controller.controller import ActionController
from tft_automation.adapters.replay import ReplayAdapter
from tft_automation.advisor_output import NullAdvisorOutput
from tft_automation.app_logging.logger import EventLogger, EventSink
from tft_automation.app_logging.options import LoggerOptions
from tft_automation.app_logging.sinks import ConsoleSink, JsonlFileSink
from tft_automation.clip_recorder import ClipRecorder
from tft_automation.config.loader import LoadedConfig, load_config
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.game_state_recognition import ScanScheduler
from tft_automation.game_state_recognition.layout import load_layout
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.gameplay_scenario import ScenarioEngine
from tft_automation.reporting.repository import ResultRepository
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.safety_guard.guard import SafetyGuard
from tft_automation.session_manager.manager import SessionManager
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.shared.contracts.wiring import Capabilities, Wiring
from tft_automation.shared.enums import (
    ErrorClass,
    ErrorCode,
    ExecutionMode,
    Level,
    Mode,
    StateMachineMode,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType


@dataclass(frozen=True)
class ReplayBoot:
    """Guard and wiring for a replay session. The adapter is attached by the runtime."""

    loaded: LoadedConfig
    policy: FeaturePolicy
    logger: EventLogger
    guard: SafetyGuard
    wiring: Wiring


@dataclass
class ReplayRuntime:
    """Observe-mode session. ``start_match`` is never called."""

    boot: ReplayBoot
    manager: SessionManager
    repository: ResultRepository
    wiring: Wiring
    adapter: ReplayAdapter


def bootstrap_replay(
    environment: str,
    *,
    config_dir: Path | None = None,
    environ: Mapping[str, str] | None = None,
    overrides: Mapping[str, Any] | None = None,
    sinks: Sequence[EventSink] | None = None,
    clock: Callable[[], datetime] | None = None,
) -> ReplayBoot:
    """Load config for ``adapter.type=replay``. Live and realtime flags are not enabled."""
    moment = clock or (lambda: datetime.now(UTC))
    loaded = load_config(environment, config_dir=config_dir, environ=environ, overrides=overrides)
    if loaded.config.adapter.type is not Mode.REPLAY:
        raise TftError(
            ErrorCode.CFG_INVALID,
            ErrorClass.FATAL,
            {"adapter": loaded.config.adapter.type.value},
            message="bootstrap_replay only builds the replay branch",
        )
    policy = FeaturePolicy.from_config(loaded.config)
    logger = _logger(loaded, sinks, moment)
    logger.emit(
        EventType.CONFIG_LOADED,
        {"config_hash": loaded.config_hash, "environment": loaded.config.environment.value},
    )
    guard = SafetyGuard(loaded.config, logger=logger, clock=moment)
    wiring = Wiring(
        adapter_type=Mode.REPLAY,
        executor=None,
        read_only=None,
        action_mode=ExecutionMode.SUGGEST_ONLY,
        state_machine_mode=StateMachineMode.OBSERVE,
        capabilities=Capabilities(can_surrender=False),
        policy_profile=policy.profile,
        enabled_features=policy.enabled(),
        overlay=None,
    )
    guard.assert_startup(loaded.config, wiring)
    return ReplayBoot(loaded=loaded, policy=policy, logger=logger, guard=guard, wiring=wiring)


def build_replay_runtime(
    boot: ReplayBoot,
    *,
    results_dir: Path | None = None,
    sleeper: Callable[[float], None] | None = None,
    controller: ActionController | None = None,
) -> ReplayRuntime:
    """Wire the read-only adapter, recognizer, and SUGGEST_ONLY controller.

    Live and replay never send input. An EXECUTE controller is rejected here.
    """
    loaded = boot.loaded
    catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
    layout = load_layout(_resolve(loaded.code_root, loaded.config.recognition.layout_profile))
    recorder = ClipRecorder(
        loaded.config.clip_recorder,
        loaded.config.privacy,
        code_root=loaded.code_root,
        logger=boot.logger,
        name_box=layout.name_box(),
        normalized_height=layout.normalized_height,
    )
    sink = recorder if recorder.enabled else None
    adapter = ReplayAdapter(
        loaded.config,
        loaded.code_root,
        logger=boot.logger,
        sleeper=sleeper,
        catalog=catalog,
        sink=sink,
    )
    scheduler = ScanScheduler(loaded.config.recognition, catalog.round_schedule())
    recognizer = GameStateRecognizer(
        loaded.config,
        catalog,
        loaded.code_root,
        source=Mode.REPLAY,
        logger=boot.logger,
        scheduler=scheduler,
    )
    root = results_dir or _resolve(loaded.code_root, loaded.config.reporting.results_dir)
    repository = ResultRepository(root, write_retries=loaded.config.storage.write_retries)
    pipeline = _pipeline(boot, catalog)
    chosen = controller
    if chosen is None:
        chosen = ActionController(
            mode=ExecutionMode.SUGGEST_ONLY,
            executor=None,
            output=NullAdvisorOutput(),
            gate=boot.guard.gate(),
            features=boot.policy,
            cfg=loaded.config.action,
            log=boot.logger,
            suggestion_ttl_ms=loaded.config.advisor.suggestion_ttl_ms,
        )
    elif chosen.mode is ExecutionMode.EXECUTE:
        boot.logger.emit(
            EventType.SAFETY_VIOLATION,
            {"guard": "replay_suggest_only", "mode": chosen.mode.value},
            level=Level.ERROR,
        )
        raise TftError(
            ErrorCode.SAFETY_VIOLATION,
            ErrorClass.FATAL,
            {"guard": "replay_suggest_only", "mode": chosen.mode.value},
            message="build_replay_runtime rejects EXECUTE controllers; live never sends input",
        )
    wiring = replace(boot.wiring, executor=None, read_only=adapter)
    boot.guard.assert_startup(loaded.config, wiring)
    manager = SessionManager(
        config=loaded.config,
        config_hash=loaded.config_hash,
        guard=boot.guard,
        logger=boot.logger,
        source=adapter,
        repository=repository,
        pipeline=pipeline,
        controller=chosen,
        mode=StateMachineMode.OBSERVE,
        enabled_features=boot.policy.enabled(),
        recognizer=recognizer,
        scheduler=scheduler,
    )
    return ReplayRuntime(boot, manager, repository, wiring, adapter)


def _pipeline(boot: ReplayBoot, catalog: Any) -> DecisionPipeline:
    loaded = boot.loaded
    engine = ScenarioEngine(catalog)
    path = _resolve(loaded.code_root, loaded.config.scenario.path)
    scenario = engine.load(
        path,
        strict=loaded.config.scenario.strict_catalog_refs,
        tft_set=catalog.tft_set,
    )
    return DecisionPipeline(
        boot.policy.enabled(),
        catalog=catalog,
        scenario=scenario,
        surrender_at=loaded.config.scenario.surrender_at_stage,
        capabilities=boot.wiring.capabilities,
        intent_ttl=loaded.config.action.intent_ttl_ticks,
        engine=engine,
    )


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

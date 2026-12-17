"""Attribute and method surface shared by the session-loop mixins."""

from collections.abc import Callable, Mapping
from datetime import datetime

from tft_automation.action_controller.controller import ActionController
from tft_automation.app_logging.logger import EventLogger
from tft_automation.config.schema_app import AppConfig
from tft_automation.reporting.repository import ResultRepository
from tft_automation.safety_guard.guard import SafetyGuard
from tft_automation.session_manager.notes import LiveFlags
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.session_manager.recovery import RecoveryCoordinator
from tft_automation.session_manager.state_machine import SessionStateMachine, Transition
from tft_automation.session_manager.watchdog import NoValidStateWatchdog
from tft_automation.shared.contracts.protocols import GameSource
from tft_automation.shared.enums import (
    AdvisorFeature,
    Level,
    SessionEndReason,
    SessionState,
    SmEvent,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.results import MatchResult
from tft_automation.shared.models.session import SessionRecord, StopInfo


class LoopFields:
    """Declarations only. ``SessionLoop`` assigns every field in ``__init__``."""

    _config: AppConfig
    _config_hash: str
    _guard: SafetyGuard
    _logger: EventLogger
    _source: GameSource
    _repository: ResultRepository
    _pipeline: DecisionPipeline
    _controller: ActionController
    _clock: Callable[[], datetime]
    _max_steps: int
    machine: SessionStateMachine
    _recovery: RecoveryCoordinator
    flags: LiveFlags
    _halt_requested: bool
    _running: bool
    _record: SessionRecord | None
    _session_id: str
    _match_id: str | None
    _match_seed: int | None
    _match_index: int
    _match_open: bool
    _matches_done: int
    _advised: int
    _match_ids: list[str]
    _recorded_id: str | None
    _signals: list[str]
    _last_state: GameState | None
    _pending: MatchResult | None
    _stable_marker: object | None
    _stable_for: float
    _phase_elapsed: float
    _rejections: int
    _errors: int
    _match_recoveries: int
    _end_reason: SessionEndReason
    _stop_info: StopInfo | None
    _error: TftError | None
    _saved: bool
    _in_error: bool
    _started_at: str
    _virtual: float
    _features: tuple[AdvisorFeature, ...]
    _request_seeds: tuple[int, ...] | None
    _milestones_emitted: set[str]
    _valid_watchdog: NoValidStateWatchdog

    def _dispatch(self, event: SmEvent, guards: dict[str, bool]) -> Transition | None:
        raise NotImplementedError  # pragma: no cover

    def _emit(
        self,
        event_type: EventType,
        payload: Mapping[str, object],
        *,
        level: Level = Level.INFO,
    ) -> None:
        raise NotImplementedError  # pragma: no cover

    def _observe(self) -> GameState:
        raise NotImplementedError  # pragma: no cover

    def _on_error(self, error: TftError) -> None:
        raise NotImplementedError  # pragma: no cover

    def _enter_stop(self) -> None:
        raise NotImplementedError  # pragma: no cover

    def _close(self) -> None:
        raise NotImplementedError  # pragma: no cover

    def _save_incomplete(self) -> None:
        raise NotImplementedError  # pragma: no cover

    def _remember(self, match_id: str) -> None:
        raise NotImplementedError  # pragma: no cover

    def _require_record(self) -> SessionRecord:
        raise NotImplementedError  # pragma: no cover

    def _close_source(self) -> None:
        raise NotImplementedError  # pragma: no cover

    def status_state(self) -> SessionState:
        raise NotImplementedError  # pragma: no cover

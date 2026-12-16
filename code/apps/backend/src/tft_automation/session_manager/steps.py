"""Queue, load, in-game, and recording steps for one session tick."""

from typing import cast

from tft_automation.session_manager.fields import LoopFields
from tft_automation.session_manager.results import incomplete_match
from tft_automation.session_manager.sync import phase_state, sync_path
from tft_automation.session_manager.transitions import (
    ADVISE_LIMIT,
    ATTEMPTS_EXCEEDED,
    ATTEMPTS_OK,
    LIMIT_REACHED,
    MATCH_OVER,
    MATCHES_REMAINING,
    RESULT_BUILT,
    SURRENDER_ALLOWED,
)
from tft_automation.shared.contracts.protocols import ExecutableAdapter, GameSource
from tft_automation.shared.enums import (
    ActionType,
    ErrorClass,
    ErrorCode,
    Level,
    MatchEndReason,
    Mode,
    Phase,
    RunLimitStatus,
    SessionEndReason,
    SessionState,
    SmEvent,
    StateMachineMode,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.actions import ActionIntent, ActionResult
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.results import MatchResult

_IN_GAME = {
    SessionState.PLANNING,
    SessionState.AUGMENT_SELECT,
    SessionState.COMBAT,
    SessionState.CAROUSEL,
}
_PLAY_PHASES = {Phase.PLANNING, Phase.AUGMENT_SELECT, Phase.COMBAT, Phase.CAROUSEL}


class StepOps(LoopFields):
    """Dispatch phase events. The limit latch is the one direct state write."""

    def _step_body(self) -> None:
        state = self.machine.state
        if state is SessionState.QUEUEING:
            self._step_queue()
        elif state is SessionState.LOADING:
            self._step_load()
        elif state in _IN_GAME:
            self._step_play()
        elif state is SessionState.GAME_OVER:
            self._step_game_over()
        elif state is SessionState.RECORDING:
            self._step_record()
        elif state is SessionState.RECOVERING:
            self._step_recover()

    def _step_queue(self) -> None:
        if (
            self.machine.mode is StateMachineMode.DRIVE
            and not self._match_open
            and not self._begin_match()
        ):
            return
        if self._consume("MATCH_FOUND") or self._seen_phase(Phase.LOADING):
            self._dispatch(SmEvent.MATCH_FOUND, {MATCHES_REMAINING: self._under_limit()})
            return
        if self._timed_out(self._config.timeouts.queue_seconds):
            self._timeout(ErrorCode.QUEUE_TIMEOUT)
            return
        self._wait_tick()

    def _step_load(self) -> None:
        if self._consume("MATCH_LOADED") or self._seen_phase(*_PLAY_PHASES):
            self._dispatch(SmEvent.MATCH_LOADED, {})
            return
        if self._timed_out(self._config.timeouts.load_seconds):
            self._timeout(ErrorCode.MATCH_LOAD_TIMEOUT)
            return
        self._wait_tick()

    def _step_play(self) -> None:
        if self._consume("MATCH_ENDED"):
            self._note_match_ended("lifecycle")
            self._dispatch(SmEvent.MATCH_ENDED, {MATCH_OVER: True})
            return
        state = self._observe()
        if state.phase is Phase.GAME_OVER:
            self._note_match_ended("phase")
            self._dispatch(SmEvent.MATCH_ENDED, {MATCH_OVER: True})
            return
        self._note_round_milestone(state)
        target = phase_state(state.phase)
        if target is None or target is self.machine.state:
            self._check_stale(state)
            self._decide(state)
            self._wait_tick()
            return
        path = sync_path(self.machine.state, target)
        if path is None:
            raise TftError(
                ErrorCode.STATE_INCONSISTENT,
                ErrorClass.RECOVERABLE,
                {"from": self.machine.state.value, "phase": state.phase.value},
                message="phase does not match the session state",
            )
        for event, guard in path:
            guards = {} if guard is None else {guard: True}
            self._dispatch(event, guards)
            if self.machine.state is SessionState.RECOVERING:
                return

    def _step_game_over(self) -> None:
        pulled = _pull_result(self._source)
        if pulled is None:
            self._pending = self._fallback_result(MatchEndReason.ELIMINATED)
        else:
            self._pending = pulled
        self._dispatch(SmEvent.RESULT_READY, {RESULT_BUILT: True})

    def _step_record(self) -> None:
        result = self._pending or self._fallback_result(MatchEndReason.ERROR)
        stamped = result.model_copy(
            update={
                "errors_count": result.errors_count + self._errors,
                "recoveries_count": result.recoveries_count + self._match_recoveries,
            }
        )
        self._repository.save_match_result(stamped)
        self._remember(stamped.match_id)
        for mark in stamped.timeline:
            self._emit(
                EventType.ROUND_MILESTONE,
                {
                    "match_id": stamped.match_id,
                    "stage": mark.stage,
                    "kind": mark.kind.value,
                    "tick": mark.tick,
                },
            )
        self._emit(EventType.RESULT_RECORDED, {"match_id": stamped.match_id})
        guards = self._record_guards()
        if guards.get(ADVISE_LIMIT, False):
            self._end_reason = SessionEndReason.ADVISE_LIMIT
            self._emit(EventType.ADVISE_LIMIT_REACHED, {"advised_matches": self._advised})
        elif guards.get(LIMIT_REACHED, False):
            self._end_reason = SessionEndReason.LIMIT_REACHED
        self._match_open = False
        self._match_recoveries = 0
        self._errors = 0
        self._dispatch(SmEvent.RESULT_RECORDED, guards)

    def _step_recover(self) -> None:
        if self._recovery.exhausted(self._virtual):
            self._end_reason = SessionEndReason.ERROR
            self._error = TftError(
                ErrorCode.RECOVERY_EXHAUSTED,
                ErrorClass.FATAL,
                {"attempts": self._recovery.attempts},
                message="recovery attempts are exhausted",
            )
            self._emit(
                EventType.RECOVERY_EXHAUSTED,
                {"attempts": self._recovery.attempts},
                level=Level.ERROR,
            )
            self._dispatch(SmEvent.RECOVERY_EXHAUSTED, {ATTEMPTS_EXCEEDED: True})
            return
        self._emit(EventType.RECOVERY_SUCCEEDED, {"attempts": self._recovery.attempts})
        self._dispatch(SmEvent.RECOVERED, {ATTEMPTS_OK: True})

    def _begin_match(self) -> bool:
        if self._guard.check_run_limit(self._matches_done) is RunLimitStatus.LIMIT_REACHED:
            # Defensive latch: primary path is RESULT_RECORDED[limit] from RECORDING (§5.1).
            self._end_reason = SessionEndReason.LIMIT_REACHED
            if self.machine.state is not SessionState.RECORDING:
                prior = self.machine.state
                self.machine.state = SessionState.RECORDING
                self._emit(
                    EventType.STATE_TRANSITION,
                    {
                        "from": prior.value,
                        "to": SessionState.RECORDING.value,
                        "event": SmEvent.RESULT_RECORDED.value,
                    },
                )
            self._dispatch(
                SmEvent.RESULT_RECORDED,
                {LIMIT_REACHED: True, MATCHES_REMAINING: False, ADVISE_LIMIT: False},
            )
            return False
        seed = self._seed_for_next()
        handle = cast(ExecutableAdapter, self._source).start_match(seed)
        self._match_open = True
        self._match_id = handle.match_id
        self._match_seed = seed
        self._match_index = self._matches_done + 1
        self._started_at = self._clock().isoformat()
        self._stable_marker = None
        self._stable_for = 0.0
        self._logger = self._logger.child(module="session_manager", match_id=handle.match_id)
        self._emit(EventType.MATCH_STARTED, {"match_id": handle.match_id, "seed": seed})
        return True

    def _decide(self, state: GameState) -> None:
        decision = self._pipeline.run(state)
        results = self._controller.submit(decision.intents, state)
        self._count_rejections(results)
        if _surrender_executed(decision.intents, results):
            stage = None if state.stage is None else state.stage.label
            self._emit(
                EventType.SURRENDER_TRIGGERED,
                {"match_id": state.match_id, "stage": stage},
            )
            self._note_match_ended("surrender")
            self._dispatch(
                SmEvent.SURRENDER_TRIGGERED,
                {SURRENDER_ALLOWED: self._config.adapter.type is Mode.SIMULATOR},
            )

    def _count_rejections(self, results: tuple[ActionResult, ...]) -> None:
        # A routed action breaks the streak. Overflow and stale siblings in that batch
        # are expected once the simulator applies the first intent.
        if any(item.status in {"EXECUTED", "SUGGESTED"} for item in results):
            self._rejections = 0
            return
        streak = self._rejections
        for item in results:
            streak = streak + 1 if item.status == "REJECTED" else 0
        self._rejections = streak
        limit = self._config.action.max_consecutive_rejections
        if streak >= limit:
            self._rejections = 0
            raise TftError(
                ErrorCode.STATE_INCONSISTENT,
                ErrorClass.RECOVERABLE,
                {"rejections": streak},
                message="consecutive rejections reached the action limit",
            )

    def _seen_phase(self, *phases: Phase) -> bool:
        if not self._match_open and self.machine.mode is StateMachineMode.DRIVE:
            return False
        return self._observe().phase in phases

    def _check_stale(self, state: GameState) -> None:
        """Freeze = same phase/stage/hash longer than phase budget + stale_state_seconds."""
        stage = None if state.stage is None else state.stage.label
        marker = (state.phase, stage, state.state_hash)
        if marker != self._stable_marker:
            self._stable_marker = marker
            self._stable_for = 0.0
            return
        budget = self._config.monitoring.stale_state_seconds + self._phase_budget(state.phase)
        if self._stable_for >= budget:
            raise TftError(
                ErrorCode.STATE_STALE,
                ErrorClass.RECOVERABLE,
                {"seconds": self._stable_for, "budget": budget, "phase": state.phase.value},
                message="game state stopped changing",
            )

    def _phase_budget(self, phase: Phase) -> float:
        sim = self._config.simulator
        if phase is Phase.PLANNING:
            return float(sim.planning_seconds)
        if phase is Phase.COMBAT:
            return float(sim.combat_seconds)
        if phase is Phase.CAROUSEL:
            return float(sim.carousel_seconds)
        if phase is Phase.AUGMENT_SELECT:
            return float(sim.augment_select_seconds)
        return 0.0

    def _note_match_ended(self, source: str) -> None:
        self._emit(
            EventType.MATCH_ENDED,
            {"match_id": self._match_id, "source": source},
        )

    def _note_round_milestone(self, state: GameState) -> None:
        if state.stage is None:
            return
        label = state.stage.label
        if label == self._last_stage_label:
            return
        self._last_stage_label = label
        self._emit(
            EventType.ROUND_MILESTONE,
            {"match_id": state.match_id, "stage": label, "phase": state.phase.value},
        )

    def _wait_tick(self) -> None:
        if self.machine.mode is StateMachineMode.DRIVE:
            _tick(self._source)
        self._advance()

    def _advance(self) -> None:
        step = 1.0 / self._config.simulator.tick_rate_hz
        self._phase_elapsed += step
        self._stable_for += step
        self._virtual += step

    def _timed_out(self, limit: float) -> bool:
        return self._phase_elapsed >= limit

    def _timeout(self, code: ErrorCode) -> None:
        if self.machine.mode is not StateMachineMode.DRIVE:
            self._emit(
                EventType.ERROR_RAISED,
                {"error_code": code.value, "observe": True},
                level=Level.WARN,
            )
            self._phase_elapsed = 0.0
            return
        raise TftError(code, ErrorClass.RECOVERABLE, {}, message=code.value)

    def _consume(self, name: str) -> bool:
        fresh = self._source.match_lifecycle().poll()
        self._signals.extend(fresh)
        if name not in self._signals:
            return False
        self._signals.remove(name)
        return True

    def _under_limit(self) -> bool:
        return self._guard.check_run_limit(self._matches_done) is RunLimitStatus.OK

    def _record_guards(self) -> dict[str, bool]:
        advise_limit = self._config.live.max_matches_advised
        live = self._config.adapter.type is Mode.LIVE_ADVISOR
        if live:
            self._advised += 1
        advise = live and advise_limit is not None and self._advised >= advise_limit
        limited = self._guard.check_run_limit(self._matches_done) is RunLimitStatus.LIMIT_REACHED
        return {
            ADVISE_LIMIT: advise,
            LIMIT_REACHED: limited and not advise,
            MATCHES_REMAINING: not advise and not limited,
        }

    def _seed_for_next(self) -> int:
        index = self._matches_done
        chosen = self._request_seeds
        if chosen is not None and index < len(chosen):
            return chosen[index]
        configured = self._config.session.seeds
        if configured is not None and index < len(configured):
            return configured[index]
        return self._config.session.seed_start + index

    def _fallback_result(self, reason: MatchEndReason) -> MatchResult:
        built = incomplete_match(
            match_id=self._match_id or f"{self._session_id}_m{self._match_index:02d}",
            session_id=self._session_id,
            index=max(self._match_index, 1),
            mode=self._config.adapter.type,
            seed=self._match_seed,
            started_at=self._started_at or self._clock().isoformat(),
            ended_at=self._clock().isoformat(),
            state=self._last_state,
            errors_count=self._errors,
            recoveries_count=self._match_recoveries,
        )
        return built.model_copy(update={"status": "COMPLETE", "match_end_reason": reason})


def _surrender_executed(
    intents: tuple[ActionIntent, ...], results: tuple[ActionResult, ...]
) -> bool:
    by_id = {item.intent_id: item for item in results}
    return any(
        intent.params.type is ActionType.SURRENDER
        and (got := by_id.get(intent.intent_id)) is not None
        and got.status == "EXECUTED"
        for intent in intents
    )


def _tick(source: GameSource) -> None:
    tick = getattr(source, "tick", None)
    if callable(tick):
        tick()


def _pull_result(source: GameSource) -> MatchResult | None:
    method = getattr(source, "match_result", None)
    value = method() if callable(method) else None
    return value if isinstance(value, MatchResult) else None

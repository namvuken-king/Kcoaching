"""Build an INCOMPLETE MatchResult when STOP arrives before the match is recorded."""

from tft_automation.shared.enums import MatchEndReason, Mode
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.results import MatchResult


def incomplete_match(
    *,
    match_id: str,
    session_id: str,
    index: int,
    mode: Mode,
    seed: int | None,
    started_at: str,
    ended_at: str,
    state: GameState | None,
    errors_count: int,
    recoveries_count: int,
) -> MatchResult:
    stage = None if state is None or state.stage is None else state.stage.label
    hp = None if state is None else state.hp
    return MatchResult(
        match_id=match_id,
        session_id=session_id,
        index=index,
        mode=mode,
        seed=seed,
        clip_id=None,
        started_at=started_at,
        ended_at=ended_at,
        duration_s=0,
        status="INCOMPLETE",
        match_end_reason=MatchEndReason.STOPPED,
        placement=None,
        hp_final=hp,
        final_stage=stage,
        actions={},
        rejected_intents=0,
        errors_count=errors_count,
        recoveries_count=recoveries_count,
        augments_chosen=(),
        gold_spent=None,
        timeline=(),
        recognition=None,
    )

"""Build a MatchResult from a finished match. Timestamps come from the virtual clock."""

from tft_automation.shared.enums import ActionType, Mode
from tft_automation.shared.models.results import MatchResult, RoundMilestone
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.state import MatchState
from tft_automation.simulator.support import agent, stage_label


def build_result(state: MatchState, ctx: SimContext) -> MatchResult | None:
    if not state.ended or state.end_reason is None:
        return None
    actions = {ActionType(key): value for key, value in state.actions.items()}
    timeline = tuple(
        RoundMilestone(
            stage=row.stage,
            kind=row.kind,
            detail=row.detail,
            tick=row.tick,
            ts=ctx.clock.iso_at(row.tick),
            derived=False,
        )
        for row in state.timeline
    )
    player = agent(state)
    return MatchResult(
        match_id=state.match_id,
        session_id=state.session_id,
        index=state.index,
        mode=Mode.SIMULATOR,
        seed=state.seed,
        clip_id=None,
        started_at=ctx.clock.iso_at(0),
        ended_at=ctx.clock.iso_at(state.tick),
        duration_s=state.tick / ctx.tick_rate_hz,
        status="COMPLETE",
        match_end_reason=state.end_reason,
        placement=player.placement,
        hp_final=player.hp,
        final_stage=stage_label(state, ctx),
        actions=actions,
        rejected_intents=0,
        errors_count=0,
        recoveries_count=0,
        augments_chosen=tuple(player.augments),
        gold_spent=state.gold_spent,
        timeline=timeline,
        recognition=None,
    )

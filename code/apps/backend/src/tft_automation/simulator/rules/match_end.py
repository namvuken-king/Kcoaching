"""Elimination, surrender, and end-of-schedule ranking."""

from tft_automation.shared.enums import ActionType, MatchEndReason, MilestoneKind, Phase
from tft_automation.shared.stage import compare_stage_labels
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.outcome import Attempt, accept, reject, require_phase
from tft_automation.simulator.state import MatchState
from tft_automation.simulator.support import add_milestone, agent, note_action, stage_label

_PLAY = ("PLAN", "ITEM", "AUGMENT", "CAROUSEL", "COMBAT")


def assign_placements(state: MatchState) -> None:
    dead = [player for player in state.players if not player.alive and player.placement is None]
    if not dead:
        return
    survivors = sum(1 for player in state.players if player.alive)
    dead.sort(key=lambda player: -player.index)
    place = survivors + len(dead)
    for player in dead:
        player.placement = place
        place -= 1


def check_end(state: MatchState, ctx: SimContext) -> None:
    if state.ended:
        return
    if not agent(state).alive:
        conclude(state, ctx, MatchEndReason.ELIMINATED)
        return
    alive = [player for player in state.players if player.alive]
    if len(alive) == 1:
        agent(state).placement = 1
        conclude(state, ctx, MatchEndReason.VICTORY)


def conclude(state: MatchState, ctx: SimContext, reason: MatchEndReason) -> None:
    if state.ended:
        return
    state.ended = True
    state.end_reason = reason
    state.internal = "DONE"
    state.phase = Phase.GAME_OVER
    state.ticks_left = 0
    state.offers.clear()
    state.carousel.clear()
    state.item_choices.clear()
    add_milestone(
        state,
        ctx,
        MilestoneKind.MATCH_END,
        {"reason": reason.value, "placement": agent(state).placement},
    )
    ctx.signals.push("MATCH_ENDED")


def rank_remaining(state: MatchState, ctx: SimContext) -> None:
    """Schedule finished. Remaining players are ordered by HP, then index."""
    if state.ended:
        return
    alive = [player for player in state.players if player.alive and player.placement is None]
    alive.sort(key=lambda player: (-player.hp, player.index))
    for offset, player in enumerate(alive, start=1):
        player.placement = offset
    reason = MatchEndReason.VICTORY if agent(state).placement == 1 else MatchEndReason.ELIMINATED
    conclude(state, ctx, reason)


def surrender(state: MatchState, ctx: SimContext) -> Attempt:
    blocked = require_phase(state, *_PLAY)
    if blocked is not None:
        return blocked
    label = stage_label(state, ctx)
    if label is None or ctx.surrender_at is None:
        return reject("surrender is not available")
    if compare_stage_labels(label, ctx.surrender_at) < 0:
        return reject("stage is before surrender_at_stage")
    alive = sum(1 for player in state.players if player.alive)
    agent(state).placement = alive
    add_milestone(state, ctx, MilestoneKind.SURRENDER, {"placement": alive})
    note_action(state, ActionType.SURRENDER)
    conclude(state, ctx, MatchEndReason.SURRENDERED)
    return accept()

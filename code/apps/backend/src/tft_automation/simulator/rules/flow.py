"""Phase clock. Durations are tick counts taken from simulator.* and economy_rules."""

from tft_automation.shared.enums import ActionType, MilestoneKind, Phase
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.outcome import Attempt, accept, require_phase
from tft_automation.simulator.rules.combat import resolve_round
from tft_automation.simulator.rules.economy import grant_agent_income
from tft_automation.simulator.rules.match_end import assign_placements, check_end, rank_remaining
from tft_automation.simulator.rules.offers import (
    apply_augment,
    apply_carousel,
    apply_item,
    prepare_augments,
    prepare_carousel,
    prepare_items,
)
from tft_automation.simulator.rules.shop import open_shop
from tft_automation.simulator.state import ItemState, MatchState
from tft_automation.simulator.support import (
    add_milestone,
    current_round,
    fresh_item_id,
    note_action,
)


def boot_phase(state: MatchState, ctx: SimContext) -> None:
    if ctx.queue_ticks > 0:
        state.internal = "QUEUE"
        state.phase = Phase.LOBBY
        state.ticks_left = ctx.queue_ticks
        return
    ctx.signals.push("MATCH_FOUND")
    if ctx.load_ticks > 0:
        state.internal = "LOAD"
        state.phase = Phase.LOADING
        state.ticks_left = ctx.load_ticks
        return
    ctx.signals.push("MATCH_LOADED")
    enter_round(state, ctx, 0)


def step(state: MatchState, ctx: SimContext) -> None:
    if state.ended:
        return
    if state.internal == "QUEUE":
        state.ticks_left -= 1
        if state.ticks_left <= 0:
            _leave_queue(state, ctx)
        return
    if state.internal == "LOAD":
        state.ticks_left -= 1
        if state.ticks_left <= 0:
            _leave_load(state, ctx)
        return
    state.ticks_left -= 1
    if state.ticks_left <= 0:
        _timeout(state, ctx)


def enter_round(state: MatchState, ctx: SimContext, index: int) -> None:
    schedule = ctx.catalog.round_schedule()
    if index >= len(schedule):
        rank_remaining(state, ctx)
        return
    state.round_index = index
    state.item_select_done = False
    rnd = schedule[index]
    grant_agent_income(state, ctx)
    for item_id in rnd.component_drops:
        state.items.append(ItemState(fresh_item_id(state), item_id, None))
    state.offers.clear()
    state.carousel.clear()
    state.item_choices.clear()
    if rnd.kind == "CAROUSEL":
        prepare_carousel(state, ctx)
        state.internal = "CAROUSEL"
        state.phase = Phase.CAROUSEL
        state.ticks_left = ctx.carousel_ticks
        return
    if rnd.augment and prepare_augments(state, ctx, rnd.augment_tier):
        state.internal = "AUGMENT"
        state.phase = Phase.AUGMENT_SELECT
        state.ticks_left = ctx.augment_ticks
        return
    open_planning(state, ctx)


def open_planning(state: MatchState, ctx: SimContext) -> None:
    rnd = current_round(state, ctx)
    wants_item = rnd is not None and rnd.item_select and not state.item_select_done
    if wants_item and prepare_items(state, ctx):
        state.internal = "ITEM"
        state.phase = Phase.PLANNING
        state.ticks_left = ctx.item_ticks
        return
    open_shop(state, ctx)
    state.internal = "PLAN"
    state.phase = Phase.PLANNING
    state.ticks_left = ctx.planning_ticks


def select_augment(state: MatchState, ctx: SimContext, index: int) -> Attempt:
    blocked = require_phase(state, "AUGMENT")
    if blocked is not None:
        return blocked
    attempt = apply_augment(state, ctx, index)
    if attempt.ok:
        open_planning(state, ctx)
    return attempt


def pick_carousel(state: MatchState, ctx: SimContext, index: int) -> Attempt:
    blocked = require_phase(state, "CAROUSEL")
    if blocked is not None:
        return blocked
    attempt = apply_carousel(state, ctx, index)
    if attempt.ok:
        enter_round(state, ctx, state.round_index + 1)
    return attempt


def pick_item(state: MatchState, ctx: SimContext, index: int) -> Attempt:
    blocked = require_phase(state, "ITEM")
    if blocked is not None:
        return blocked
    attempt = apply_item(state, ctx, index)
    if attempt.ok:
        state.item_select_done = True
        open_planning(state, ctx)
    return attempt


def noop(state: MatchState, ctx: SimContext) -> Attempt:
    del ctx
    note_action(state, ActionType.NOOP)
    return accept()


def _leave_queue(state: MatchState, ctx: SimContext) -> None:
    ctx.signals.push("MATCH_FOUND")
    if ctx.load_ticks <= 0:
        ctx.signals.push("MATCH_LOADED")
        enter_round(state, ctx, 0)
        return
    state.internal = "LOAD"
    state.phase = Phase.LOADING
    state.ticks_left = ctx.load_ticks


def _leave_load(state: MatchState, ctx: SimContext) -> None:
    ctx.signals.push("MATCH_LOADED")
    enter_round(state, ctx, 0)


def _timeout(state: MatchState, ctx: SimContext) -> None:
    if state.internal == "CAROUSEL":
        if state.carousel:
            apply_carousel(state, ctx, ctx.rng.randrange(len(state.carousel)))
        enter_round(state, ctx, state.round_index + 1)
        return
    if state.internal == "AUGMENT":
        if state.offers:
            apply_augment(state, ctx, ctx.rng.randrange(len(state.offers)))
        open_planning(state, ctx)
        return
    if state.internal == "ITEM":
        if state.item_choices:
            apply_item(state, ctx, ctx.rng.randrange(len(state.item_choices)))
        state.item_select_done = True
        open_planning(state, ctx)
        return
    if state.internal == "PLAN":
        _begin_combat(state, ctx)
        return
    if state.internal == "COMBAT":
        enter_round(state, ctx, state.round_index + 1)


def _begin_combat(state: MatchState, ctx: SimContext) -> None:
    won = resolve_round(state, ctx)
    assign_placements(state)
    add_milestone(state, ctx, MilestoneKind.ROUND_RESULT, {"won": won})
    check_end(state, ctx)
    if state.ended:
        return
    state.internal = "COMBAT"
    state.phase = Phase.COMBAT
    state.ticks_left = ctx.combat_ticks

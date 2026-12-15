"""Income, interest, streak gold, and XP. Numbers come from economy_rules."""

from tft_automation.shared.contracts.catalog import EconomyRules
from tft_automation.shared.enums import MilestoneKind
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.state import MatchState, PlayerState
from tft_automation.simulator.support import add_milestone, agent


def income_amount(gold: int, streak: int, rules: EconomyRules) -> int:
    """Interest is taken on gold held before this round's income is added."""
    interest = 0
    if rules.interest_step > 0 and rules.interest_gold > 0:
        steps = gold // rules.interest_step
        if rules.interest_cap > 0:
            steps = min(steps, rules.interest_cap)
        interest = steps * rules.interest_gold
    streak_pay = 0
    if streak != 0 and rules.streak_gold:
        index = min(abs(streak), len(rules.streak_gold)) - 1
        streak_pay = rules.streak_gold[max(index, 0)]
    return rules.base_income + interest + streak_pay


def grant_agent_income(state: MatchState, ctx: SimContext) -> int:
    rules = ctx.catalog.economy_rules()
    player = agent(state)
    gained = income_amount(player.gold, player.streak, rules)
    player.gold += gained
    return gained


def grant_xp(state: MatchState, ctx: SimContext, player: PlayerState, amount: int) -> None:
    rules = ctx.catalog.economy_rules()
    player.xp += amount
    while player.level < rules.level_max and player.xp >= rules.xp_to_next[player.level]:
        player.xp -= rules.xp_to_next[player.level]
        player.level += 1
        if player.index == 0:
            add_milestone(state, ctx, MilestoneKind.LEVEL_UP, {"level": player.level})
    if player.level >= rules.level_max:
        player.xp = 0

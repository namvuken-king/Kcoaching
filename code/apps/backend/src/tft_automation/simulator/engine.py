"""Match engine. One Rng and one Clock. Randomness does not escape this object."""

from collections.abc import Callable

from tft_automation.config.schema_app import AppConfig
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.enums import ErrorClass, ErrorCode, Phase
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.results import MatchResult
from tft_automation.simulator.clock import Clock
from tft_automation.simulator.context import SignalQueue, SimContext
from tft_automation.simulator.invariants import collect_problems
from tft_automation.simulator.logutil import SimLog
from tft_automation.simulator.project import build_state
from tft_automation.simulator.resultbuild import build_result
from tft_automation.simulator.rng import Rng
from tft_automation.simulator.rules.flow import boot_phase, step
from tft_automation.simulator.state import MatchState, PlayerState, ShopEntry
from tft_automation.simulator.support import agent


class MatchEngine:
    """Tick-driven match. ``fault`` is already filtered to the test environment."""

    def __init__(self, state: MatchState, context: SimContext, fault: str | None) -> None:
        self.state = state
        self.context = context
        self.fault = fault
        boot_phase(state, context)
        self.check()

    def tick(self, count: int = 1) -> None:
        for _ in range(count):
            self._one()

    def check(self) -> None:
        problems = collect_problems(self.state, self.context)
        if problems:
            raise TftError(
                ErrorCode.SIM_INVARIANT_BROKEN,
                ErrorClass.FATAL,
                {"problems": tuple(problems)},
                message=problems[0],
            )

    def game_state(self, *, weak: bool) -> GameState:
        self.check()
        return build_state(self.state, self.context, weak=weak)

    def result(self) -> MatchResult | None:
        return build_result(self.state, self.context)

    def _one(self) -> None:
        if self.fault == "frozen_state":
            self.check()
            return
        if self.state.ended:
            return
        self.context.clock.advance()
        self.state.tick = self.context.clock.tick
        step(self.state, self.context)
        if self.fault == "break_invariant":
            agent(self.state).gold = -1
        self.check()


def open_engine(
    config: AppConfig,
    catalog: LocalCatalog,
    *,
    session_id: str,
    match_id: str,
    index: int,
    seed: int,
    log: SimLog,
    sleeper: Callable[[float], None] | None,
    fault: str | None,
    signals: SignalQueue,
) -> MatchEngine:
    """Build players, the pool, and the clock from config plus the loaded set."""
    sim = config.simulator
    rules = catalog.economy_rules()
    rate = sim.tick_rate_hz
    context = SimContext(
        catalog=catalog,
        combat=sim.combat,
        tick_rate_hz=rate,
        queue_ticks=sim.queue_ticks,
        load_ticks=sim.load_ticks,
        planning_ticks=sim.planning_seconds * rate,
        combat_ticks=sim.combat_seconds * rate,
        carousel_ticks=sim.carousel_seconds * rate,
        augment_ticks=sim.augment_select_seconds * rate,
        item_ticks=rules.item_select_seconds * rate,
        offer_count=sim.augment_offer_count,
        noise_pct=sim.combat.noise_pct,
        surrender_at=config.scenario.surrender_at_stage,
        bot_count=sim.bot_count,
        rng=Rng(seed),
        clock=Clock(
            tick_rate_hz=rate,
            clock_mode=sim.clock_mode,
            speed_multiplier=sim.speed_multiplier,
            sleeper=sleeper,
        ),
        log=log,
        signals=signals,
    )
    players = [
        PlayerState(
            index=index_i,
            hp=rules.start_hp,
            gold=rules.start_gold if index_i == 0 else 0,
            level=rules.start_level,
            xp=0,
            streak=0,
            units=[],
            alive=True,
            placement=None,
            augments=[],
            power_bonus=0.0,
        )
        for index_i in range(sim.bot_count + 1)
    ]
    state = MatchState(
        session_id=session_id,
        match_id=match_id,
        index=index,
        seed=seed,
        tick=0,
        internal="QUEUE",
        phase=Phase.LOBBY,
        round_index=0,
        ticks_left=0,
        item_select_done=False,
        shop=[ShopEntry(None, 0) for _ in range(rules.shop_size)],
        offers=[],
        carousel=[],
        item_choices=[],
        players=players,
        pool={champ.id: rules.pool_by_cost[champ.cost] for champ in catalog.champions()},
        costs={champ.id: champ.cost for champ in catalog.champions()},
        items=[],
        next_unit=0,
        next_item=0,
    )
    return MatchEngine(state, context, fault)

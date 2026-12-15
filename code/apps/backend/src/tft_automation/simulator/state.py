"""Mutable match state. Published models stay frozen; this module is internal."""

from dataclasses import dataclass, field
from typing import Any

from tft_automation.shared.enums import MatchEndReason, MilestoneKind, Phase


@dataclass
class UnitState:
    unit_id: str
    champion_id: str
    star: int
    zone: str
    row: str
    col: int
    bench_index: int


@dataclass
class ItemState:
    instance_id: str
    item_id: str
    holder_unit_id: str | None


@dataclass
class PlayerState:
    index: int
    hp: int
    gold: int
    level: int
    xp: int
    streak: int
    units: list[UnitState]
    alive: bool
    placement: int | None
    augments: list[str]
    power_bonus: float


@dataclass
class ShopEntry:
    champion_id: str | None
    cost: int


@dataclass
class CarouselEntry:
    champion_id: str | None
    item_id: str | None


@dataclass
class PendingMilestone:
    stage: str
    kind: MilestoneKind
    detail: dict[str, Any]
    tick: int


@dataclass
class MatchState:
    session_id: str
    match_id: str
    index: int
    seed: int
    tick: int
    internal: str
    phase: Phase
    round_index: int
    ticks_left: int
    item_select_done: bool
    shop: list[ShopEntry]
    offers: list[str]
    carousel: list[CarouselEntry]
    item_choices: list[str]
    players: list[PlayerState]
    pool: dict[str, int]
    costs: dict[str, int]
    items: list[ItemState]
    next_unit: int
    next_item: int
    actions: dict[str, int] = field(default_factory=dict)
    gold_spent: int = 0
    timeline: list[PendingMilestone] = field(default_factory=list)
    end_reason: MatchEndReason | None = None
    ended: bool = False

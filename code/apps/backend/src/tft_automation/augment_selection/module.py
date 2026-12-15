"""Pure augment selection. The score weights live in the scenario.

TODO(OQ-04): score = w_priority·priority + w_tier·tier + w_comp·comp_fit is illustrative.
"""

import math

from tft_automation.shared.contracts.protocols import CatalogReader, DecisionContext
from tft_automation.shared.contracts.wiring import DecisionResult, Diagnostic
from tft_automation.shared.decisions import (
    intent_ttl,
    make_intent,
    mapping,
    noop_result,
    priority_table,
    section,
    string_list,
    target_units,
    weak_keys,
)
from tft_automation.shared.enums import ActionType, SourceModule
from tft_automation.shared.models.actions import SelectAugmentParams
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.units import AugmentOffer

_MODULE = SourceModule.AUGMENT_SELECTION


class AugmentSelection:
    """Choose one offered augment, or NOOP when an offer cannot be read."""

    @property
    def id(self) -> SourceModule:
        return _MODULE

    def decide(self, state: GameState, ctx: DecisionContext) -> DecisionResult:
        offers = state.offered_augments
        if not offers:
            return DecisionResult()
        if _unreadable(state, offers):
            return noop_result(
                state,
                self.id,
                ctx,
                "AUGMENT_UNREADABLE",
                fields=("offered_augments",),
            )
        resolved = _resolve(offers, ctx.catalog)
        if resolved is None:
            return noop_result(state, self.id, ctx, "AUGMENT_UNKNOWN")
        rules = section(ctx, "augments")
        weights = mapping(rules.get("weights"))
        tier_scores = mapping(rules.get("tier_scores"))
        priority = string_list(rules.get("priority_list"))
        tags = mapping(rules.get("comp_tags"))
        w_priority = _float(weights.get("priority"))
        w_tier = _float(weights.get("tier"))
        w_comp = _float(weights.get("comp_fit"))
        rows: list[dict[str, float | int]] = []
        chosen: tuple[int, dict[str, float]] | None = None
        for index, augment_id, tier in resolved:
            priority_score = _priority_score(augment_id, priority)
            tier_score = _float(tier_scores.get(tier))
            comp = _comp_fit(augment_id, tags, target_units(ctx), state, ctx.catalog)
            total = w_priority * priority_score + w_tier * tier_score + w_comp * comp
            parts = {
                "priority": priority_score,
                "tier": tier_score,
                "comp_fit": comp,
                "total": total,
            }
            rows.append({"index": index, **parts})
            better = chosen is None or _better(total, chosen[1]["total"])
            tied = (
                chosen is not None
                and _tied(total, chosen[1]["total"])
                and _prefer_lower_index(rules)
                and index < chosen[0]
            )
            if better or tied:
                chosen = (index, parts)
        assert chosen is not None
        best_index, best_parts = chosen
        intent = make_intent(
            state,
            self.id,
            SelectAugmentParams(type=ActionType.SELECT_AUGMENT, index=best_index),
            "AUGMENT_SCORE",
            priority_table(ctx),
            intent_ttl(ctx),
            0,
            scores=best_parts,
        )
        diagnostic = Diagnostic(
            code="AUGMENT_SCORES",
            level="INFO",
            detail={"chosen": best_index, "scores": rows},
        )
        return DecisionResult(intents=(intent,), diagnostics=(diagnostic,))


def _unreadable(state: GameState, offers: tuple[AugmentOffer, ...]) -> bool:
    if weak_keys(state, "offered_augments", "augments"):
        return True
    for offer in offers:
        if offer.augment_id is None or weak_keys(state, f"offered_augments.{offer.index}"):
            return True
    return False


def _resolve(
    offers: tuple[AugmentOffer, ...],
    catalog: CatalogReader,
) -> list[tuple[int, str, str]] | None:
    resolved: list[tuple[int, str, str]] = []
    for offer in offers:
        if offer.augment_id is None:
            return None
        found = catalog.augment(offer.augment_id)
        if found is None:
            return None
        resolved.append((offer.index, found.id, found.tier))
    return resolved


def _priority_score(augment_id: str, priority: tuple[str, ...]) -> float:
    if not priority or augment_id not in priority:
        return 0.0
    return (len(priority) - priority.index(augment_id)) / len(priority)


def _comp_fit(
    augment_id: str,
    tags: dict[str, object],
    units: tuple[str, ...],
    state: GameState,
    catalog: CatalogReader,
) -> float:
    names = string_list(tags.get(augment_id))
    if not names:
        return 0.0
    relevant = set(units)
    for champion_id in list(relevant):
        champ = catalog.champion(champion_id)
        if champ is not None:
            relevant.update(champ.traits)
    for unit in state.board:
        relevant.add(unit.champion_id)
        champ = catalog.champion(unit.champion_id)
        if champ is not None:
            relevant.update(champ.traits)
    for item in state.items:
        relevant.add(item.item_id)
    hits = sum(1 for tag in names if tag in relevant)
    return hits / len(names)


def _better(total: float, best: float) -> bool:
    return total > best and not math.isclose(total, best)


def _tied(total: float, best: float) -> bool:
    return math.isclose(total, best)


def _prefer_lower_index(rules: dict[str, object]) -> bool:
    tie = rules.get("tie_break")
    return tie is None or tie == "lowest_index"


def _float(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return 0.0
    return float(value)

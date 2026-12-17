"""Pure helpers used by StepOps."""

from tft_automation.shared.contracts.protocols import GameSource
from tft_automation.shared.enums import ActionType
from tft_automation.shared.models.actions import ActionIntent, ActionResult
from tft_automation.shared.models.results import MatchResult


def surrender_executed(
    intents: tuple[ActionIntent, ...], results: tuple[ActionResult, ...]
) -> bool:
    by_id = {item.intent_id: item for item in results}
    return any(
        intent.params.type is ActionType.SURRENDER
        and (got := by_id.get(intent.intent_id)) is not None
        and got.status == "EXECUTED"
        for intent in intents
    )


def tick_source(source: GameSource) -> None:
    tick = getattr(source, "tick", None)
    if callable(tick):
        tick()


def pull_result(source: GameSource) -> MatchResult | None:
    method = getattr(source, "match_result", None)
    value = method() if callable(method) else None
    return value if isinstance(value, MatchResult) else None

"""Action attempt. Rejection uses the shared intent error codes."""

from dataclasses import dataclass

from tft_automation.shared.enums import ErrorCode
from tft_automation.simulator.state import MatchState


@dataclass(frozen=True)
class Attempt:
    ok: bool
    detail: str
    error_code: ErrorCode | None = None
    gold_delta: int = 0


def accept(gold_delta: int = 0, detail: str = "ok") -> Attempt:
    return Attempt(True, detail, None, gold_delta)


def reject(
    detail: str,
    code: ErrorCode = ErrorCode.INTENT_REJECTED_PRECONDITION,
) -> Attempt:
    return Attempt(False, detail, code, 0)


def require_phase(state: MatchState, *allowed: str) -> Attempt | None:
    if state.ended:
        return reject("match is over")
    if state.internal not in allowed:
        return reject(f"action is not legal in {state.internal}")
    return None

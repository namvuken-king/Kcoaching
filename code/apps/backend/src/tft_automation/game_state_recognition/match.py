"""Score one crop against a template set and apply the no-guess thresholds (R-05)."""

from dataclasses import dataclass
from typing import Any

from tft_automation.game_state_recognition.ncc import clamp01, normalized_cross_correlation
from tft_automation.game_state_recognition.pixels import resize_nearest


@dataclass(frozen=True)
class RawRead:
    """One region before it becomes a FieldReading. ``matched`` keeps the winner id."""

    value: str | None
    confidence: float
    second_best: str | None
    margin: float
    weak: bool
    matched: str | None


def best_template(
    crop: Any,
    templates: dict[str, Any],
    candidates: tuple[str, ...],
) -> tuple[str | None, float, str | None, float]:
    """Return winner id, confidence, runner-up id, and margin. Missing templates are skipped."""
    scores: list[tuple[float, str]] = []
    for template_id in candidates:
        template = templates.get(template_id)
        if template is None:
            continue
        height, width = template.shape
        resized = resize_nearest(crop, int(width), int(height))
        scores.append((normalized_cross_correlation(resized, template), template_id))
    if not scores:
        return None, 0.0, None, 0.0
    scores.sort(key=lambda item: item[0], reverse=True)
    best_score, best_id = scores[0]
    second_id = None if len(scores) == 1 else scores[1][1]
    second_score = 0.0 if second_id is None else scores[1][0]
    confidence = clamp01(best_score)
    margin = 1.0 if second_id is None else clamp01(confidence - clamp01(second_score))
    return best_id, confidence, second_id, margin


def apply_threshold(
    winner: str | None,
    confidence: float,
    second: str | None,
    margin: float,
    *,
    min_confidence: float,
    min_margin: float,
    empty_id: str,
    reject_ids: frozenset[str],
) -> RawRead:
    """Weak when confidence, margin, or a reject class fails. Empty is a real null."""
    matched = winner
    low = confidence < min_confidence or margin < min_margin or winner is None
    rejected = winner in reject_ids
    if low or rejected:
        return RawRead(None, confidence, second, margin, True, matched)
    if winner == empty_id:
        return RawRead(None, confidence, second, margin, False, matched)
    return RawRead(winner, confidence, second, margin, False, matched)

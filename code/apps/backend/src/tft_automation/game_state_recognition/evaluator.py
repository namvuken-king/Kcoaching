"""Field-wise accuracy against labels. Targets are read from quality.accuracy.* (RV-06)."""

from typing import Any

from tft_automation.config.schema_recognition import AccuracyConfig
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.labels import LabeledState
from tft_automation.shared.models.units import BoardPos

_KEYS = (
    "stage_round",
    "gold_hp_level",
    "shop_champion",
    "augment_name",
    "board_position",
    "item",
    "phase",
)


def compare_state(pred: GameState, truth: LabeledState) -> dict[str, float]:
    """Exact-match scores in 0..1 for one frame."""
    stage = None if pred.stage is None else pred.stage.label
    numbers = (
        _eq(pred.gold, truth.gold) + _eq(pred.hp, truth.hp) + _eq(pred.level, truth.level)
    ) / 3
    return {
        "stage_round": _eq(stage, truth.stage),
        "gold_hp_level": numbers,
        "shop_champion": _slots(
            tuple(None if slot is None else slot.champion_id for slot in pred.shop),
            truth.shop,
        ),
        "augment_name": _slots(
            tuple(offer.augment_id for offer in pred.offered_augments),
            truth.augments,
        ),
        "board_position": _eq(_board(pred), dict(truth.board)),
        "item": _eq(_items(pred), tuple(sorted(truth.items))),
        "phase": _eq(pred.phase.value, truth.phase.value),
    }


def aggregate(
    scores: list[dict[str, float]],
    *,
    weak_rates: list[float],
    latencies_ms: list[float],
    targets: AccuracyConfig,
    frame_count: int,
    dataset_kind: str,
) -> dict[str, Any]:
    """Mean scores, weak rate, latency, and the gap to the configured targets."""
    accuracy = {key: _mean([row[key] for row in scores]) for key in _KEYS}
    weak_rate = _mean(weak_rates)
    gaps = _gaps(accuracy, weak_rate, targets)
    real = dataset_kind == "real" and frame_count >= 500
    met = real and not gaps
    return {
        "frames": frame_count,
        "dataset_kind": dataset_kind,
        "accuracy": accuracy,
        "weak_rate": weak_rate,
        "latency_ms_p50": _percentile(latencies_ms, 50),
        "latency_ms_p95": _percentile(latencies_ms, 95),
        "targets": _target_map(targets),
        "gaps": gaps,
        "nfr05_met": met,
        "engine": "template_ncc",
        "gap_plan": _plan(met, frame_count, dataset_kind),
    }


def gate_drop(
    report: dict[str, Any],
    baseline: dict[str, Any],
    *,
    max_drop: float,
) -> list[str]:
    """Fail when a shared accuracy key falls more than ``max_drop`` below the baseline."""
    current = report.get("accuracy")
    previous = baseline.get("accuracy")
    if not isinstance(current, dict) or not isinstance(previous, dict):
        return ["accuracy block missing"]
    failures: list[str] = []
    for key, base in previous.items():
        if not isinstance(base, int | float) or key not in current:
            continue
        score = current[key]
        if isinstance(score, int | float) and float(score) < float(base) - max_drop:
            failures.append(f"{key} {score:.4f} < baseline {float(base):.4f} - {max_drop}")
    return failures


def _gaps(
    accuracy: dict[str, float],
    weak_rate: float,
    targets: AccuracyConfig,
) -> dict[str, float]:
    wanted = _target_map(targets)
    gaps: dict[str, float] = {}
    for key, target in wanted.items():
        if key == "max_weak_rate":
            if weak_rate > target:
                gaps[key] = round(weak_rate - target, 6)
            continue
        score = accuracy.get(key)
        if score is not None and score < target:
            gaps[key] = round(target - score, 6)
    return gaps


def _target_map(targets: AccuracyConfig) -> dict[str, float]:
    return {
        "stage_round": targets.stage_round,
        "gold_hp_level": targets.gold_hp_level,
        "shop_champion": targets.shop_champion,
        "augment_name": targets.augment_name,
        "board_position": targets.board_position,
        "item": targets.item,
        "phase": targets.gold_hp_level,
        "max_weak_rate": targets.max_weak_rate,
    }


def _plan(met: bool, frame_count: int, kind: str) -> str:
    if met:
        return "NFR-05 met on a real held-out set of at least 500 self-labeled frames."
    return (
        f"NFR-05/B-03 gap ({kind}, {frame_count} frames). "
        "Plan: (1) capture ≥500 self-recorded frames via local clip_recorder "
        "(opt-in; privacy.store_frames) across stages 1-5 and phases "
        "PLANNING/AUGMENT_SELECT/COMBAT/CAROUSEL; (2) label with CLI label_frames "
        "+ ≥10% cross-check; (3) split 70/30 train/test, never tune on test; "
        "(4) metrics = quality.accuracy.* (stage/gold/shop/augment/board/item/phase) "
        "+ weak_rate + latency p95; (5) gate vs benchmarks/baseline.json (max 1pp drop); "
        "(6) step-2 ONNX only if template NCC stays below thresholds — self-trained only, "
        "never CoachingTFT models/data. See docs/AUDIT_P1_P5.md Nợ P5 / NFR-05."
    )


def _board(state: GameState) -> dict[str, str]:
    found: dict[str, str] = {}
    for unit in state.board:
        position = unit.position
        if isinstance(position, BoardPos):
            found[f"{position.row}{position.col}"] = unit.champion_id
    return found


def _items(state: GameState) -> tuple[str, ...]:
    return tuple(sorted(item.item_id for item in state.items))


def _slots(pred: tuple[str | None, ...], truth: tuple[str | None, ...]) -> float:
    if not truth and not pred:
        return 1.0
    width = max(len(pred), len(truth))
    if width == 0:
        return 1.0
    hits = 0
    for index in range(width):
        left = pred[index] if index < len(pred) else None
        right = truth[index] if index < len(truth) else None
        if left == right:
            hits += 1
    return hits / width


def _eq(left: object, right: object) -> float:
    return 1.0 if left == right else 0.0


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 6)


def _percentile(values: list[float], percent: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = round((percent / 100) * (len(ordered) - 1))
    index = min(max(index, 0), len(ordered) - 1)
    return round(ordered[index], 6)

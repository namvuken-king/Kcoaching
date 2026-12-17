"""Run recognition over a labeled replay directory and write the accuracy report.

NFR-05 stays unmet until the set is real and has at least 500 self-labeled frames.
"""

import json
from pathlib import Path
from typing import Any

from tft_automation.game_state_recognition.evaluator import aggregate, compare_state, gate_drop
from tft_automation.game_state_recognition.labels import read_labels
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.shared.contracts.observation import Frame
from tft_automation.shared.models.labels import LabelRecord
from tft_automation.shared.raster import load_image

_DROP = 0.01


def evaluate_dataset(
    dataset: Path,
    recognizer: GameStateRecognizer,
    *,
    split: str,
    targets: Any,
) -> dict[str, Any]:
    """Recognize frames in ``split`` and aggregate field accuracy."""
    records = [row for row in read_labels(dataset / "labels.jsonl") if row.split == split]
    scores: list[dict[str, float]] = []
    weak_rates: list[float] = []
    latencies: list[float] = []
    need = max(1, int(recognizer._config.recognition.confirm_frames))
    for record in records:
        image = dataset / f"{record.frame_id}.png"
        if not image.is_file():
            continue
        with load_image(image) as handle:
            width, height = handle.size
        frame = Frame(
            frame_id=record.frame_id,
            ts="2026-01-01T00:00:00+00:00",
            width=width,
            height=height,
            data_ref=str(image),
        )
        output = _confirm(recognizer, frame, need)
        scores.append(compare_state(output.state, record.labeled_state))
        readings = output.state.readings
        weak_count = sum(item.weak for item in readings.values())
        weak_rates.append(0.0 if not readings else weak_count / len(readings))
        latencies.append(output.stats.latency_ms)
    kind = _kind(dataset / "meta.json")
    return aggregate(
        scores,
        weak_rates=weak_rates,
        latencies_ms=latencies,
        targets=targets,
        frame_count=len(scores),
        dataset_kind=kind,
    )


def write_report(report: dict[str, Any], dest: Path, baseline: dict[str, Any] | None) -> list[str]:
    """Write json and markdown. Return gate failures against the baseline."""
    dest.mkdir(parents=True, exist_ok=True)
    failures = [] if baseline is None else gate_drop(report, baseline, max_drop=_DROP)
    body = dict(report)
    body["baseline_gate"] = {"max_drop": _DROP, "failures": failures}
    (dest / "accuracy_report.json").write_text(
        json.dumps(body, indent=2) + "\n",
        encoding="utf-8",
    )
    (dest / "accuracy_report.md").write_text(_markdown(body), encoding="utf-8")
    return failures


def load_baseline(path: Path) -> dict[str, Any]:
    payload: Any = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        return {}
    return payload


def _confirm(
    recognizer: GameStateRecognizer,
    frame: Frame,
    need: int,
) -> Any:
    """Feed the same still ``need`` times so StateSmoother can publish strong values."""
    from tft_automation.game_state_recognition.output import RecognitionOutput

    prev = None
    output: RecognitionOutput | None = None
    for _ in range(need):
        output = recognizer.recognize(frame, prev, None)
        prev = output.state
    assert output is not None
    return output


def _kind(path: Path) -> str:
    if not path.is_file():
        return "unknown"
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return "unknown"
    kind = payload.get("kind") if isinstance(payload, dict) else None
    return kind if isinstance(kind, str) else "unknown"


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Recognition accuracy",
        "",
        f"Frames: {report.get('frames')} ({report.get('dataset_kind')}).",
        f"Engine: {report.get('engine')} (template path; OCR/ONNX unused).",
        f"NFR-05 met: {report.get('nfr05_met')}.",
        "",
        "| field | score | target | gap |",
        "|---|---:|---:|---:|",
    ]
    accuracy = report.get("accuracy")
    targets = report.get("targets")
    gaps = report.get("gaps")
    if isinstance(accuracy, dict) and isinstance(targets, dict) and isinstance(gaps, dict):
        for key, score in accuracy.items():
            target = targets.get(key, "")
            gap = gaps.get(key, 0)
            lines.append(f"| {key} | {score} | {target} | {gap} |")
    lines.extend(
        [
            "",
            "Weak rate: "
            + str(report.get("weak_rate"))
            + " (target max "
            + str(targets.get("max_weak_rate") if isinstance(targets, dict) else "")
            + ").",
            f"Latency p50/p95 ms: {report.get('latency_ms_p50')} / {report.get('latency_ms_p95')}.",
            "",
            str(report.get("gap_plan")),
            "",
        ]
    )
    return "\n".join(lines)


def records_for(dataset: Path, split: str) -> tuple[LabelRecord, ...]:
    return tuple(row for row in read_labels(dataset / "labels.jsonl") if row.split == split)

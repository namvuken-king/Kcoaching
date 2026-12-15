"""Normalized cross-correlation for template matching. No OpenCV.

Numpy is used when its native module loads. Otherwise the same formula runs in
pure Python so recognition still works when application control blocks the DLL.
"""

from typing import Any

from tft_automation.shared.raster import Raster

_NUMPY: Any = False


def clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def normalized_cross_correlation(left: Any, right: Any) -> float:
    """Return NCC in [-1, 1]. A flat crop scores 0 (it is not a match)."""
    sample = _values(left)
    template = _values(right)
    if len(sample) != len(template) or not sample:
        return 0.0
    numpy = _numpy()
    if numpy is not None:
        return _numpy_score(numpy, sample, template)
    return _pure_score(sample, template)


def _numpy() -> Any:
    global _NUMPY
    if _NUMPY is False:
        try:
            import numpy as np

            _NUMPY = np
        except ImportError:
            _NUMPY = None
    return _NUMPY


def _values(value: Any) -> list[float]:
    if isinstance(value, Raster):
        gray = value if value.mode == "L" else value.convert("L")
        return [float(item) for item in gray.data]
    numpy = _numpy()
    if numpy is not None:
        array = numpy.asarray(value, dtype=numpy.float64).ravel()
        return [float(item) for item in array]
    flat: list[float] = []
    for row in value:
        if isinstance(row, (int, float)):
            flat.append(float(row))
        else:
            flat.extend(float(item) for item in row)
    return flat


def _numpy_score(numpy: Any, sample: list[float], template: list[float]) -> float:
    left = numpy.asarray(sample, dtype=numpy.float64)
    right = numpy.asarray(template, dtype=numpy.float64)
    left = left - float(left.mean())
    right = right - float(right.mean())
    denom = float(numpy.linalg.norm(left) * numpy.linalg.norm(right))
    if denom < 1e-8:
        return 0.0
    return _clip(float(numpy.dot(left, right) / denom))


def _pure_score(sample: list[float], template: list[float]) -> float:
    count = len(sample)
    mean_left = sum(sample) / count
    mean_right = sum(template) / count
    dot = 0.0
    left_energy = 0.0
    right_energy = 0.0
    for left, right in zip(sample, template, strict=True):
        dx = left - mean_left
        dy = right - mean_right
        dot += dx * dy
        left_energy += dx * dx
        right_energy += dy * dy
    denom = (left_energy * right_energy) ** 0.5
    if denom < 1e-8:
        return 0.0
    return _clip(dot / denom)


def _clip(score: float) -> float:
    if score > 1.0:
        return 1.0
    if score < -1.0:
        return -1.0
    return score

"""Numeric stage comparison. ``3-10`` is after ``3-5`` (not lexicographic)."""

import re
from dataclasses import dataclass

_STAGE_RE = re.compile(r"^([1-9][0-9]*)-([1-9][0-9]*)$")


@dataclass(frozen=True, order=True)
class StagePoint:
    stage: int
    round: int

    @classmethod
    def parse(cls, label: str) -> "StagePoint":
        match = _STAGE_RE.fullmatch(label)
        if match is None:
            raise ValueError(f"stage label {label!r} is not <stage>-<round>")
        return cls(stage=int(match.group(1)), round=int(match.group(2)))

    @property
    def label(self) -> str:
        return f"{self.stage}-{self.round}"


def compare_stage_labels(left: str, right: str) -> int:
    """Return -1, 0, or 1 by numeric (stage, round) order."""
    first = StagePoint.parse(left)
    second = StagePoint.parse(right)
    if first < second:
        return -1
    if first > second:
        return 1
    return 0

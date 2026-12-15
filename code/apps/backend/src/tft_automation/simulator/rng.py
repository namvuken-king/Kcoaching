"""The only random stream in the simulator. Law code must not touch the random module."""

import random
from collections.abc import Sequence
from typing import TypeVar

_T = TypeVar("_T")


class Rng:
    """Deterministic stream owned by one match."""

    def __init__(self, seed: int) -> None:
        self._random = random.Random(seed)

    def random(self) -> float:
        return self._random.random()

    def uniform(self, low: float, high: float) -> float:
        return self._random.uniform(low, high)

    def randrange(self, stop: int) -> int:
        return self._random.randrange(stop)

    def choice(self, options: Sequence[_T]) -> _T:
        return self._random.choice(list(options))

    def shuffle(self, values: list[_T]) -> None:
        self._random.shuffle(values)

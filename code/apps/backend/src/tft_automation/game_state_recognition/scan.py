"""ScanScheduler builds a ScanPlan from phase, round_schedule, and scan timings (R-04)."""

from tft_automation.config.schema_recognition import RecognitionConfig
from tft_automation.shared.contracts.catalog import RoundDef
from tft_automation.shared.contracts.observation import ScanPlan
from tft_automation.shared.enums import Phase

_NUMBERS = ("gold", "hp", "level", "stage", "phase", "spectating")
_SHOPS = ("shop_0", "shop_1", "shop_2", "shop_3", "shop_4")
_BOARDS = ("board_A1", "board_B1", "board_C4")
_BENCH = ("bench_0", "bench_1", "bench_2")
_AUGMENTS = ("augment_0", "augment_1", "augment_2")
_CAROUSEL = ("carousel_0",)
_CHOICES = ("item_choice_0", "item_choice_1")
_ITEMS = ("item_0",)


class ScanScheduler:
    """Cadence and region set for one phase. Numbers come from recognition.scan.*."""

    def __init__(self, recognition: RecognitionConfig, rounds: tuple[RoundDef, ...]) -> None:
        self._scan = recognition.scan
        self._perf = recognition.perf
        self._rounds = {row.stage: row for row in rounds}
        self.profile = "normal"
        self._samples: list[float] = []

    def plan(self, phase: Phase, stage_label: str | None) -> ScanPlan:
        regions: list[str] = list(_NUMBERS)
        detectors = ["numbers", "phase"]
        row = None if stage_label is None else self._rounds.get(stage_label)
        low = self.profile == "low"
        if not low and phase is Phase.PLANNING:
            regions.extend(_SHOPS)
            regions.extend(_BOARDS)
            regions.extend(_BENCH)
            regions.extend(_ITEMS)
            detectors.extend(["shop", "board", "bench", "items"])
        core_round = row is None or row.augment
        if not low and phase is Phase.AUGMENT_SELECT and core_round:
            regions.extend(_AUGMENTS)
            detectors.append("augment")
        if not low and phase is Phase.CAROUSEL:
            regions.extend(_CAROUSEL)
            detectors.append("carousel")
        if row is not None and row.item_select and phase is Phase.PLANNING and not low:
            regions.extend(_CHOICES)
            detectors.append("item_choice")
        due = self._scan.relax_ms if low else self._due(phase)
        return ScanPlan(
            phase=phase,
            regions=tuple(dict.fromkeys(regions)),
            detectors=tuple(dict.fromkeys(detectors)),
            next_due_ms=due,
        )

    def note_latency(self, elapsed_ms: float) -> str | None:
        """Switch to low when the median inference time crosses the config threshold."""
        if not self._perf.auto_low_profile:
            return None
        self._samples.append(elapsed_ms)
        window = self._samples[-self._perf.auto_low_samples :]
        if len(window) < self._perf.auto_low_samples or self.profile == "low":
            return None
        ordered = sorted(window)
        median = ordered[len(ordered) // 2]
        if median > self._perf.auto_low_median_ms:
            self.profile = "low"
            return "low"
        return None

    def note_idle(self, idle_seconds: float) -> str | None:
        if self.profile != "low" or idle_seconds < self._perf.idle_release_seconds:
            return None
        self.profile = "normal"
        self._samples.clear()
        return "normal"

    def _due(self, phase: Phase) -> int:
        if phase is Phase.AUGMENT_SELECT:
            return self._scan.core_cards_ms
        if phase is Phase.PLANNING:
            return self._scan.item_tray_ms
        return self._scan.confirm_ms

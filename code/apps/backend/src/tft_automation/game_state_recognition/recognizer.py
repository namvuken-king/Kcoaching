"""GameStateRecognizer. Template NCC is the primary path; ONNX stays optional (R-02)."""

import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol

from tft_automation.config.schema_app import AppConfig
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.game_state_recognition.assemble import assemble_state, to_readings
from tft_automation.game_state_recognition.contract import ModelContractChecker
from tft_automation.game_state_recognition.fields import read_regions
from tft_automation.game_state_recognition.layout import (
    LayoutProfile,
    load_anchors,
    load_layout,
    write_default_anchors,
)
from tft_automation.game_state_recognition.match import RawRead
from tft_automation.game_state_recognition.output import (
    FrameStats,
    RecognitionOutput,
    RecognitionWarning,
)
from tft_automation.game_state_recognition.pixels import load_frame_pixels
from tft_automation.game_state_recognition.scan import ScanScheduler
from tft_automation.game_state_recognition.signature import ThumbnailCache, frame_signature
from tft_automation.game_state_recognition.smoother import StateSmoother
from tft_automation.game_state_recognition.stage_infer import infer_stage
from tft_automation.game_state_recognition.templates import load_templates
from tft_automation.game_state_recognition.worker import InferenceWorker
from tft_automation.shared.contracts.observation import Frame, ScanPlan
from tft_automation.shared.enums import ErrorCode, Level, Mode
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.game_state import GameState


class _Logger(Protocol):
    def emit(
        self,
        event_type: EventType,
        payload: Mapping[str, Any] | None = None,
        *,
        level: Level = Level.INFO,
        tick: int | None = None,
        session_state: Any = None,
        correlation_id: str | None = None,
    ) -> None: ...


class GameStateRecognizer:
    """Recognize one frame. Duplicate signatures skip inference when a previous state exists."""

    def __init__(
        self,
        config: AppConfig,
        catalog: LocalCatalog,
        code_root: Path,
        *,
        source: Mode = Mode.REPLAY,
        session_id: str = "replay",
        match_id: str = "replay",
        logger: _Logger | None = None,
        scheduler: ScanScheduler | None = None,
    ) -> None:
        self._config = config
        self._catalog = catalog
        self._source = source
        self._session_id = session_id
        self._match_id = match_id
        self._logger = logger
        recognition = config.recognition
        self.layout = load_layout(_resolve(code_root, recognition.layout_profile))
        anchor_dir = _resolve(code_root, recognition.anchor.store_dir)
        anchor_path = anchor_dir / f"{self.layout.path.stem}.json"
        if recognition.anchor.learn:
            names = tuple(region.name for region in self.layout.regions if region.center)
            write_default_anchors(anchor_path, names)
        self.layout.anchors = load_anchors(anchor_path)
        self.templates = load_templates(_resolve(code_root, recognition.templates_dir))
        self.contract = ModelContractChecker(_resolve(code_root, recognition.models_dir), catalog)
        self.scheduler = scheduler or ScanScheduler(recognition, catalog.round_schedule())
        self.worker = InferenceWorker(
            recognition.inference,
            _resolve(code_root, recognition.models_dir),
        )
        self._smoother = StateSmoother(recognition.confirm_frames, recognition.confirm_frames_core)
        self._cache = ThumbnailCache(
            enabled=recognition.scan.use_frame_signature and recognition.scan.thumbnail_cache
        )
        self._last: RecognitionOutput | None = None
        # Adjacent-only skip: _last_raw is safe iff signature == cache.last (H1).
        self._last_raw: dict[str, RawRead] | None = None
        self._tick = 0

    def recognize(
        self,
        frame: Frame,
        prev: GameState | None,
        plan: ScanPlan | None,
    ) -> RecognitionOutput:
        started = time.perf_counter()
        if prev is None:
            self._smoother.reset()
            self._cache.reset()
            self._last = None
            self._last_raw = None
        pixels = load_frame_pixels(frame)
        names = self._names(plan)
        if pixels is None:
            return self._finish(frame, _blank(names), prev, started, skipped=False)
        signature = frame_signature(pixels)
        if prev is not None and self._last_raw is not None and self._cache.seen(signature):
            # Adjacent duplicate only — re-feed the raw from that same prior frame.
            return self._finish(frame, self._last_raw, prev, started, skipped=True)
        self.worker.infer({"frame_id": frame.frame_id})
        raw = read_regions(
            pixels,
            self.layout,
            self.templates,
            self._catalog,
            names,
            min_confidence=self._config.recognition.min_field_confidence,
            min_margin=self._config.recognition.min_margin,
        )
        self._last_raw = raw
        self._cache.remember(signature)
        return self._finish(frame, raw, prev, started, skipped=False)

    def _finish(
        self,
        frame: Frame,
        raw: dict[str, RawRead],
        prev: GameState | None,
        started: float,
        *,
        skipped: bool,
    ) -> RecognitionOutput:
        readings = self._smoother.apply(to_readings(raw))
        readings, derived, spectating, started_mid = infer_stage(
            readings,
            self.layout.stage_from_level,
            allow_derived=self._config.recognition.allow_derived_stage,
            prev=prev,
        )
        warnings = _warnings(raw, readings, self._catalog, self.layout)
        state = assemble_state(
            readings,
            catalog=self._catalog,
            source=self._source,
            session_id=self._session_id,
            match_id=self._match_id,
            tick=self._tick,
            ts=frame.ts,
            frame_id=frame.frame_id,
            spectating=spectating,
            started_mid_match=started_mid,
            derived_fields=derived,
        )
        self._tick += 1
        elapsed = (time.perf_counter() - started) * 1000
        changed = self.scheduler.note_latency(elapsed)
        if changed is not None:
            self._emit(EventType.PERF_PROFILE_CHANGED, {"profile": changed})
        weak = tuple(key for key, reading in readings.items() if reading.weak)
        output = RecognitionOutput(
            state=state,
            stats=FrameStats(
                latency_ms=elapsed,
                skipped=skipped,
                profile=self.scheduler.profile,
                weak_fields=weak,
            ),
            warnings=tuple(warnings),
        )
        self._last = output
        if skipped:
            self._emit(
                EventType.RECOGNITION_RESULT,
                {
                    "skipped": True,
                    "tick": state.tick,
                    "frame_id": frame.frame_id,
                    "adjacent_skip": True,
                },
            )
        return output

    def _names(self, plan: ScanPlan | None) -> tuple[str, ...]:
        if plan is None or not plan.regions:
            return self.layout.names(readable=True)
        return tuple(name for name in plan.regions if self.layout.region(name) is not None)

    def _emit(self, event_type: EventType, payload: dict[str, object]) -> None:
        if self._logger is None:
            return
        self._logger.emit(event_type, payload, level=Level.INFO)


def _blank(names: tuple[str, ...]) -> dict[str, RawRead]:
    return {name: RawRead(None, 0.0, None, 0.0, True, None) for name in names}


def _warnings(
    raw: dict[str, RawRead],
    readings: dict[str, Any],
    catalog: LocalCatalog,
    layout: LayoutProfile,
) -> list[RecognitionWarning]:
    found: list[RecognitionWarning] = []
    known = set(catalog.champion_ids()) | set(catalog.item_ids()) | set(catalog.augment_ids())
    known.add(layout.empty_template)
    for name, item in raw.items():
        matched = item.matched
        if matched is None or matched in known or matched.startswith(layout.digit_prefix):
            continue
        if matched in layout.groups.get("phase", ()) or matched in layout.groups.get("flag", ()):
            continue
        found.append(
            RecognitionWarning(
                code=EventType.UNKNOWN_CATALOG_KEY.value,
                detail={"field": name, "key": matched},
            )
        )
    if any(getattr(reading, "weak", False) for reading in readings.values()):
        found.append(RecognitionWarning(code=ErrorCode.RECOGNITION_LOW_CONFIDENCE.value, detail={}))
    return found


def _resolve(root: Path, configured: str) -> Path:
    path = Path(configured)
    if path.is_absolute():
        return path
    return root / path

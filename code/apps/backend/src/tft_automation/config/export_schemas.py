"""Write JSON Schemas for the models the frontend will consume."""

import json
from pathlib import Path

from pydantic import BaseModel

from tft_automation.config.schema_app import AppConfig
from tft_automation.shared.models.actions import ActionIntent, ActionResult, Suggestion
from tft_automation.shared.models.event import Event
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.readings import FieldReading
from tft_automation.shared.models.results import MatchResult
from tft_automation.shared.models.session import SessionRecord

_MODELS: dict[str, type[BaseModel]] = {
    "game_state": GameState,
    "field_reading": FieldReading,
    "action_intent": ActionIntent,
    "action_result": ActionResult,
    "suggestion": Suggestion,
    "match_result": MatchResult,
    "session_record": SessionRecord,
    "event": Event,
    "app_config": AppConfig,
}


def export_schemas(dest: Path) -> tuple[Path, ...]:
    dest.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, model in _MODELS.items():
        path = dest / f"{name}.schema.json"
        path.write_text(json.dumps(model.model_json_schema(), indent=2) + "\n", encoding="utf-8")
        written.append(path)
    return tuple(written)

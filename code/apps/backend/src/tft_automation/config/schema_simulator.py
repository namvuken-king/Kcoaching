"""Simulator section. Combat coefficients are config, not code constants."""

from typing import Literal

from pydantic import Field, field_validator, model_validator

from tft_automation.shared.models.base import ApiModel


class CombatConfig(ApiModel):
    star_multiplier: tuple[float, ...]
    item_bonus_per_item: float = Field(gt=0)
    noise_pct: float = Field(gt=0)
    base_damage_by_stage: dict[int, int]

    @field_validator("star_multiplier")
    @classmethod
    def _stars(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        if not value or any(item <= 0 for item in value):
            raise ValueError("star_multiplier values must be > 0")
        return value

    @field_validator("base_damage_by_stage", mode="before")
    @classmethod
    def _damage_keys(cls, value: object) -> object:
        if isinstance(value, dict):
            converted = {int(key): int(item) for key, item in value.items()}
            if any(damage <= 0 for damage in converted.values()):
                raise ValueError("base_damage_by_stage values must be > 0")
            return converted
        return value


class FaultInjectionConfig(ApiModel):
    enabled: bool
    profile: str | None


class SimulatorConfig(ApiModel):
    tick_rate_hz: int = Field(ge=1, le=60)
    clock_mode: Literal["realtime", "accelerated"]
    speed_multiplier: float = Field(gt=0)
    bot_count: int
    queue_ticks: int = Field(ge=0)
    load_ticks: int = Field(ge=0)
    planning_seconds: int = Field(gt=0)
    combat_seconds: int = Field(gt=0)
    carousel_seconds: int = Field(gt=0)
    augment_select_seconds: int = Field(gt=0)
    augment_offer_count: int = Field(ge=1, le=4)
    action_latency_ticks: int = Field(ge=0)
    combat: CombatConfig
    fault_injection: FaultInjectionConfig

    @field_validator("bot_count")
    @classmethod
    def _bot_count(cls, value: int) -> int:
        # TODO(OQ-06): a future catalog may define a different lobby size.
        if value != 7:
            raise ValueError("bot_count must be 7 until the catalog says otherwise")
        return value

    @model_validator(mode="after")
    def _damage_stages_present(self) -> "SimulatorConfig":
        if not self.combat.base_damage_by_stage:
            raise ValueError("base_damage_by_stage must not be empty")
        return self

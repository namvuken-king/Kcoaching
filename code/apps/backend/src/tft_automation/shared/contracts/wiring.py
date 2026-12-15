"""Composition records that do not depend on adapter protocols."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from pydantic import Field

from tft_automation.shared.contracts.catalog import EconomyRules
from tft_automation.shared.enums import (
    AdvisorFeature,
    ExecutionMode,
    Mode,
    Phase,
    PolicyProfile,
    StateMachineMode,
)
from tft_automation.shared.models.actions import ActionIntent
from tft_automation.shared.models.base import ApiModel

if TYPE_CHECKING:
    from tft_automation.shared.contracts.protocols import ExecutableAdapter, ReadOnlyAdapter


class Diagnostic(ApiModel):
    code: str = Field(min_length=1)
    level: Literal["INFO", "WARN"]
    detail: dict[str, Any] | None = None


class DecisionResult(ApiModel):
    intents: tuple[ActionIntent, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()


class ScenarioDirective(ApiModel):
    """Effective rules for one stage. Item, augment, and board bags are scenario data.

    Economy strategy that is not on EconomyRules is carried in DecisionParams.values.
    """

    stage: str
    phase: Phase
    economy: EconomyRules
    items: dict[str, Any] = Field(default_factory=dict)
    augments: dict[str, Any] = Field(default_factory=dict)
    board: dict[str, Any] = Field(default_factory=dict)
    target_units: tuple[str, ...] = ()
    milestones_reached: tuple[str, ...] = ()


class DecisionParams(ApiModel):
    """Scenario parameters for decision modules. They do not import the scenario package."""

    values: dict[str, Any] = Field(default_factory=dict)


class OverlayWiring(ApiModel):
    enabled: bool
    click_through: bool
    exclude_from_capture: bool


class Capabilities(ApiModel):
    can_surrender: bool


class StartSessionRequest(ApiModel):
    environment: str | None = None
    overrides: dict[str, Any] = Field(default_factory=dict)
    seeds: tuple[int, ...] | None = None


@dataclass(frozen=True)
class Wiring:
    """Bootstrap output checked by SafetyGuard.assert_startup."""

    adapter_type: Mode
    executor: ExecutableAdapter | None
    read_only: ReadOnlyAdapter | None
    action_mode: ExecutionMode
    state_machine_mode: StateMachineMode
    capabilities: Capabilities
    policy_profile: PolicyProfile
    enabled_features: tuple[AdvisorFeature, ...]
    overlay: OverlayWiring | None


@dataclass(frozen=True)
class AdapterContext:
    session_id: str
    config_hash: str


@dataclass(frozen=True)
class MatchHandle:
    match_id: str
    seed: int

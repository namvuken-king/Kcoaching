"""Shared types, errors, and pure helpers. This package does no I/O."""

from tft_automation.shared.constants import DRIVE_ENABLED_LIVE, LIVE_HAS_EXECUTE, SCHEMA_VERSION
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    EnvironmentName,
    ErrorClass,
    ErrorCode,
    ExecutionMode,
    Level,
    MatchEndReason,
    MilestoneKind,
    Mode,
    Phase,
    PolicyProfile,
    ReadingSource,
    RunLimitStatus,
    SessionEndReason,
    SessionState,
    SourceModule,
    StateMachineMode,
    StopSource,
)
from tft_automation.shared.errors import TftError, error_class_for
from tft_automation.shared.event_types import EventType
from tft_automation.shared.features import REALTIME_FEATURES, REFERENCE_FEATURES, feature_for_action
from tft_automation.shared.policy_rules import (
    PolicySnapshot,
    collect_policy_violations,
    reference_present,
)
from tft_automation.shared.stage import StagePoint, compare_stage_labels
from tft_automation.shared.state_hash import hash_decision_payload

__all__ = [
    "DRIVE_ENABLED_LIVE",
    "LIVE_HAS_EXECUTE",
    "REALTIME_FEATURES",
    "REFERENCE_FEATURES",
    "SCHEMA_VERSION",
    "ActionType",
    "AdvisorFeature",
    "EnvironmentName",
    "ErrorClass",
    "ErrorCode",
    "EventType",
    "ExecutionMode",
    "Level",
    "MatchEndReason",
    "MilestoneKind",
    "Mode",
    "Phase",
    "PolicyProfile",
    "PolicySnapshot",
    "ReadingSource",
    "RunLimitStatus",
    "SessionEndReason",
    "SessionState",
    "SourceModule",
    "StagePoint",
    "StateMachineMode",
    "StopSource",
    "TftError",
    "collect_policy_violations",
    "compare_stage_labels",
    "error_class_for",
    "feature_for_action",
    "hash_decision_payload",
    "reference_present",
]

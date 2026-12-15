"""Immutable FeaturePolicy built from profile and advisor.features (SAFETY §2.2)."""

from collections.abc import Mapping
from dataclasses import dataclass

from tft_automation.config.schema_app import AppConfig
from tft_automation.shared.enums import AdvisorFeature, ErrorClass, ErrorCode, Mode, PolicyProfile
from tft_automation.shared.errors import TftError
from tft_automation.shared.policy_rules import PolicySnapshot, collect_policy_violations


@dataclass(frozen=True)
class FeaturePolicy:
    """Frozen after load. ``allows`` does not consult config again."""

    profile: PolicyProfile
    _enabled: frozenset[AdvisorFeature]

    def allows(self, feature: AdvisorFeature) -> bool:
        return feature in self._enabled

    def enabled(self) -> tuple[AdvisorFeature, ...]:
        return tuple(feature for feature in AdvisorFeature if feature in self._enabled)

    @staticmethod
    def resolve(
        *,
        profile: PolicyProfile,
        adapter_type: Mode,
        features: Mapping[AdvisorFeature, bool],
        riot_approval_ref: str | None,
        riot_policy_acknowledged: bool,
    ) -> "FeaturePolicy":
        snapshot = PolicySnapshot(
            profile=profile,
            adapter_type=adapter_type,
            features=dict(features),
            riot_approval_ref=riot_approval_ref,
            riot_policy_acknowledged=riot_policy_acknowledged,
        )
        violations = collect_policy_violations(snapshot)
        if violations:
            raise TftError(
                ErrorCode.SAFETY_VIOLATION,
                ErrorClass.FATAL,
                {"rules": list(violations)},
                message="feature policy rejected: " + ", ".join(violations),
            )
        enabled = frozenset(feature for feature, allowed in features.items() if allowed)
        return FeaturePolicy(profile=profile, _enabled=enabled)

    @staticmethod
    def from_config(config: AppConfig) -> "FeaturePolicy":
        features = {
            feature: bool(getattr(config.advisor.features, feature.value))
            for feature in AdvisorFeature
        }
        return FeaturePolicy.resolve(
            profile=config.policy.profile,
            adapter_type=config.adapter.type,
            features=features,
            riot_approval_ref=config.policy.riot_approval_ref,
            riot_policy_acknowledged=config.safety.riot_policy_acknowledged,
        )

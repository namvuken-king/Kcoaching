"""Pure policy table shared by config validation and FeaturePolicy (SAFETY §2.2)."""

from collections.abc import Mapping
from dataclasses import dataclass

from tft_automation.shared.enums import AdvisorFeature, Mode, PolicyProfile
from tft_automation.shared.features import REALTIME_FEATURES


def reference_present(value: str | None) -> bool:
    return value is not None and value.strip() != ""


@dataclass(frozen=True)
class PolicySnapshot:
    """Inputs to V-17…V-20. Feature flags are copied by the caller before evaluation."""

    profile: PolicyProfile
    adapter_type: Mode
    features: Mapping[AdvisorFeature, bool]
    riot_approval_ref: str | None
    riot_policy_acknowledged: bool


def collect_policy_violations(snapshot: PolicySnapshot) -> tuple[str, ...]:
    """Return violated rule ids. Empty means the combination is allowed.

    V-17: live adapter requires riot_policy_acknowledged.
    V-18: study_only cannot select live_advisor.
    V-19: personal_local cannot enable any realtime (group C) flag.
    V-20: group C on live_advisor is always rejected (D-5), regardless of profile/ref/ack.
         On simulator/replay, a group C flag still requires riot_approved + ref + ack.
         (Restored 17/12/2026 — owner decision; 99dcc69 relaxation withdrawn.)
    """
    realtime_on = [
        feature for feature in REALTIME_FEATURES if snapshot.features.get(feature, False)
    ]
    found: list[str] = []
    if snapshot.profile is PolicyProfile.STUDY_ONLY and snapshot.adapter_type is Mode.LIVE_ADVISOR:
        found.append("V-18")
    if snapshot.profile is PolicyProfile.PERSONAL_LOCAL and realtime_on:
        found.append("V-19")
    if snapshot.adapter_type is Mode.LIVE_ADVISOR and realtime_on:
        # D-5: live never runs group C, including riot_approved + ref + ack.
        found.append("V-20")
    else:
        approved = (
            snapshot.profile is PolicyProfile.RIOT_APPROVED
            and reference_present(snapshot.riot_approval_ref)
            and snapshot.riot_policy_acknowledged
        )
        if realtime_on and not approved:
            found.append("V-20")
    if snapshot.adapter_type is Mode.LIVE_ADVISOR and not snapshot.riot_policy_acknowledged:
        found.append("V-17")
    return tuple(found)

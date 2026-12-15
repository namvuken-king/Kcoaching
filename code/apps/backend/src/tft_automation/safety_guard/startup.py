"""Startup guards implemented in P0: G-01, G-02, G-09, G-10, G-11, G-13.

G-03, G-04, G-05, G-06, G-07, G-08, G-12, G-14, G-15, and G-16 are P6.
TODO(OQ-11): G-12 (riot_policy_acknowledged) is already enforced as V-17 at config load.
"""

from dataclasses import dataclass

from tft_automation.config.schema_app import AppConfig
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.contracts.wiring import Wiring
from tft_automation.shared.enums import AdvisorFeature, EnvironmentName, Mode
from tft_automation.shared.net import is_loopback_host
from tft_automation.shared.policy_rules import PolicySnapshot, collect_policy_violations

_POLICY_GUARDS = frozenset({"V-18", "V-19", "V-20"})


@dataclass(frozen=True)
class GuardViolation:
    guard_id: str
    message: str


def collect_startup_violations(
    config: AppConfig,
    wiring: Wiring,
    stop: StopSignal,
) -> list[GuardViolation]:
    found: list[GuardViolation] = []
    found.extend(_guard_identity(config, wiring))
    found.extend(_guard_runtime(config, stop))
    found.extend(_guard_policy(config, wiring))
    return found


def _guard_identity(config: AppConfig, wiring: Wiring) -> list[GuardViolation]:
    found: list[GuardViolation] = []
    live_adapter = config.adapter.type is Mode.LIVE_ADVISOR
    live_env = config.environment is EnvironmentName.LIVE_ADVISOR
    if live_adapter != live_env or wiring.adapter_type is not config.adapter.type:
        found.append(GuardViolation("G-01", "adapter type does not match the environment"))
    if live_adapter and (not config.safety.live_read_only or not config.safety.enforce_import_scan):
        found.append(GuardViolation("G-02", "live_read_only and enforce_import_scan must stay on"))
    if config.simulator.fault_injection.enabled and config.environment is not EnvironmentName.TEST:
        found.append(
            GuardViolation("G-09", "fault injection is only allowed in the test environment")
        )
    return found


def _guard_runtime(config: AppConfig, stop: StopSignal) -> list[GuardViolation]:
    found: list[GuardViolation] = []
    hotkey = config.safety.emergency_stop_hotkey
    needs_hotkey = config.environment in {EnvironmentName.SIM, EnvironmentName.LIVE_ADVISOR}
    if not stop.self_check() or (needs_hotkey and (hotkey is None or hotkey.strip() == "")):
        found.append(GuardViolation("G-10", "STOP signal is not ready"))
    if not config.api.allow_remote and not is_loopback_host(config.api.host):
        found.append(GuardViolation("G-11", "api.host is not loopback"))
    return found


def _guard_policy(config: AppConfig, wiring: Wiring) -> list[GuardViolation]:
    snapshot = PolicySnapshot(
        profile=config.policy.profile,
        adapter_type=config.adapter.type,
        features={
            feature: bool(getattr(config.advisor.features, feature.value))
            for feature in AdvisorFeature
        },
        riot_approval_ref=config.policy.riot_approval_ref,
        riot_policy_acknowledged=config.safety.riot_policy_acknowledged,
    )
    violations = collect_policy_violations(snapshot)
    broken = [rule for rule in violations if rule in _POLICY_GUARDS]
    if broken:
        return [GuardViolation("G-13", "policy flags rejected: " + ", ".join(broken))]
    # V-17 is G-12 and is enforced when the config loader runs. P0 does not remap it.
    if violations:
        return []
    expected = set(
        FeaturePolicy.resolve(
            profile=snapshot.profile,
            adapter_type=snapshot.adapter_type,
            features=snapshot.features,
            riot_approval_ref=snapshot.riot_approval_ref,
            riot_policy_acknowledged=snapshot.riot_policy_acknowledged,
        ).enabled()
    )
    if (
        wiring.policy_profile is not config.policy.profile
        or set(wiring.enabled_features) != expected
    ):
        return [GuardViolation("G-13", "wiring does not match the loaded feature policy")]
    return []

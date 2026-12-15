"""Cross-key rules V-01…V-26. Field types are checked before this runs."""

import re
from dataclasses import dataclass
from pathlib import Path

from tft_automation.config.schema_app import AppConfig
from tft_automation.shared.enums import (
    AdvisorFeature,
    EnvironmentName,
    ErrorCode,
    Mode,
    PolicyProfile,
)
from tft_automation.shared.net import is_loopback_host
from tft_automation.shared.policy_rules import (
    PolicySnapshot,
    collect_policy_violations,
    reference_present,
)

# TODO(OQ-08): 100 is the documented proposed ceiling, not its own config key.
_MAX_MATCHES_CEILING = 100
_STAGE_RE = re.compile(r"^[1-9][0-9]*-[1-9][0-9]*$")
_STOP_BUDGET = (100, 1000)


@dataclass(frozen=True)
class Violation:
    rule_id: str
    code: ErrorCode
    message: str


def _policy_snapshot(config: AppConfig) -> PolicySnapshot:
    features = {
        feature: bool(getattr(config.advisor.features, feature.value)) for feature in AdvisorFeature
    }
    return PolicySnapshot(
        profile=config.policy.profile,
        adapter_type=config.adapter.type,
        features=features,
        riot_approval_ref=config.policy.riot_approval_ref,
        riot_policy_acknowledged=config.safety.riot_policy_acknowledged,
    )


def _overwolf_gate(config: AppConfig) -> bool:
    profile_ok = config.policy.profile in {
        PolicyProfile.PERSONAL_LOCAL,
        PolicyProfile.RIOT_APPROVED,
    }
    return (
        config.overlay.enabled
        and profile_ok
        and reference_present(config.policy.overwolf_approval_ref)
        and config.safety.riot_policy_acknowledged
    )


def evaluate_rules(config: AppConfig, code_root: Path) -> list[Violation]:
    """Collect every violated rule. Callers raise once with the full list."""
    found: list[Violation] = []
    found.extend(_adapter_rules(config))
    found.extend(_session_rules(config))
    found.extend(_path_rules(config, code_root))
    found.extend(_product_rules(config))
    for rule_id in collect_policy_violations(_policy_snapshot(config)):
        found.append(Violation(rule_id, ErrorCode.SAFETY_VIOLATION, rule_id))
    return found


def live_match_warnings(config: AppConfig, baseline_max_matches: int) -> tuple[str, ...]:
    """V-05 ignores max_matches on live and warns when the value is not the base default."""
    if config.adapter.type is not Mode.LIVE_ADVISOR:
        return ()
    if config.session.max_matches_per_session == baseline_max_matches:
        return ()
    return (
        "session.max_matches_per_session is ignored for live_advisor "
        f"(configured {config.session.max_matches_per_session}, "
        f"base {baseline_max_matches})",
    )


def _adapter_rules(config: AppConfig) -> list[Violation]:
    found: list[Violation] = []
    live = config.adapter.type is Mode.LIVE_ADVISOR
    if live and (
        config.environment is not EnvironmentName.LIVE_ADVISOR
        or not config.safety.live_read_only
        or not config.safety.enforce_import_scan
    ):
        found.append(
            Violation(
                "V-01",
                ErrorCode.SAFETY_VIOLATION,
                "live_advisor requires environment live-advisor, live_read_only, and import scan",
            )
        )
    if config.environment is EnvironmentName.SIM and config.adapter.type is not Mode.SIMULATOR:
        found.append(
            Violation("V-02", ErrorCode.CFG_INVALID, "sim requires adapter.type simulator")
        )
    if live and config.environment is not EnvironmentName.LIVE_ADVISOR:
        found.append(
            Violation("V-03", ErrorCode.CFG_INVALID, "live_advisor is only valid in live-advisor")
        )
    if config.simulator.fault_injection.enabled and config.environment is not EnvironmentName.TEST:
        found.append(
            Violation(
                "V-04",
                ErrorCode.SAFETY_VIOLATION,
                "fault_injection is only valid when environment=test",
            )
        )
    return found


def _session_rules(config: AppConfig) -> list[Violation]:
    found: list[Violation] = []
    matches = config.session.max_matches_per_session
    if config.adapter.type is not Mode.LIVE_ADVISOR and not 1 <= matches <= _MAX_MATCHES_CEILING:
        found.append(
            Violation(
                "V-05", ErrorCode.CFG_INVALID, "max_matches_per_session must be between 1 and 100"
            )
        )
    seeds = config.session.seeds
    if seeds is not None and len(seeds) < matches:
        found.append(
            Violation("V-06", ErrorCode.CFG_INVALID, "seeds must cover max_matches_per_session")
        )
    stage = config.scenario.surrender_at_stage
    # TODO(OQ-06): also require the stage to exist in catalog round_schedule (P1).
    if stage is not None and _STAGE_RE.fullmatch(stage) is None:
        found.append(
            Violation("V-07", ErrorCode.CFG_INVALID, "surrender_at_stage must look like 3-5")
        )
    low, high = _STOP_BUDGET
    budget = config.safety.stop_latency_budget_ms
    if not low <= budget <= high:
        found.append(
            Violation("V-08", ErrorCode.CFG_INVALID, "stop_latency_budget_ms must be in 100..1000")
        )
    needs_hotkey = config.environment in {EnvironmentName.SIM, EnvironmentName.LIVE_ADVISOR}
    hotkey = config.safety.emergency_stop_hotkey
    if needs_hotkey and (hotkey is None or hotkey.strip() == ""):
        found.append(Violation("V-09", ErrorCode.CFG_INVALID, "emergency_stop_hotkey is required"))
    if not config.api.allow_remote and not is_loopback_host(config.api.host):
        found.append(
            Violation(
                "V-10", ErrorCode.CFG_INVALID, "api.host must be loopback unless allow_remote"
            )
        )
    if config.privacy.store_frames and config.privacy.retention_days < 1:
        found.append(
            Violation(
                "V-11", ErrorCode.CFG_INVALID, "retention_days must be >= 1 when storing frames"
            )
        )
    accelerated = config.simulator.clock_mode == "accelerated"
    if accelerated and config.simulator.speed_multiplier < 1:
        found.append(
            Violation(
                "V-12", ErrorCode.CFG_INVALID, "accelerated mode requires speed_multiplier >= 1"
            )
        )
    needed = (config.recovery.backoff_ms / 1000) * config.recovery.transient_retries
    if config.recovery.max_total_seconds < needed:
        found.append(
            Violation(
                "V-13",
                ErrorCode.CFG_INVALID,
                "max_total_seconds is shorter than the backoff budget",
            )
        )
    tft_set = config.data_catalog.tft_set
    if config.environment is not EnvironmentName.TEST and (
        tft_set is None or tft_set.strip() == ""
    ):
        found.append(
            Violation(
                "V-14", ErrorCode.CFG_INVALID, "data_catalog.tft_set is required outside test"
            )
        )
    return found


def _path_rules(config: AppConfig, code_root: Path) -> list[Violation]:
    found: list[Violation] = []
    denylist = code_root / config.safety.input_denylist_file
    if not denylist.is_file():
        found.append(
            Violation("DENYLIST_FILE", ErrorCode.CFG_INVALID, "input denylist file is missing")
        )
    if config.adapter.type is Mode.SIMULATOR:
        return found
    layout = code_root / config.recognition.layout_profile
    expected = f"{config.capture.resolution}_{config.capture.language}.yaml"
    if not layout.is_file() or layout.name != expected:
        found.append(
            Violation(
                "V-15",
                ErrorCode.CFG_INVALID,
                "layout_profile must exist and match capture resolution and language",
            )
        )
    return found


def _product_rules(config: AppConfig) -> list[Violation]:
    found: list[Violation] = []
    overlay = config.overlay
    if overlay.enabled and not (
        overlay.click_through
        and overlay.exclude_from_capture
        and overlay.context_isolation
        and not overlay.node_integration
    ):
        found.append(
            Violation(
                "V-21",
                ErrorCode.SAFETY_VIOLATION,
                "enabled overlay must be click-through and isolated",
            )
        )
    if config.clip_recorder.enabled and not config.privacy.store_frames:
        found.append(
            Violation("V-22", ErrorCode.CFG_INVALID, "clip_recorder requires privacy.store_frames")
        )
    inference = config.recognition.inference
    scan = config.recognition.scan
    scan_bad = min(scan.core_cards_ms, scan.item_tray_ms, scan.confirm_ms, scan.relax_ms) <= 0
    if (
        (inference.device == "gpu" and not inference.cpu_fallback)
        or inference.timeout_ms >= inference.watchdog_ms
        or scan_bad
    ):
        found.append(
            Violation(
                "V-23",
                ErrorCode.CFG_INVALID,
                "inference device, timeout, or scan cadence is invalid",
            )
        )
    if overlay.backend == "overwolf" and not _overwolf_gate(config):
        found.append(
            Violation(
                "V-24",
                ErrorCode.SAFETY_VIOLATION,
                "overwolf overlay is missing approval or acknowledgement",
            )
        )
    if config.live.state_source in {"gep", "hybrid"} and (
        config.adapter.type is not Mode.LIVE_ADVISOR or not _overwolf_gate(config)
    ):
        found.append(
            Violation(
                "V-25",
                ErrorCode.SAFETY_VIOLATION,
                "GEP/hybrid requires a live adapter and Overwolf approval",
            )
        )
    found.extend(_game_config_tool(config))
    return found


def _game_config_tool(config: AppConfig) -> list[Violation]:
    tool = config.game_config_tool
    if tuple(tool.allowed_keys) != ("WindowMode",):
        return [
            Violation("V-26", ErrorCode.SAFETY_VIOLATION, "allowed_keys must stay [WindowMode]")
        ]
    if not tool.enabled:
        return []
    if config.adapter.type is Mode.LIVE_ADVISOR:
        return [
            Violation(
                "V-26", ErrorCode.SAFETY_VIOLATION, "live_advisor must not load game_config_tool"
            )
        ]
    game_dir = tool.game_dir
    if (
        game_dir is None
        or game_dir.strip() == ""
        or tool.backup_dir.strip() == ""
        or not tool.require_confirmation
    ):
        return [
            Violation(
                "V-26",
                ErrorCode.SAFETY_VIOLATION,
                "game_config_tool needs a game_dir, backup_dir, and confirmation",
            )
        ]
    return []

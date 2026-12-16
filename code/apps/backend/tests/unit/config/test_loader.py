"""Environment files, valid rule edges, env overrides, and loader errors."""

import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from tests.support import CONFIG_DIR, load

from tft_automation.config.hashing import config_hash
from tft_automation.config.loader import default_config_dir, load_config
from tft_automation.config.merge import apply_environ, apply_overrides, coerce_scalar, deep_merge
from tft_automation.shared.enums import ErrorCode, Mode, PolicyProfile
from tft_automation.shared.errors import TftError

pytestmark = pytest.mark.unit

_ACK = {"safety.riot_policy_acknowledged": True}
# personal_local forbids group C (V-19); clear C flags inherited from dev.yaml.
_NO_GROUP_C = {
    "advisor.features.augment_hint": False,
    "advisor.features.shop_marks": False,
    "advisor.features.item_craft": False,
    "advisor.features.board_hint": False,
    "advisor.features.economy_hint": False,
    "advisor.features.carousel": False,
    "advisor.features.item_select": False,
    "advisor.features.milestone_notice": False,
}
_OVERWOLF = {
    **_ACK,
    **_NO_GROUP_C,
    "policy.profile": "personal_local",
    "policy.overwolf_approval_ref": "OW",
    "overlay.enabled": True,
    "overlay.backend": "overwolf",
}


def test_dev_test_and_sim_load() -> None:
    dev = load("dev")
    test = load("test")
    sim = load("sim")
    assert dev.config.environment.value == "dev"
    assert dev.config.data_catalog.tft_set == "fixture_mini"
    assert dev.config.simulator.clock_mode == "accelerated"
    assert test.config.simulator.fault_injection.enabled is True
    assert test.config.safety.emergency_stop_hotkey is None
    assert sim.config.adapter.type is Mode.SIMULATOR
    assert sim.config.scenario.surrender_at_stage == "3-5"
    # Offline gate for group C (V-20, 17/12/2026) — ref is an internal label.
    for loaded in (dev, test, sim):
        assert loaded.config.policy.profile is PolicyProfile.RIOT_APPROVED
        assert loaded.config.policy.riot_approval_ref
        assert loaded.config.safety.riot_policy_acknowledged is True
        assert loaded.config.advisor.features.shop_marks is True
    assert dev.warnings == ()
    assert dev.config_hash == load("dev").config_hash
    assert config_hash(dev.config) == dev.config_hash


def test_live_requires_acknowledgement_then_loads() -> None:
    with pytest.raises(TftError) as caught:
        load("live-advisor")
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    loaded = load("live-advisor", overrides=_ACK)
    assert loaded.config.adapter.type is Mode.LIVE_ADVISOR
    assert loaded.config.policy.profile is PolicyProfile.PERSONAL_LOCAL
    assert loaded.warnings == ()
    warned = load("live-advisor", overrides={**_ACK, "session.max_matches_per_session": 4})
    assert warned.warnings
    assert "ignored" in warned.warnings[0]


def test_valid_boundaries() -> None:
    assert (
        load(
            "dev", overrides={"session.max_matches_per_session": 1}
        ).config.session.max_matches_per_session
        == 1
    )
    assert (
        load(
            "dev", overrides={"session.max_matches_per_session": 100}
        ).config.session.max_matches_per_session
        == 100
    )
    seeds = load("dev", overrides={"session.seeds": [1, 2, 3]}).config.session.seeds
    assert seeds == (1, 2, 3)
    assert (
        load(
            "dev", overrides={"scenario.surrender_at_stage": None}
        ).config.scenario.surrender_at_stage
        is None
    )
    assert (
        load(
            "dev", overrides={"scenario.surrender_at_stage": "3-10"}
        ).config.scenario.surrender_at_stage
        == "3-10"
    )
    assert (
        load(
            "dev", overrides={"safety.stop_latency_budget_ms": 100}
        ).config.safety.stop_latency_budget_ms
        == 100
    )
    assert (
        load(
            "dev", overrides={"safety.stop_latency_budget_ms": 1000}
        ).config.safety.stop_latency_budget_ms
        == 1000
    )
    remote = load("dev", overrides={"api.host": "10.1.2.3", "api.allow_remote": True})
    assert remote.config.api.allow_remote is True
    assert load("dev", overrides={"api.host": "localhost"}).config.api.host == "localhost"
    assert (
        load(
            "dev", overrides={"safety.emergency_stop_hotkey": "   "}
        ).config.safety.emergency_stop_hotkey
        is None
    )
    kept = load("dev", overrides={"privacy.store_frames": True, "privacy.retention_days": 1})
    assert kept.config.privacy.store_frames is True
    slow = load("sim", overrides={"simulator.speed_multiplier": 0.5})
    assert slow.config.simulator.speed_multiplier == 0.5
    short = load(
        "dev",
        overrides={
            "recovery.max_total_seconds": 0,
            "recovery.backoff_ms": 0,
            "recovery.transient_retries": 0,
        },
    )
    assert short.config.recovery.max_total_seconds == 0
    assert (
        load("test", overrides={"data_catalog.tft_set": None}).config.data_catalog.tft_set is None
    )
    missing_layout = load("dev", overrides={"recognition.layout_profile": "layouts/missing.yaml"})
    assert missing_layout.config.adapter.type is Mode.SIMULATOR
    clip = load("dev", overrides={"clip_recorder.enabled": True, "privacy.store_frames": True})
    assert clip.config.clip_recorder.enabled is True


def test_game_config_tool_and_overlay_can_be_enabled() -> None:
    enabled = load(
        "dev",
        overrides={
            "game_config_tool.enabled": True,
            "game_config_tool.game_dir": "C:/games",
        },
    )
    assert enabled.config.game_config_tool.enabled is True
    overlay = load("dev", overrides={"overlay.enabled": True})
    assert overlay.config.overlay.click_through is True
    overwolf = load("dev", overrides=_OVERWOLF)
    assert overwolf.config.overlay.backend == "overwolf"
    gep = load("live-advisor", overrides={**_OVERWOLF, "live.state_source": "gep"})
    assert gep.config.live.state_source == "gep"
    ignored = load("live-advisor", overrides={**_ACK, "session.max_matches_per_session": 0})
    assert ignored.config.session.max_matches_per_session == 0


def test_env_and_dotted_overrides() -> None:
    loaded = load(
        "dev",
        environ={"TFTA__SESSION__MAX_MATCHES_PER_SESSION": "4", "IGNORED": "1", "TFTA__ONLY": "1"},
        overrides={"logging.level": "WARN"},
    )
    assert loaded.config.session.max_matches_per_session == 4
    assert loaded.config.logging.level.value == "WARN"


def test_schema_errors_are_not_renamed_to_v_rules() -> None:
    cases = (
        {"safety.emergency_stop_hotkey": "not a chord"},
        {"simulator.bot_count": 8},
        {"capture.window_title_pattern": "("},
        {"logging.main_log_cap_mb": 1, "logging.rotation_mb": 50},
        {"api.port": 0},
        {"capture.resolution": "hd"},
        {"recognition.layout_normalized_size": "big"},
        {"simulator.speed_multiplier": 0},
        {"advisor.suggestion_ttl_ms": 1},
        {"simulator.combat.star_multiplier": [0, 1, 1]},
        {"simulator.combat.base_damage_by_stage": {1: 0}},
        {"simulator.combat.base_damage_by_stage": [1]},
        {"simulator.combat.base_damage_by_stage": {}},
    )
    for overrides in cases:
        with pytest.raises(TftError) as caught:
            load("dev", overrides=overrides)
        assert caught.value.code is ErrorCode.CFG_INVALID
        assert "SCHEMA" in caught.value.context["rules"]


def test_unknown_environment_and_default_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with pytest.raises(TftError) as caught:
        load("prod")
    assert "SCHEMA" in caught.value.context["rules"]
    monkeypatch.delenv("TFTA_CONFIG_DIR", raising=False)
    assert default_config_dir() == CONFIG_DIR
    monkeypatch.setenv("TFTA_CONFIG_DIR", str(tmp_path))
    assert default_config_dir() == tmp_path
    monkeypatch.delenv("TFTA_CONFIG_DIR", raising=False)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "is_file", lambda self: False)
        with pytest.raises(TftError):
            default_config_dir()


def test_yaml_failures(tmp_path: Path) -> None:
    with pytest.raises(TftError):
        load_config("dev", config_dir=tmp_path, environ={})
    (tmp_path / "base.yaml").write_text("a: [\n", encoding="utf-8")
    with pytest.raises(TftError) as bad_yaml:
        load_config("dev", config_dir=tmp_path, environ={})
    assert "SCHEMA" in bad_yaml.value.context["rules"]
    (tmp_path / "base.yaml").write_text("- 1\n", encoding="utf-8")
    with pytest.raises(TftError):
        load_config("dev", config_dir=tmp_path, environ={})
    (tmp_path / "base.yaml").write_text("environment: dev\n", encoding="utf-8")
    with pytest.raises(TftError):
        load_config("dev", config_dir=tmp_path, environ={})


def test_blank_yaml_and_missing_baseline(tmp_path: Path) -> None:
    dest = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, dest)
    (dest / "base.yaml").write_text("", encoding="utf-8")
    with pytest.raises(TftError):
        load_config("dev", config_dir=dest, environ={})
    shutil.copytree(CONFIG_DIR, dest, dirs_exist_ok=True)
    document = yaml.safe_load((dest / "base.yaml").read_text(encoding="utf-8"))
    del document["session"]["max_matches_per_session"]
    (dest / "base.yaml").write_text(yaml.safe_dump(document), encoding="utf-8")
    with pytest.raises(TftError) as caught:
        load_config("dev", config_dir=dest, environ={})
    assert "max_matches_per_session" in str(caught.value)


def test_merge_helpers() -> None:
    assert coerce_scalar(" null ") is None
    assert coerce_scalar("true") is True
    assert coerce_scalar("false") is False
    assert coerce_scalar("[1, 2]") == [1, 2]
    assert coerce_scalar('{"a": 1}') == {"a": 1}
    assert coerce_scalar("-3") == -3
    assert coerce_scalar("1.5") == 1.5
    assert coerce_scalar(".5") == 0.5
    assert coerce_scalar("abc") == "abc"
    merged = deep_merge({"a": {"b": 1, "c": [1]}, "d": 1}, {"a": {"b": 2, "c": [2]}, "e": 3})
    assert merged["a"] == {"b": 2, "c": [2]}
    tree: dict[str, object] = {"session": {"max_matches_per_session": 1}}
    apply_environ(
        tree, {"TFTA__SESSION__MAX_MATCHES_PER_SESSION": "9", "NOPE": "1", "TFTA__X": "1"}
    )
    apply_overrides(tree, {"session.seed_start": 4, "logging": {"level": "INFO"}})
    assert tree["session"] == {"max_matches_per_session": 9, "seed_start": 4}
    assert tree["logging"] == {"level": "INFO"}
    apply_overrides(tree, {"session.max_matches_per_session.nested": 1})
    assert tree["session"]["max_matches_per_session"] == {"nested": 1}


def test_config_is_frozen() -> None:
    config = load("dev").config
    with pytest.raises(ValidationError):
        config.environment = "sim"  # type: ignore[misc]

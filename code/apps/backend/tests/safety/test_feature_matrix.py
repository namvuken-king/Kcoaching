"""S-16: FeaturePolicy matrix and bypass attempts through env and overrides."""

from dataclasses import FrozenInstanceError
from itertools import combinations

import pytest
from tests.support import load

from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.shared.enums import AdvisorFeature, ErrorCode, Mode, PolicyProfile
from tft_automation.shared.errors import TftError
from tft_automation.shared.features import REALTIME_FEATURES, REFERENCE_FEATURES

pytestmark = [pytest.mark.unit, pytest.mark.safety]


def _patterns() -> tuple[frozenset[AdvisorFeature], ...]:
    flags = REALTIME_FEATURES
    built = [frozenset(), frozenset(flags)]
    built.extend(frozenset((flag,)) for flag in flags)
    built.extend(frozenset(pair) for pair in combinations(flags, 2))
    return tuple(built)


def _expected(
    profile: PolicyProfile,
    adapter: Mode,
    enabled: frozenset[AdvisorFeature],
    ref: str | None,
    ack: bool,
) -> list[str]:
    """Independent reading of SAFETY §2.2 + D-5. This does not call the policy function."""
    realtime = [feature for feature in REALTIME_FEATURES if feature in enabled]
    rules: list[str] = []
    if profile is PolicyProfile.STUDY_ONLY and adapter is Mode.LIVE_ADVISOR:
        rules.append("V-18")
    if profile is PolicyProfile.PERSONAL_LOCAL and realtime:
        rules.append("V-19")
    if adapter is Mode.LIVE_ADVISOR and realtime:
        rules.append("V-20")
    else:
        approved = profile is PolicyProfile.RIOT_APPROVED and bool(ref and ref.strip()) and ack
        if realtime and not approved:
            rules.append("V-20")
    if adapter is Mode.LIVE_ADVISOR and not ack:
        rules.append("V-17")
    return rules


def test_matrix_matches_the_policy_table() -> None:
    patterns = _patterns()
    assert len(patterns) == 38
    references = (None, "REF")
    seen = 0
    for realtime in patterns:
        for reference in (
            frozenset(),
            frozenset((AdvisorFeature.STATIC_REFERENCE,)),
            frozenset((AdvisorFeature.POST_GAME_REPORT,)),
            frozenset(REFERENCE_FEATURES),
        ):
            enabled = realtime | reference
            features = {feature: feature in enabled for feature in AdvisorFeature}
            for profile in PolicyProfile:
                for adapter in Mode:
                    for ref in references:
                        for ack in (False, True):
                            seen += 1
                            expected = _expected(profile, adapter, enabled, ref, ack)
                            if expected:
                                with pytest.raises(TftError) as caught:
                                    FeaturePolicy.resolve(
                                        profile=profile,
                                        adapter_type=adapter,
                                        features=features,
                                        riot_approval_ref=ref,
                                        riot_policy_acknowledged=ack,
                                    )
                                assert caught.value.code is ErrorCode.SAFETY_VIOLATION
                                assert caught.value.context["rules"] == expected
                                continue
                            policy = FeaturePolicy.resolve(
                                profile=profile,
                                adapter_type=adapter,
                                features=features,
                                riot_approval_ref=ref,
                                riot_policy_acknowledged=ack,
                            )
                            for feature in AdvisorFeature:
                                assert policy.allows(feature) is features[feature]
                            assert set(policy.enabled()) == enabled
    assert seen == 38 * 4 * 3 * 3 * 2 * 2


def test_policy_is_immutable() -> None:
    policy = FeaturePolicy.from_config(load("dev").config)
    with pytest.raises(FrozenInstanceError):
        policy.profile = PolicyProfile.RIOT_APPROVED  # type: ignore[misc]
    with pytest.raises(AttributeError):
        policy._enabled.add(AdvisorFeature.AUGMENT_HINT)  # type: ignore[attr-defined]
    assert policy.allows(AdvisorFeature.STATIC_REFERENCE) is True
    # dev.yaml unlocks group C via riot_approved + offline ref + ack (V-20).
    assert policy.allows(AdvisorFeature.AUGMENT_HINT) is True


def test_env_and_override_cannot_enable_realtime_flags_without_approval() -> None:
    # study_only / missing ref or ack cannot enable C (V-20). Live always rejects C.
    with pytest.raises(TftError) as from_study:
        load(
            "dev",
            overrides={
                "policy.profile": "study_only",
                "policy.riot_approval_ref": None,
                "safety.riot_policy_acknowledged": False,
                "advisor.features.augment_hint": True,
            },
        )
    assert "V-20" in from_study.value.context["rules"]
    with pytest.raises(TftError) as missing_ref:
        load("sim", overrides={"policy.riot_approval_ref": None})
    assert "V-20" in missing_ref.value.context["rules"]
    with pytest.raises(TftError) as missing_ack:
        load("sim", overrides={"safety.riot_policy_acknowledged": False})
    assert "V-20" in missing_ack.value.context["rules"]
    with pytest.raises(TftError) as personal:
        load(
            "dev",
            overrides={"policy.profile": "personal_local", "advisor.features.item_select": True},
        )
    assert "V-19" in personal.value.context["rules"]
    assert "V-20" in personal.value.context["rules"]


def test_sim_group_c_requires_approval_live_always_blocks() -> None:
    """V-20 a/b/c: sim needs approved gate; live rejects C even when approved."""
    # (a) sim + C without ref → reject
    with pytest.raises(TftError) as no_ref:
        load("sim", overrides={"policy.riot_approval_ref": None})
    assert "V-20" in no_ref.value.context["rules"]
    # (a) sim + C without ack → reject
    with pytest.raises(TftError) as no_ack:
        load("sim", overrides={"safety.riot_policy_acknowledged": False})
    assert "V-20" in no_ack.value.context["rules"]
    # (b) sim + riot_approved + ref + ack + C → valid (env yaml)
    ok = load("sim")
    assert ok.config.policy.profile is PolicyProfile.RIOT_APPROVED
    assert ok.config.policy.riot_approval_ref
    assert ok.config.safety.riot_policy_acknowledged is True
    assert ok.config.advisor.features.shop_marks is True
    # (c) live + riot_approved + ref + ack + C → still blocked
    with pytest.raises(TftError) as live_c:
        FeaturePolicy.resolve(
            profile=PolicyProfile.RIOT_APPROVED,
            adapter_type=Mode.LIVE_ADVISOR,
            features={
                feature: feature is AdvisorFeature.AUGMENT_HINT for feature in AdvisorFeature
            },
            riot_approval_ref="REF-TEST",
            riot_policy_acknowledged=True,
        )
    assert live_c.value.code is ErrorCode.SAFETY_VIOLATION
    assert live_c.value.context["rules"] == ["V-20"]


def test_live_rejects_group_c_even_when_riot_approved() -> None:
    """D-5: live_advisor + any group C flag is V-20 even with profile/ref/ack."""
    with pytest.raises(TftError) as caught:
        FeaturePolicy.resolve(
            profile=PolicyProfile.RIOT_APPROVED,
            adapter_type=Mode.LIVE_ADVISOR,
            features={
                feature: feature is AdvisorFeature.AUGMENT_HINT for feature in AdvisorFeature
            },
            riot_approval_ref="REF-TEST",
            riot_policy_acknowledged=True,
        )
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    assert caught.value.context["rules"] == ["V-20"]

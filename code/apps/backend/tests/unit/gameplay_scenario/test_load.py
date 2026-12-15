"""Scenario load and validation. Every invalid class becomes one SCENARIO_INVALID."""

import copy
from pathlib import Path

import pytest
import yaml
from tests.decision_factory import SCENARIO_PATH, fresh_engine, mini_catalog

from tft_automation.gameplay_scenario import ScenarioEngine
from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError

pytestmark = pytest.mark.unit


def _raw() -> dict[str, object]:
    loaded = yaml.safe_load(SCENARIO_PATH.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _text(exc: TftError) -> str:
    errors = exc.context["errors"]
    assert isinstance(errors, list)
    return " | ".join(str(item) for item in errors)


def _invalid(body: dict[str, object]) -> str:
    engine = fresh_engine()
    with pytest.raises(TftError) as caught:
        engine.validate(body, strict=True, tft_set=mini_catalog().tft_set)
    assert caught.value.code is ErrorCode.SCENARIO_INVALID
    return _text(caught.value)


def test_default_scenario_loads() -> None:
    scenario = fresh_engine().load(SCENARIO_PATH, strict=True, tft_set="fixture_mini")
    raw = _raw()
    assert scenario.scenario_id == "default-sim-v1"
    assert scenario.tft_set == "fixture_mini"
    assert scenario.target_units == ("c_bramble", "c_moss", "c_flint")
    assert scenario.items.recipes_wanted == ("i_rage", "i_shiv")
    assert "surrender_at_stage" not in raw
    assert abs(sum(scenario.augments.weights.model_dump().values()) - 1.0) < 0.001


def test_unknown_champion_item_and_augment() -> None:
    champ = copy.deepcopy(_raw())
    champ["target_units"] = ["missing_champ"]
    assert "unknown champion missing_champ" in _invalid(champ)
    item = copy.deepcopy(_raw())
    assert isinstance(item["items"], dict)
    item["items"]["recipes_wanted"] = ["missing_item"]
    assert "unknown item missing_item" in _invalid(item)
    augment = copy.deepcopy(_raw())
    assert isinstance(augment["augments"], dict)
    augment["augments"]["priority_list"] = ["missing_aug"]
    assert "unknown augment missing_aug" in _invalid(augment)


def test_stage_weight_formation_and_surrender_key() -> None:
    missing = copy.deepcopy(_raw())
    missing["milestones"] = ["9-9"]
    assert "not in round_schedule" in _invalid(missing)
    bad = copy.deepcopy(_raw())
    assert isinstance(bad["economy"], dict)
    bad["economy"]["level_up_rules"] = [{"from_stage": "nope", "target_level": 4, "gold_min": 1}]
    assert "<stage>-<round>" in _invalid(bad)
    weights = copy.deepcopy(_raw())
    assert isinstance(weights["augments"], dict)
    weights["augments"]["weights"] = {"priority": 0.5, "tier": 0.5, "comp_fit": 0.5}
    assert "augments.weights" in _invalid(weights)
    cells = copy.deepcopy(_raw())
    assert isinstance(cells["board"], dict)
    cells["board"]["formation"] = {"tank": ["A1", "A1"], "carry": ["E1", "A8"]}
    text = _invalid(cells)
    assert "duplicate formation cell A1" in text
    assert "invalid formation cell 'E1'" in text
    assert "invalid formation cell 'A8'" in text
    surrendered = copy.deepcopy(_raw())
    surrendered["surrender_at_stage"] = "3-5"
    assert "surrender_at_stage is not allowed" in _invalid(surrendered)


def test_one_error_collects_every_problem() -> None:
    body = copy.deepcopy(_raw())
    body["target_units"] = ["missing_champ"]
    body["tft_set"] = "other_set"
    body["surrender_at_stage"] = "3-5"
    assert isinstance(body["augments"], dict)
    body["augments"]["weights"] = {"priority": 0.2, "tier": 0.2, "comp_fit": 0.2}
    text = _invalid(body)
    assert "unknown champion missing_champ" in text
    assert "does not match catalog" in text
    assert "surrender_at_stage is not allowed" in text
    assert "augments.weights" in text


def test_strict_false_allows_unknown_ids_but_not_bad_weights() -> None:
    body = copy.deepcopy(_raw())
    body["target_units"] = ["missing_champ"]
    scenario = fresh_engine().validate(body, strict=False, tft_set="fixture_mini")
    assert scenario.target_units == ("missing_champ",)
    body["augments"] = copy.deepcopy(_raw()["augments"])
    assert isinstance(body["augments"], dict)
    body["augments"]["weights"] = {"priority": 1, "tier": 1, "comp_fit": 1}
    engine = fresh_engine()
    with pytest.raises(TftError) as caught:
        engine.validate(body, strict=False, tft_set="fixture_mini")
    assert "augments.weights" in _text(caught.value)


def test_root_carousel_yaml_and_missing_file(tmp_path: Path) -> None:
    engine = fresh_engine()
    with pytest.raises(TftError) as root:
        engine.validate(["nope"], strict=True, tft_set="fixture_mini")
    assert "mapping" in _text(root.value)
    body = copy.deepcopy(_raw())
    assert isinstance(body["items"], dict)
    body["items"]["carousel_priority"] = ["not_a_real_token"]
    assert "unknown carousel_priority" in _invalid(body)
    broken = tmp_path / "broken.yaml"
    broken.write_text(":\n  - [", encoding="utf-8")
    with pytest.raises(TftError) as yaml_error:
        engine.load(broken, strict=True, tft_set="fixture_mini")
    assert yaml_error.value.code is ErrorCode.SCENARIO_INVALID
    with pytest.raises(TftError) as missing:
        engine.load(tmp_path / "absent.yaml", strict=True)
    assert missing.value.code is ErrorCode.SCENARIO_INVALID


def test_shape_edges_known_carousel_ids_and_lookup_errors() -> None:
    known = copy.deepcopy(_raw())
    assert isinstance(known["items"], dict)
    known["items"]["carousel_priority"] = ["i_rod", "c_bramble"]
    loaded = fresh_engine().validate(known, strict=True, tft_set="fixture_mini")
    assert loaded.items.carousel_priority == ("i_rod", "c_bramble")

    broken = copy.deepcopy(_raw())
    broken["economy"] = []
    broken["board"] = []
    broken["items"] = "tray"
    broken["augments"] = None
    broken["milestones"] = "2-1"
    broken["target_units"] = "c_bramble"
    assert "economy" in _invalid(broken)

    empty_weights = copy.deepcopy(_raw())
    assert isinstance(empty_weights["augments"], dict)
    empty_weights["augments"]["weights"] = {}
    assert "weights" in _invalid(empty_weights)
    bad_weights = copy.deepcopy(_raw())
    assert isinstance(bad_weights["augments"], dict)
    bad_weights["augments"]["weights"] = []
    assert "weights" in _invalid(bad_weights)

    flagged = copy.deepcopy(_raw())
    assert isinstance(flagged["augments"], dict)
    flagged["augments"]["weights"] = {"priority": True, "tier": 0.2, "comp_fit": 0.2}
    flagged["augments"]["comp_tags"] = ["aug_gold"]
    assert isinstance(flagged["board"], dict)
    flagged["board"]["formation"] = {"tank": "A1"}
    flagged["board"]["roles"] = ["c_bramble"]
    assert isinstance(flagged["economy"], dict)
    flagged["economy"]["level_up_rules"] = [{"from_stage": 3}]
    shape = _invalid(flagged)
    assert "must be a stage label" in shape
    assert "must be a list" in shape
    cluster = copy.deepcopy(_raw())
    assert isinstance(cluster["board"], dict)
    cluster["board"]["formation"] = "cluster"
    assert "formation" in _invalid(cluster)

    class _Boom:
        def __init__(self, inner: object) -> None:
            self._inner = inner

        def champion(self, champion_id: str) -> None:
            raise TftError(
                ErrorCode.CATALOG_MISSING,
                ErrorClass.FATAL,
                {},
                message=champion_id,
            )

        def __getattr__(self, name: str) -> object:
            return getattr(self._inner, name)

    engine = ScenarioEngine(_Boom(mini_catalog()))
    with pytest.raises(TftError) as caught:
        engine.validate(_raw(), strict=True, tft_set="fixture_mini")
    assert "unknown champion" in _text(caught.value)

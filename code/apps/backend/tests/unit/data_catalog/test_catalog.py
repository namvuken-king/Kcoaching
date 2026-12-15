"""Catalog schema, cross-references, aliases, and set swap."""

import json
import shutil
from pathlib import Path

import pytest
from tests.support import CODE_ROOT, load

from tft_automation.data_catalog.loader import load_catalog, load_local
from tft_automation.data_catalog.prune import prune_templates
from tft_automation.shared.enums import ErrorCode
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType

pytestmark = pytest.mark.unit

_MINI = CODE_ROOT / "apps" / "backend" / "tests" / "fixtures" / "catalog" / "fixture_mini"
_ALT = CODE_ROOT / "apps" / "backend" / "tests" / "fixtures" / "catalog" / "fixture_alt"
_ALIAS = CODE_ROOT / "data" / "catalog_aliases.yaml"


def test_fixture_mini_loads_and_resolves_aliases() -> None:
    catalog = load_catalog(load("test").config.data_catalog, CODE_ROOT)
    assert catalog.tft_set == "fixture_mini"
    assert catalog.economy_rules().bench_size == 9
    assert catalog.economy_rules().shop_size == 5
    assert catalog.champion("c_bramble") is not None
    assert catalog.item("i_rage") is not None
    assert catalog.augment("aug_gold") is not None
    assert catalog.augment("aug_gold_alt") is not None
    assert catalog.augment("Vàng thêm") is not None
    assert catalog.augment("Extra Gold") is not None
    assert catalog.augment("aug_gold_alt").id == "aug_gold"  # type: ignore[union-attr]
    assert "silver" in catalog.augment_tiers()
    assert catalog.recipes()[0].result == "i_rage"
    assert catalog.effect_groups()[0].id == "attack_speed"
    assert catalog.old_season_classes() == ("old_champ_z", "old_item_z")
    assert catalog.round_schedule()[0].kind == "PVE"
    assert catalog.round_schedule()[0].stage == "1-1"


def test_unknown_key_is_tracked_and_optional() -> None:
    catalog = load_local(
        _MINI, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=False
    )
    assert catalog.champion("missing_champ") is None
    assert catalog.item("missing_item") is None
    assert catalog.augment("missing_aug") is None
    assert catalog.champion("old_champ_z") is None
    unknown = {(row.kind, row.key, row.old_season) for row in catalog.unknown_keys()}
    assert ("champion", "missing_champ", False) in unknown
    assert ("champion", "old_champ_z", True) in unknown
    assert catalog.is_old_season("old_champ_z") is True


def test_fail_on_unknown_key_raises() -> None:
    catalog = load_local(
        _MINI, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=True
    )
    with pytest.raises(TftError) as caught:
        catalog.item("nope")
    assert caught.value.code is ErrorCode.CATALOG_MISSING
    assert caught.value.context["event"] == EventType.UNKNOWN_CATALOG_KEY.value
    assert caught.value.context["key"] == "nope"


def test_round_schedule_differs_by_set() -> None:
    mini = load_local(
        _MINI, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=False
    )
    alt = load_local(_ALT, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=False)
    assert mini.tft_set != alt.tft_set
    assert mini.round_schedule()[0].kind != alt.round_schedule()[0].kind
    assert [row.stage for row in mini.round_schedule()] != [
        row.stage for row in alt.round_schedule()
    ]
    assert alt.old_season_classes() == ("old_champ_alt",)
    assert alt.augment("Vàng thêm") is None


def test_missing_directory_is_catalog_missing(tmp_path: Path) -> None:
    with pytest.raises(TftError) as caught:
        load_local(
            tmp_path / "absent",
            alias_file=_ALIAS,
            requested_version="latest",
            fail_on_unknown_key=False,
        )
    assert caught.value.code is ErrorCode.CATALOG_MISSING


def test_invalid_schema_is_catalog_missing(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    (root / "champions.yaml").write_text("champions:\n  - {id: c_only}\n", encoding="utf-8")
    with pytest.raises(TftError) as caught:
        load_local(root, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=False)
    assert caught.value.code is ErrorCode.CATALOG_MISSING
    assert caught.value.context["file"] == "champions"


def test_recipe_must_reference_items(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    (root / "recipes.yaml").write_text(
        "recipes:\n  - {components: [i_bow, i_rod], result: missing_item}\n",
        encoding="utf-8",
    )
    with pytest.raises(TftError) as caught:
        load_local(root, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=False)
    assert "missing_item" in " ".join(caught.value.context["problems"])  # type: ignore[arg-type]


def test_alias_must_reference_augment(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    (root / "aliases.yaml").write_text(
        "tft_set: fixture_mini\naliases:\n  - {alias: ghost, augment_id: missing_aug}\n",
        encoding="utf-8",
    )
    with pytest.raises(TftError) as caught:
        load_local(root, alias_file=None, requested_version="latest", fail_on_unknown_key=False)
    assert any("missing_aug" in problem for problem in caught.value.context["problems"])  # type: ignore[union-attr]


def test_json_document_is_accepted(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    payload = json.loads(
        json.dumps({"champions": [{"id": "c_bramble", "cost": 1, "traits": ["t_grove"]}]})
    )
    # Keep the full champion list so cross-checks still pass.
    text = (root / "champions.yaml").read_text(encoding="utf-8")
    (root / "champions.yaml").unlink()
    import yaml

    loaded = yaml.safe_load(text)
    (root / "champions.json").write_text(json.dumps(loaded), encoding="utf-8")
    catalog = load_local(
        root, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=False
    )
    assert catalog.champion("c_nova") is not None
    del payload


def test_version_mismatch(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    (root / "manifest.yaml").write_text("tft_set: fixture_mini\nversion: other\n", encoding="utf-8")
    with pytest.raises(TftError) as caught:
        load_local(root, alias_file=_ALIAS, requested_version="wanted", fail_on_unknown_key=False)
    assert caught.value.code is ErrorCode.CATALOG_MISSING


def test_remote_sources_are_not_implemented() -> None:
    for source in ("community_dragon", "data_dragon"):
        with pytest.raises(TftError) as caught:
            load("test", {"data_catalog.source": source})
            load_catalog(
                load("test", {"data_catalog.source": source}).config.data_catalog, CODE_ROOT
            )
        assert caught.value.code is ErrorCode.CATALOG_MISSING
        assert "OQ-06" in str(caught.value)


def test_cache_directory_wins_over_fixture(tmp_path: Path) -> None:
    cached = tmp_path / "fixture_mini"
    shutil.copytree(_MINI, cached)
    schedule = (cached / "round_schedule.yaml").read_text(encoding="utf-8")
    (cached / "round_schedule.yaml").write_text(
        schedule.replace("kind: PVE", "kind: CAROUSEL", 1), encoding="utf-8"
    )
    loaded = load("test", {"data_catalog.cache_dir": str(tmp_path)})
    catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
    assert catalog.round_schedule()[0].kind == "CAROUSEL"


def test_prune_drops_ids_outside_the_set() -> None:
    catalog = load_local(
        _MINI, alias_file=_ALIAS, requested_version="latest", fail_on_unknown_key=False
    )
    manifest = prune_templates(catalog, ["c_bramble", "old_champ_z", "not_in_set", "aug_gold"])
    assert manifest.kept == ("c_bramble", "aug_gold")
    assert manifest.dropped == ("old_champ_z", "not_in_set")
    assert manifest.tft_set == "fixture_mini"


def test_missing_alias_file(tmp_path: Path) -> None:
    with pytest.raises(TftError) as caught:
        load_local(
            _MINI,
            alias_file=tmp_path / "nope.yaml",
            requested_version="latest",
            fail_on_unknown_key=False,
        )
    assert caught.value.code is ErrorCode.CATALOG_MISSING


def _copy(tmp_path: Path) -> Path:
    dest = tmp_path / "set"
    shutil.copytree(_MINI, dest)
    return dest

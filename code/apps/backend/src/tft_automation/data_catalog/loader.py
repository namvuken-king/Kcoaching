"""Load one tft_set from YAML or JSON. Remote sources raise TODO(OQ-06)."""

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from tft_automation.config.schema_ops import DataCatalogConfig
from tft_automation.data_catalog.documents import (
    AliasFile,
    AliasRow,
    AugmentFile,
    ChampionFile,
    EffectFile,
    ItemFile,
    ManifestFile,
    OldSeasonFile,
    RecipeFile,
    RoundFile,
    TraitFile,
)
from tft_automation.data_catalog.errors import catalog_missing
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.data_catalog.sources import load_remote_source
from tft_automation.data_catalog.validate import validate_catalog
from tft_automation.shared.contracts.catalog import EconomyRules
from tft_automation.shared.models.base import ApiModel

_FILES = (
    "manifest",
    "champions",
    "items",
    "recipes",
    "effect_groups",
    "augments",
    "traits",
    "round_schedule",
    "economy_rules",
    "old_season_classes",
)
_LATEST = "latest"


def load_catalog(
    config: DataCatalogConfig,
    code_root: Path,
    *,
    catalog_root: Path | None = None,
) -> LocalCatalog:
    """Resolve a set directory, then load it. Cache is preferred over the test fixture."""
    tft_set = (config.tft_set or "").strip()
    if not tft_set:
        raise catalog_missing("data_catalog.tft_set is empty", tft_set=config.tft_set)
    if config.source != "local":
        return load_remote_source(config.source, tft_set, config.version)
    alias_path = _resolve(code_root, config.alias_file)
    roots = _roots(code_root, config, tft_set, catalog_root)
    for root in roots:
        if (root / "manifest.yaml").is_file() or (root / "manifest.json").is_file():
            return load_local(
                root,
                alias_file=alias_path,
                requested_version=config.version,
                fail_on_unknown_key=config.fail_on_unknown_key,
            )
    raise catalog_missing(
        f"catalog {tft_set} was not found",
        tft_set=tft_set,
        searched=tuple(str(path) for path in roots),
    )


def load_local(
    root: Path,
    *,
    alias_file: Path | None,
    requested_version: str,
    fail_on_unknown_key: bool,
) -> LocalCatalog:
    """Read and validate one set directory. Missing files are CATALOG_MISSING."""
    if not root.is_dir():
        raise catalog_missing("catalog directory is missing", path=str(root))
    manifest = _model(ManifestFile, _read(root, "manifest"), "manifest")
    if requested_version != _LATEST and manifest.version != requested_version:
        raise catalog_missing(
            f"catalog version {manifest.version} does not match {requested_version}",
            tft_set=manifest.tft_set,
            version=manifest.version,
        )
    champions = _model(ChampionFile, _read(root, "champions"), "champions").champions
    items = _model(ItemFile, _read(root, "items"), "items").items
    recipes = _model(RecipeFile, _read(root, "recipes"), "recipes").recipes
    groups = _model(EffectFile, _read(root, "effect_groups"), "effect_groups").effect_groups
    augments = _model(AugmentFile, _read(root, "augments"), "augments").augments
    traits = _model(TraitFile, _read(root, "traits"), "traits").traits
    rounds = _model(RoundFile, _read(root, "round_schedule"), "round_schedule").rounds
    economy = _model(EconomyRules, _read(root, "economy_rules"), "economy_rules")
    old_season = _model(OldSeasonFile, _read(root, "old_season_classes"), "old_season_classes")
    aliases = _alias_map(root, alias_file, manifest.tft_set)
    validate_catalog(
        tft_set=manifest.tft_set,
        champions=champions,
        items=items,
        recipes=recipes,
        groups=groups,
        augments=augments,
        traits=traits,
        rounds=rounds,
        economy=economy,
        aliases=aliases,
        old_season=old_season.old_season_classes,
    )
    mapping = {row.alias: row.augment_id for row in aliases}
    return LocalCatalog(
        tft_set=manifest.tft_set,
        version=manifest.version,
        champions=champions,
        items=items,
        recipes=recipes,
        effect_groups=groups,
        augments=augments,
        traits=traits,
        rounds=rounds,
        economy=economy,
        aliases=mapping,
        old_season=old_season.old_season_classes,
        fail_on_unknown_key=fail_on_unknown_key,
    )


def _roots(
    code_root: Path,
    config: DataCatalogConfig,
    tft_set: str,
    catalog_root: Path | None,
) -> tuple[Path, ...]:
    roots: list[Path] = []
    if catalog_root is not None:
        roots.append(catalog_root)
    roots.append(_resolve(code_root, config.cache_dir) / tft_set)
    roots.append(code_root / "apps" / "backend" / "tests" / "fixtures" / "catalog" / tft_set)
    return tuple(roots)


def _alias_map(root: Path, alias_file: Path | None, tft_set: str) -> tuple[AliasRow, ...]:
    rows: list[AliasRow] = []
    local = _optional(root, "aliases")
    if local is not None:
        rows.extend(_scoped(_model(AliasFile, local, "aliases"), tft_set))
    if alias_file is None:
        return tuple(rows)
    if not alias_file.is_file():
        raise catalog_missing("alias file is missing", path=str(alias_file))
    rows.extend(_scoped(_model(AliasFile, _parse(alias_file), "alias_file"), tft_set))
    return tuple(rows)


def _scoped(document: AliasFile, tft_set: str) -> tuple[AliasRow, ...]:
    if document.tft_set not in (None, tft_set):
        return ()
    return document.aliases


def _read(root: Path, stem: str) -> Any:
    for suffix in (".yaml", ".yml", ".json"):
        path = root / f"{stem}{suffix}"
        if path.is_file():
            return _parse(path)
    raise catalog_missing(f"missing catalog file {stem}", file=stem, files=_FILES)


def _optional(root: Path, stem: str) -> Any | None:
    for suffix in (".yaml", ".yml", ".json"):
        path = root / f"{stem}{suffix}"
        if path.is_file():
            return _parse(path)
    return None


def _parse(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        loaded: Any = json.loads(text)
    else:
        loaded = yaml.safe_load(text)
    if not isinstance(loaded, dict):
        raise catalog_missing(f"{path.name} must be a mapping", file=path.name)
    return loaded


def _model[ModelT: ApiModel](model: type[ModelT], data: Any, file_name: str) -> ModelT:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise catalog_missing(
            f"invalid catalog file {file_name}",
            file=file_name,
            errors=exc.error_count(),
        ) from exc


def _resolve(root: Path, configured: str) -> Path:
    path = Path(configured)
    if path.is_absolute():
        return path
    return root / path

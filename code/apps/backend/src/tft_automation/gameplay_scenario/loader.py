"""Load a scenario file and collect every problem into one SCENARIO_INVALID."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import yaml
from pydantic import ValidationError

from tft_automation.gameplay_scenario.schema import Scenario
from tft_automation.shared.contracts.protocols import CatalogReader
from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError
from tft_automation.shared.stage import StagePoint

_CELL = re.compile(r"^[A-D][1-7]$")
_CAROUSEL_TOKENS = frozenset({"component_for_recipes_wanted", "target_unit"})
_WEIGHT_TOLERANCE = 0.001


def load_scenario(
    path: Path,
    catalog: CatalogReader,
    *,
    strict: bool,
    tft_set: str | None,
) -> Scenario:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        _fail([f"cannot read scenario file: {exc}"], str(path))
    try:
        loaded: object = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        _fail([f"invalid YAML: {exc}"], str(path))
    return validate_scenario(loaded, catalog, strict=strict, tft_set=tft_set, source=str(path))


def validate_scenario(
    data: object,
    catalog: CatalogReader,
    *,
    strict: bool,
    tft_set: str | None,
    source: str,
) -> Scenario:
    errors: list[str] = []
    if not isinstance(data, dict):
        _fail(["scenario root must be a mapping"], source)
    body = dict(data)
    if "surrender_at_stage" in body:
        errors.append("surrender_at_stage is not allowed in the scenario file")
        body.pop("surrender_at_stage")
    model: Scenario | None = None
    try:
        model = Scenario.model_validate(body)
    except ValidationError as exc:
        errors.extend(_pydantic_errors(exc))
    errors.extend(_semantic(body, catalog, strict=strict, tft_set=tft_set))
    if errors or model is None:
        _fail(errors or ["scenario is invalid"], source)
    return model


def _semantic(
    data: dict[str, object],
    catalog: CatalogReader,
    *,
    strict: bool,
    tft_set: str | None,
) -> list[str]:
    errors: list[str] = []
    _check_set(data, tft_set, errors)
    _check_weights(data, errors)
    _check_formation(data, errors)
    _check_stages(data, catalog, errors)
    if strict:
        _check_refs(data, catalog, errors)
    return errors


def _check_set(data: dict[str, object], tft_set: str | None, errors: list[str]) -> None:
    raw = data.get("tft_set")
    if tft_set is not None and isinstance(raw, str) and raw != tft_set:
        errors.append(f"tft_set {raw} does not match catalog {tft_set}")


def _check_weights(data: dict[str, object], errors: list[str]) -> None:
    augments = data.get("augments")
    if not isinstance(augments, dict):
        return
    weights = augments.get("weights")
    if not isinstance(weights, dict) or not weights:
        return
    numbers: list[float] = []
    for value in weights.values():
        if isinstance(value, bool) or not isinstance(value, int | float):
            return
        numbers.append(float(value))
    total = sum(numbers)
    if abs(total - 1.0) > _WEIGHT_TOLERANCE:
        errors.append(f"augments.weights sum to {total}, expected 1.0 ± {_WEIGHT_TOLERANCE}")


def _check_formation(data: dict[str, object], errors: list[str]) -> None:
    board = data.get("board")
    if not isinstance(board, dict):
        return
    formation = board.get("formation")
    if not isinstance(formation, dict):
        return
    seen: set[str] = set()
    for role, cells in formation.items():
        if not isinstance(cells, list):
            errors.append(f"board.formation.{role} must be a list")
            continue
        for cell in cells:
            if not isinstance(cell, str) or _CELL.fullmatch(cell) is None:
                errors.append(f"invalid formation cell {cell!r}")
                continue
            if cell in seen:
                errors.append(f"duplicate formation cell {cell}")
            seen.add(cell)


def _check_stages(data: dict[str, object], catalog: CatalogReader, errors: list[str]) -> None:
    schedule = {row.stage for row in catalog.round_schedule()}
    for loc, value in _stage_fields(data):
        if not isinstance(value, str):
            errors.append(f"{loc} must be a stage label")
            continue
        try:
            StagePoint.parse(value)
        except ValueError:
            errors.append(f"{loc} {value!r} is not <stage>-<round>")
            continue
        if value not in schedule:
            errors.append(f"{loc} {value} is not in round_schedule")


def _stage_fields(data: dict[str, object]) -> list[tuple[str, object]]:
    found: list[tuple[str, object]] = []
    economy = data.get("economy")
    if isinstance(economy, dict):
        found.extend(
            _rule_stages(
                economy.get("level_up_rules"),
                "economy.level_up_rules",
                ("from_stage",),
            )
        )
        found.extend(
            _rule_stages(
                economy.get("roll_rules"),
                "economy.roll_rules",
                ("from_stage", "to_stage"),
            )
        )
    milestones = data.get("milestones")
    if isinstance(milestones, list):
        for index, label in enumerate(milestones):
            found.append((f"milestones.{index}", label))
    return found


def _rule_stages(raw: object, prefix: str, fields: tuple[str, ...]) -> list[tuple[str, object]]:
    found: list[tuple[str, object]] = []
    if not isinstance(raw, list):
        return found
    for index, rule in enumerate(raw):
        if not isinstance(rule, dict):
            continue
        for field in fields:
            if field in rule:
                found.append((f"{prefix}.{index}.{field}", rule[field]))
    return found


def _check_refs(data: dict[str, object], catalog: CatalogReader, errors: list[str]) -> None:
    _require(catalog.champion, _strings(data, "target_units"), "champion", errors)
    items = data.get("items")
    if isinstance(items, dict):
        _require(catalog.champion, _strings(items, "priority"), "champion", errors)
        _require(catalog.item, _strings(items, "recipes_wanted"), "item", errors)
        _require(catalog.item, _strings(items, "choice_priority"), "item", errors)
        _carousel(items.get("carousel_priority"), catalog, errors)
    augments = data.get("augments")
    if isinstance(augments, dict):
        _require(catalog.augment, _strings(augments, "priority_list"), "augment", errors)
        tags = augments.get("comp_tags")
        if isinstance(tags, dict):
            _require(
                catalog.augment,
                [key for key in tags if isinstance(key, str)],
                "augment",
                errors,
            )
    board = data.get("board")
    if isinstance(board, dict):
        roles = board.get("roles")
        if isinstance(roles, dict):
            _require(
                catalog.champion,
                [key for key in roles if isinstance(key, str)],
                "champion",
                errors,
            )


def _carousel(raw: object, catalog: CatalogReader, errors: list[str]) -> None:
    for token in _as_strings(raw):
        if token in _CAROUSEL_TOKENS:
            continue
        if _known(catalog.item, token) or _known(catalog.champion, token):
            continue
        errors.append(f"unknown carousel_priority {token}")


def _require(
    lookup: Callable[[str], object],
    keys: list[str],
    kind: str,
    errors: list[str],
) -> None:
    for key in keys:
        if not _known(lookup, key):
            errors.append(f"unknown {kind} {key}")


def _known(lookup: Callable[[str], object], key: str) -> bool:
    try:
        return lookup(key) is not None
    except TftError:
        return False


def _strings(data: dict[str, object], field: str) -> list[str]:
    return _as_strings(data.get(field))


def _as_strings(raw: object) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, str)]


def _pydantic_errors(exc: ValidationError) -> list[str]:
    rendered: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ()))
        rendered.append(f"{loc}: {err.get('msg', 'invalid')}")
    return rendered


def _fail(errors: list[str], source: str) -> NoReturn:
    raise TftError(
        ErrorCode.SCENARIO_INVALID,
        ErrorClass.FATAL,
        {"errors": errors, "source": source},
        message="scenario is invalid",
    )

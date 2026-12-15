"""ModelContractChecker. A channel or class mismatch is FATAL (R-11)."""

import json
from pathlib import Path
from typing import Any

from pydantic import Field

from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.base import ApiModel


class ModelContract(ApiModel):
    """``output_channels`` must equal ``box_channels + len(classes)``."""

    schema_version: int = Field(ge=1)
    tft_set: str = Field(min_length=1)
    box_channels: int = Field(ge=0)
    output_channels: int = Field(ge=0)
    classes: tuple[str, ...] = ()


class ModelContractChecker:
    """Validate ``model_contract.json`` when it is present. Absence means template-only."""

    def __init__(self, models_dir: Path, catalog: LocalCatalog) -> None:
        self.path = models_dir / "model_contract.json"
        self.catalog = catalog
        self.contract: ModelContract | None = None
        self.check()

    def check(self) -> None:
        if not self.path.is_file():
            self.contract = None
            return
        try:
            payload: Any = json.loads(self.path.read_text(encoding="utf-8"))
            contract = ModelContract.model_validate(payload)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            raise _mismatch(f"model contract is unreadable: {exc}", self.path) from exc
        expected = contract.box_channels + len(contract.classes)
        if contract.output_channels != expected:
            raise _mismatch(
                f"output_channels {contract.output_channels} != {expected}",
                self.path,
            )
        if contract.tft_set != self.catalog.tft_set:
            raise _mismatch(
                f"contract set {contract.tft_set} != {self.catalog.tft_set}",
                self.path,
            )
        known = set(self.catalog.champion_ids())
        known.update(self.catalog.item_ids())
        known.update(self.catalog.augment_ids())
        unknown = [name for name in contract.classes if name not in known]
        if unknown:
            raise _mismatch("contract classes are outside the catalog", self.path)
        self.contract = contract


def _mismatch(message: str, path: Path) -> TftError:
    return TftError(
        ErrorCode.MODEL_CONTRACT_MISMATCH,
        ErrorClass.FATAL,
        {"path": str(path), "message": message},
        message=message,
    )

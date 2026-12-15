"""R-09: keep template ids that belong to one tft_set and drop the rest.

TODO(OQ-06): icon bytes are not fetched. The manifest is the prune result.
"""

from collections.abc import Sequence

from pydantic import Field

from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.models.base import ApiModel


class PruneManifest(ApiModel):
    tft_set: str = Field(min_length=1)
    kept: tuple[str, ...]
    dropped: tuple[str, ...]


def prune_templates(catalog: LocalCatalog, template_ids: Sequence[str]) -> PruneManifest:
    """Drop ids that are not champions, items, or augments of this set."""
    known = set(catalog.champion_ids()) | set(catalog.item_ids()) | set(catalog.augment_ids())
    kept = tuple(item for item in template_ids if item in known)
    dropped = tuple(item for item in template_ids if item not in known)
    return PruneManifest(tft_set=catalog.tft_set, kept=kept, dropped=dropped)

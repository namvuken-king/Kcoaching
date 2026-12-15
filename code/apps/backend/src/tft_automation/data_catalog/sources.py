"""Remote catalog sources. TODO(OQ-06): not implemented; local files are the only loader."""

from tft_automation.data_catalog.errors import catalog_missing
from tft_automation.data_catalog.reader import LocalCatalog


def load_remote_source(source: str, tft_set: str, version: str) -> LocalCatalog:
    """Community Dragon and Data Dragon stay unwired until the set and license are confirmed."""
    raise catalog_missing(
        f"TODO(OQ-06): {source} catalog loader is not implemented",
        source=source,
        tft_set=tft_set,
        version=version,
        todo="OQ-06",
    )

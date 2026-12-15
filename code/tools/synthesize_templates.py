"""Write synthetic templates under code/data/templates. TODO(OQ-06)."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "apps" / "backend" / "src"
sys.path.insert(0, str(_SRC))

from tft_automation.config.loader import load_config  # noqa: E402
from tft_automation.data_catalog.loader import load_catalog  # noqa: E402
from tft_automation.game_state_recognition.layout import load_layout  # noqa: E402
from tft_automation.game_state_recognition.templates import sync_templates  # noqa: E402


def main() -> int:
    loaded = load_config("test", config_dir=_ROOT / "config")
    catalog = load_catalog(loaded.config.data_catalog, _ROOT)
    layout = load_layout(_ROOT / loaded.config.recognition.layout_profile)
    dest = _ROOT / loaded.config.recognition.templates_dir
    manifest = sync_templates(catalog, dest, layout)
    print(f"kept={len(manifest.kept)} dropped={len(manifest.dropped)} dir={dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

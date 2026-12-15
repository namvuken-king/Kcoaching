"""R-09: prune recognition template ids down to one tft_set.

The script reads a local catalog and a list of candidate ids, then writes a manifest of
ids to keep and ids to drop. It does not download icons.

TODO(OQ-06): Community Dragon / Data Dragon art is not wired. Real set ids are unconfirmed.
"""

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="prune_templates")
    parser.add_argument("--catalog-root", type=Path, required=True)
    parser.add_argument("--ids", type=Path, required=True, help="JSON list or one id per line")
    parser.add_argument("--alias-file", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    code_root = Path(__file__).resolve().parents[1]
    src = code_root / "apps" / "backend" / "src"
    sys.path.insert(0, str(src))
    from tft_automation.data_catalog.loader import load_local
    from tft_automation.data_catalog.prune import prune_templates

    catalog = load_local(
        args.catalog_root,
        alias_file=args.alias_file,
        requested_version="latest",
        fail_on_unknown_key=False,
    )
    manifest = prune_templates(catalog, _ids(args.ids))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(f"kept={len(manifest.kept)} dropped={len(manifest.dropped)}\n")
    return 0


def _ids(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8").strip()
    if text.startswith("["):
        loaded = json.loads(text)
        if not isinstance(loaded, list):
            raise SystemExit("ids file must be a JSON list")
        return [str(item) for item in loaded]
    return [line.strip() for line in text.splitlines() if line.strip()]


if __name__ == "__main__":
    raise SystemExit(main())

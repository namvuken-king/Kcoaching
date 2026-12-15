"""Export core model JSON Schemas into code/packages/schemas."""

import sys
from pathlib import Path


def main() -> int:
    code_root = Path(__file__).resolve().parents[1]
    src = code_root / "apps" / "backend" / "src"
    sys.path.insert(0, str(src))
    from tft_automation.config.export_schemas import export_schemas

    written = export_schemas(code_root / "packages" / "schemas")
    for path in written:
        sys.stdout.write(f"{path.name}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Run one scripted simulator match against fixture_mini.

Virtual time advances without sleeping unless ``--sleep`` is set. The result is not
evidence about a real TFT match. TODO(OQ-06): the set schedule is illustrative.
"""

import argparse
import sys
from pathlib import Path
from typing import TextIO

from tft_automation.config.loader import load_config
from tft_automation.config.merge import coerce_scalar
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.shared.contracts.wiring import AdapterContext
from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError
from tft_automation.simulator.adapter import SimulatorAdapter
from tft_automation.simulator.scripted import run_scripted_match


def main(
    argv: list[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    args = _parser().parse_args(argv)
    try:
        loaded = load_config(
            args.env,
            config_dir=args.config_dir,
            overrides=_sets(args.set) or None,
        )
        catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
        sleeper = _sleep if args.sleep else None
        adapter = SimulatorAdapter(loaded.config, catalog, sleeper=sleeper)
        adapter.open(
            AdapterContext(session_id="ses_20260101000000_demo", config_hash=loaded.config_hash)
        )
        seed = loaded.config.session.seed_start if args.seed is None else args.seed
        adapter.start_match(seed)
        result = run_scripted_match(adapter, loaded.config, catalog)
    except TftError as exc:
        err.write(f"{exc.code.value}: {exc}\n")
        return 1
    out.write(f"match_id={result.match_id}\n")
    out.write(f"seed={result.seed}\n")
    out.write(f"match_end_reason={result.match_end_reason.value}\n")
    out.write(f"placement={result.placement}\n")
    out.write(f"hp_final={result.hp_final}\n")
    out.write(f"final_stage={result.final_stage}\n")
    out.write(f"augments={','.join(result.augments_chosen)}\n")
    actions = ",".join(f"{key.value}:{value}" for key, value in sorted(result.actions.items()))
    out.write(f"actions={actions}\n")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="demo_sim_match")
    parser.add_argument("--env", default="test")
    parser.add_argument("--config-dir", type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--set", action="append", default=[])
    parser.add_argument("--sleep", action="store_true")
    return parser


def _sets(items: list[str]) -> dict[str, object]:
    overrides: dict[str, object] = {}
    for item in items:
        if "=" not in item:
            raise TftError(
                ErrorCode.CFG_INVALID,
                ErrorClass.FATAL,
                {"rules": ["SCHEMA"], "set": item},
                message=f"invalid --set {item!r}",
            )
        key, raw = item.split("=", 1)
        overrides[key.strip()] = coerce_scalar(raw)
    return overrides


def _sleep(seconds: float) -> None:
    import time

    time.sleep(seconds)


if __name__ == "__main__":
    raise SystemExit(main())

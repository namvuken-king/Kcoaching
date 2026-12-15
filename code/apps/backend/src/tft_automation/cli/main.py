"""Minimal CLI: print the version, or load one environment and print its summary."""

import argparse
import sys
from pathlib import Path
from typing import TextIO

from tft_automation.config.loader import load_config
from tft_automation.config.merge import coerce_scalar
from tft_automation.shared.constants import PACKAGE_VERSION, SCHEMA_VERSION
from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError


def main(
    argv: list[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    args = _parser().parse_args(argv)
    if args.version or args.command is None:
        out.write(f"tft_automation {PACKAGE_VERSION}\n")
        out.write(f"schema_version={SCHEMA_VERSION}\n")
        return 0
    if args.command == "label":
        from tft_automation.cli.label_frames import main as label_main

        return label_main(args.rest)
    if args.command == "benchmark-replay":
        from tft_automation.cli.benchmark_replay import main as bench_main

        return bench_main(args.rest)
    try:
        overrides = _sets(args.set)
        loaded = load_config(args.env, config_dir=args.config_dir, overrides=overrides or None)
    except TftError as exc:
        err.write(f"{exc.code.value}: {exc}\n")
        return 1
    config = loaded.config
    out.write(f"environment={config.environment.value}\n")
    out.write(f"adapter={config.adapter.type.value}\n")
    out.write(f"policy_profile={config.policy.profile.value}\n")
    out.write(f"config_hash={loaded.config_hash}\n")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tft-automation")
    parser.add_argument("--version", action="store_true")
    commands = parser.add_subparsers(dest="command")
    config = commands.add_parser("config")
    config.add_argument("--env", required=True)
    config.add_argument("--config-dir", type=Path)
    config.add_argument("--set", action="append", default=[])
    label = commands.add_parser("label")
    label.add_argument("rest", nargs=argparse.REMAINDER)
    bench = commands.add_parser("benchmark-replay")
    bench.add_argument("rest", nargs=argparse.REMAINDER)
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


if __name__ == "__main__":
    raise SystemExit(main())

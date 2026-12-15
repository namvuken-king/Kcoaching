"""Benchmark replay recognition against ``benchmarks/baseline.json``.

Gate: no accuracy field may drop more than 1 percentage point.
NFR-05 is reported separately and is not claimed for the synthetic mini set.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import TextIO

from tft_automation.config.loader import load_config
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.game_state_recognition.benchmark import (
    evaluate_dataset,
    load_baseline,
    write_report,
)
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.shared.enums import Mode
from tft_automation.shared.errors import TftError


def main(
    argv: list[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    parser = argparse.ArgumentParser(prog="python -m tft_automation.cli.benchmark_replay")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--split", default="test")
    parser.add_argument("--baseline", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--env", default="test")
    parser.add_argument("--config-dir", type=Path, default=None)
    parser.add_argument("--write-baseline", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        loaded = load_config(
            args.env,
            config_dir=args.config_dir,
            overrides={"adapter.type": "replay"},
        )
        catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
        recognizer = GameStateRecognizer(
            loaded.config,
            catalog,
            loaded.code_root,
            source=Mode.REPLAY,
        )
        report = evaluate_dataset(
            args.dataset,
            recognizer,
            split=args.split,
            targets=loaded.config.quality.accuracy,
        )
    except (TftError, OSError, ValueError) as exc:
        err.write(f"{exc}\n")
        return 1
    if args.write_baseline is not None:
        args.write_baseline.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "dataset": args.dataset.name,
            "split": args.split,
            "accuracy": report["accuracy"],
            "weak_rate": report["weak_rate"],
            "nfr05_met": False,
            "dataset_kind": report["dataset_kind"],
        }
        args.write_baseline.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    baseline = None
    if args.baseline is not None and args.baseline.is_file():
        baseline = load_baseline(args.baseline)
    dest = args.output_dir or args.dataset
    failures = write_report(report, dest, baseline)
    frames = report["frames"]
    met = report["nfr05_met"]
    weak = report["weak_rate"]
    summary = f"frames={frames} nfr05_met={met} weak_rate={weak}\n"
    out.write(summary)
    if failures:
        for failure in failures:
            err.write(failure + "\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Append or validate ``labels.jsonl``. Player names are redacted by default."""

import argparse
import json
import sys
from pathlib import Path
from typing import TextIO

from tft_automation.game_state_recognition.labels import append_label, validate_labels
from tft_automation.shared.models.labels import LabeledState, LabelRecord


def main(
    argv: list[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    parser = argparse.ArgumentParser(prog="tft-automation label")
    commands = parser.add_subparsers(dest="action", required=True)
    append = commands.add_parser("append")
    append.add_argument("--dataset", type=Path, required=True)
    append.add_argument("--frame-id", required=True)
    append.add_argument("--state", required=True, help="JSON object for labeled_state")
    append.add_argument("--notes", default="")
    append.add_argument("--split", default="test")
    append.add_argument("--no-redact", action="store_true")
    check = commands.add_parser("validate")
    check.add_argument("--dataset", type=Path, required=True)
    args = parser.parse_args(argv)
    dataset = args.dataset
    if args.action == "validate":
        problems = validate_labels(dataset / "labels.jsonl")
        if problems:
            for problem in problems:
                err.write(problem + "\n")
            return 1
        out.write("ok\n")
        return 0
    try:
        payload = json.loads(args.state)
        state = LabeledState.model_validate(payload)
        record = LabelRecord(
            frame_id=args.frame_id,
            labeled_state=state,
            notes=args.notes,
            split=args.split,
        )
    except (json.JSONDecodeError, ValueError) as exc:
        err.write(f"invalid label: {exc}\n")
        return 1
    stored = append_label(dataset / "labels.jsonl", record, redact=not args.no_redact)
    out.write(stored.frame_id + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

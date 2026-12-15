"""Read and append ``labels.jsonl`` lines."""

from pathlib import Path

from tft_automation.shared.models.labels import LabelRecord, parse_label_line, redact_player_name


def read_labels(path: Path) -> tuple[LabelRecord, ...]:
    if not path.is_file():
        return ()
    records: list[LabelRecord] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(parse_label_line(line))
    return tuple(records)


def append_label(path: Path, record: LabelRecord, *, redact: bool = True) -> LabelRecord:
    """Append one line. Player names are redacted unless ``redact`` is false."""
    stored = redact_player_name(record) if redact else record
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(stored.model_dump_json() + "\n")
    return stored


def validate_labels(path: Path) -> tuple[str, ...]:
    """Return human-readable problems. An empty tuple means the file parses."""
    if not path.is_file():
        return (f"missing {path}",)
    problems: list[str] = []
    seen: set[str] = set()
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = parse_label_line(line)
        except ValueError as exc:
            problems.append(f"line {index}: {exc}")
            continue
        if record.frame_id in seen:
            problems.append(f"line {index}: duplicate frame_id {record.frame_id}")
        seen.add(record.frame_id)
    return tuple(problems)

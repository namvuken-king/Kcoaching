"""Thin JSON, Markdown, and HTML reports from a saved session."""

from html import escape
from pathlib import Path

from tft_automation.reporting.repository import ResultRepository
from tft_automation.shared.models.results import MatchResult, RoundMilestone
from tft_automation.shared.models.session import SessionRecord


class ReportArtifacts:
    def __init__(self, paths: dict[str, Path]) -> None:
        self.paths = paths


class ReportGenerator:
    """Writes one file per requested format under ``output_dir``."""

    def __init__(self, repository: ResultRepository, output_dir: Path) -> None:
        self._repository = repository
        self._output = output_dir

    def generate(self, session_id: str, formats: tuple[str, ...]) -> ReportArtifacts:
        record, matches = self._repository.load_session(session_id)
        self._output.mkdir(parents=True, exist_ok=True)
        body = _payload(record, matches)
        written: dict[str, Path] = {}
        if "json" in formats:
            path = self._output / f"{session_id}.json"
            path.write_text(_json(body), encoding="utf-8")
            written["json"] = path
        if "md" in formats:
            path = self._output / f"{session_id}.md"
            path.write_text(_markdown(record, matches), encoding="utf-8")
            written["md"] = path
        if "html" in formats:
            path = self._output / f"{session_id}.html"
            path.write_text(_html(record, matches), encoding="utf-8")
            written["html"] = path
        return ReportArtifacts(written)


def _payload(record: SessionRecord, matches: tuple[MatchResult, ...]) -> dict[str, object]:
    return {
        "session_id": record.session_id,
        "policy_profile": record.policy_profile.value,
        "enabled_features": [item.value for item in record.enabled_features],
        "session_end_reason": None
        if record.session_end_reason is None
        else record.session_end_reason.value,
        "matches_done": record.matches_done,
        "matches": [_match(item) for item in matches],
    }


def _match(item: MatchResult) -> dict[str, object]:
    return {
        "match_id": item.match_id,
        "placement": item.placement,
        "match_end_reason": item.match_end_reason.value,
        "final_stage": item.final_stage,
        "actions": {key.value: value for key, value in item.actions.items()},
        "augments_chosen": list(item.augments_chosen),
        "errors_count": item.errors_count,
        "timeline": [_mark(mark) for mark in item.timeline],
    }


def _mark(mark: RoundMilestone) -> dict[str, object]:
    return {"stage": mark.stage, "kind": mark.kind.value, "tick": mark.tick}


def _json(body: dict[str, object]) -> str:
    import json

    return json.dumps(body, indent=2)


def _markdown(record: SessionRecord, matches: tuple[MatchResult, ...]) -> str:
    lines = [
        f"# Session {record.session_id}",
        "",
        f"- policy_profile: {record.policy_profile.value}",
        f"- session_end_reason: {_reason(record)}",
        f"- matches_done: {record.matches_done}",
        "",
        "## Matches",
        "",
        "| match | placement | reason | stage |",
        "| --- | --- | --- | --- |",
    ]
    for item in matches:
        reason = item.match_end_reason.value
        lines.append(f"| {item.match_id} | {item.placement} | {reason} | {item.final_stage} |")
    lines.extend(["", "## Timeline", ""])
    for item in matches:
        lines.append(f"### {item.match_id}")
        for mark in item.timeline:
            lines.append(f"- {mark.stage} {mark.kind.value}")
    lines.append("")
    return "\n".join(lines)


def _html(record: SessionRecord, matches: tuple[MatchResult, ...]) -> str:
    rows = []
    for item in matches:
        rows.append(
            "<tr>"
            f"<td>{escape(item.match_id)}</td>"
            f"<td>{escape(str(item.placement))}</td>"
            f"<td>{escape(item.match_end_reason.value)}</td>"
            f"<td>{escape(str(item.final_stage))}</td>"
            "</tr>"
        )
    table = "".join(rows)
    return (
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>session</title></head><body>"
        f"<h1>{escape(record.session_id)}</h1>"
        f"<p>policy_profile: {escape(record.policy_profile.value)}</p>"
        f"<p>session_end_reason: {escape(_reason(record))}</p>"
        "<table><thead><tr><th>match</th><th>placement</th><th>reason</th><th>stage</th></tr></thead>"
        f"<tbody>{table}</tbody></table></body></html>"
    )


def _reason(record: SessionRecord) -> str:
    if record.session_end_reason is None:
        return ""
    return record.session_end_reason.value

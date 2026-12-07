"""Markdown/JSON reports for the optional LiveMCP integration tests."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = REPO_ROOT / "reports" / "livemcp"
SNAPSHOT_DIR = REPORT_DIR / "snapshots"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_project_report(
    record: dict[str, Any],
    reference_snapshot: dict[str, Any],
    converted_snapshot: dict[str, Any],
) -> Path:
    project = str(record["project"])
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    _write(
        SNAPSHOT_DIR / f"{project}-reference.json",
        json.dumps(reference_snapshot, indent=2, ensure_ascii=False) + "\n",
    )
    _write(
        SNAPSHOT_DIR / f"{project}-converted.json",
        json.dumps(converted_snapshot, indent=2, ensure_ascii=False) + "\n",
    )
    record = dict(record)
    record.setdefault("recorded_at", datetime.now(timezone.utc).isoformat())
    _write(
        REPORT_DIR / f"{project}.json",
        json.dumps(record, indent=2, ensure_ascii=False) + "\n",
    )
    _write(REPORT_DIR / f"{project}.md", render_project(record))
    return REPORT_DIR / f"{project}.md"


def render_project(record: dict[str, Any]) -> str:
    lines = [
        f"# LiveMCP integration — `{record['project']}`",
        "",
        f"Recorded: `{record.get('recorded_at', '')}`",
        "",
        "| Check | Result |",
        "| --- | --- |",
        _row("XML validated", record["xml_validated"]),
        _row("Semantic validation passed", record["semantic_validation_passed"]),
        _row("Ableton loaded successfully", record["ableton_loaded"]),
        _row("MCP verified (structure)", record["mcp_verified"]),
        _row(
            "Playback verified (transport only)",
            record["playback_verified"],
            false_label="NOT VERIFIED",
        ),
        _row(
            "Save/Reopen verified",
            record["save_reopen_verified"],
            false_label="NOT POSSIBLE",
        ),
        f"| Manual verification required | {_yes_no(record['manual_required'])} |",
        "",
        f"Structural differences: **{record['structural_difference_count']}**  ",
        f"Parameter differences (warning): **{record['parameter_difference_count']}**",
        "",
    ]
    if record.get("playback_detail"):
        lines += [f"Playback: {record['playback_detail']}", ""]
    if record.get("save_reopen_detail"):
        lines += [f"Save/Reopen: {record['save_reopen_detail']}", ""]
    if record.get("audio_export_detail"):
        lines += [f"Audio export: {record['audio_export_detail']}", ""]

    differences = record.get("differences", [])
    lines += ["## Differences", ""]
    if not differences:
        lines += ["No differences outside the ignored/volatile fields.", ""]
    else:
        lines += ["| Path | Reference | Converted | Category |", "| --- | --- | --- | --- |"]
        for difference in differences[:100]:
            lines.append(
                "| `{path}` | `{reference}` | `{converted}` | {category} |".format(
                    path=difference["path"],
                    reference=_short(difference["reference"]),
                    converted=_short(difference["converted"]),
                    category=difference["category"],
                )
            )
        if len(differences) > 100:
            lines += ["", f"Only the first 100 of {len(differences)} differences are shown."]
        lines.append("")

    coverage = record.get("coverage", {})
    lines += ["## Snapshot coverage", ""]
    lines.append(
        f"- Tracks fully snapshotted: {coverage.get('fully_snapshotted_tracks', 0)}"
        f" / {coverage.get('track_count', 0)}"
    )
    partial = coverage.get("partial_tracks", [])
    if partial:
        for item in partial:
            lines.append(
                f"- Partial track {item.get('index')} (`{item.get('name')}`): "
                f"{item.get('reason')}"
            )
    lines.append("")

    errors = coverage.get("errors", [])
    if errors:
        lines += ["## MCP endpoint errors (expected where noted)", ""]
        for error in errors[:20]:
            lines.append(
                f"- `{error.get('command')}` {error.get('params')}: "
                f"{error.get('error')}"
            )
        if len(errors) > 20:
            lines.append(f"- … {len(errors) - 20} more")
        lines.append("")

    lines += ["## Known MCP limitations", ""]
    for limitation in coverage.get("limitations", []):
        lines.append(f"- {limitation}")
    lines.append("")

    lines += ["## Still requires manual verification", ""]
    for item in record.get("manual_required", []):
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)


def write_capabilities_report(
    capabilities: list[dict[str, Any]],
    *,
    version: dict[str, Any] | None,
    notes: list[str],
) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "live_version": version,
        "capabilities": capabilities,
        "notes": notes,
    }
    _write(
        REPORT_DIR / "capabilities.json",
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
    )
    lines = [
        "# LiveMCP capability report",
        "",
    ]
    if version:
        lines.append(
            "Ableton Live: `{major_version}.{minor_version}.{bugfix_version}`".format(
                **version
            )
        )
        lines.append("")
    lines += [
        "| Feature | Status | Handlers / evidence |",
        "| --- | --- | --- |",
    ]
    for capability in capabilities:
        lines.append(
            "| {feature} | {status} | {evidence} |".format(
                feature=capability["feature"],
                status=capability["status"],
                evidence=capability["evidence"],
            )
        )
    lines += ["", "## Notes", ""]
    for note in notes:
        lines.append(f"- {note}")
    lines.append("")
    path = REPORT_DIR / "capabilities.md"
    _write(path, "\n".join(lines))
    return path


def write_summary() -> Path | None:
    records = []
    if REPORT_DIR.exists():
        for path in sorted(REPORT_DIR.glob("*.json")):
            if path.name in {"capabilities.json", "summary.json"}:
                continue
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if "project" in record:
                records.append(record)
    if not records:
        return None
    records.sort(key=lambda record: record["project"])
    lines = [
        "# LiveMCP integration summary",
        "",
        f"Recorded: `{datetime.now(timezone.utc).isoformat()}`",
        "",
        "| Project | XML validated | Semantic validation | Ableton loaded | MCP verified | Playback | Save/Reopen | Manual verification required |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for record in records:
        lines.append(
            "| `{project}` | {xml} | {semantic} | {loaded} | {mcp} | {playback} | {save} | {manual} |".format(
                project=record["project"],
                xml=_yes_no(record["xml_validated"]),
                semantic=_yes_no(record["semantic_validation_passed"]),
                loaded=_yes_no(record["ableton_loaded"]),
                mcp=_yes_no(record["mcp_verified"]),
                playback="TRANSPORT ONLY"
                if record["playback_verified"]
                else "OPEN",
                save="NOT POSSIBLE"
                if not record["save_reopen_verified"]
                else "PASS",
                manual=_yes_no(record["manual_required"]),
            )
        )
    lines += [
        "",
        "Legend: `YES`/`NO` reflect the automated MCP run. `TRANSPORT ONLY` means",
        "start/stop was observed through LiveMCP; it does not prove that audio was",
        "audible or correct. `NOT POSSIBLE` means the installed LiveMCP has no save",
        "handler and macOS UI automation is not permitted in this environment.",
        "",
    ]
    summary = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "projects": records,
    }
    _write(
        REPORT_DIR / "summary.json",
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
    )
    path = REPORT_DIR / "summary.md"
    _write(path, "\n".join(lines))
    return path


def _row(label: str, value: bool, *, false_label: str = "FAIL") -> str:
    return f"| {label} | {'PASS' if value else false_label} |"


def _yes_no(value: Any) -> str:
    if isinstance(value, list):
        return "YES" if value else "NO"
    return "YES" if value else "NO"


def _short(value: Any, limit: int = 60) -> str:
    text = repr(value)
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text.replace("|", "\\|")

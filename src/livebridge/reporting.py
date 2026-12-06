"""Human-readable and machine-readable conversion reports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .converter import ConversionResult
from .residuals import (
    classify_comparison,
    format_residual_classification_markdown,
)


def _rule_lines(result: ConversionResult) -> list[str]:
    lines = [
        "| Rule | Applied | Changes | Details |",
        "| --- | --- | ---: | --- |",
    ]
    for outcome in result.outcomes:
        details = "; ".join(outcome.details) or "—"
        lines.append(
            f"| `{outcome.rule_id}` | {'yes' if outcome.applied else 'no'} | "
            f"{outcome.changes} | {details} |"
        )
    return lines


def _issue_lines(result: ConversionResult) -> list[str]:
    lines: list[str] = []
    for issue in result.analysis.issues:
        rule = f" [{issue.rule_id}]" if issue.rule_id else ""
        lines.append(f"- **{issue.severity}** ({issue.category}){rule}: {issue.message}")
    return lines or ["None."]


def _validation_lines(result: ConversionResult) -> list[str]:
    lines = ["| Check | Result | Message |", "| --- | --- | --- |"]
    for check in result.validation.checks:
        lines.append(
            f"| `{check.name}` | {'PASS' if check.ok else 'FAIL'} | {check.message} |"
        )
    return lines


def _content_lines(result: ConversionResult) -> list[str]:
    content = result.content
    source = content.source
    converted = content.converted
    lines = [
        f"Result: **{'PASS' if content.ok else 'FAIL'}**",
        "",
        "| Metric | Source | Converted |",
        "| --- | ---: | ---: |",
        f"| Tracks | {len(source.tracks)} | {len(converted.tracks)} |",
        f"| Scenes | {len(source.scenes)} | {len(converted.scenes)} |",
        f"| MIDI clips | {source.midi_clip_count} | {converted.midi_clip_count} |",
        f"| MIDI notes | {source.midi_note_count} | {converted.midi_note_count} |",
        f"| Audio clips | {source.audio_clip_count} | {converted.audio_clip_count} |",
        f"| Warp markers | {source.warp_marker_count} | {converted.warp_marker_count} |",
        f"| Arrangement clips | {len(source.arrangement_clips)} | "
        f"{len(converted.arrangement_clips)} |",
        f"| Locators | {len(source.locators)} | {len(converted.locators)} |",
        f"| Automation envelopes | {len(source.automation)} | "
        f"{len(converted.automation)} |",
        f"| Devices | {len(source.devices)} | {len(converted.devices)} |",
        f"| Plugin devices | "
        f"{sum(1 for item in source.devices.values() if item['kind'] == 'plugin')} | "
        f"{sum(1 for item in converted.devices.values() if item['kind'] == 'plugin')} |",
        f"| Routing entries | {len(source.routing)} | {len(converted.routing)} |",
        f"| Sample references | {len(source.sample_references)} | "
        f"{len(converted.sample_references)} |",
        "",
        f"- Tempo: `{source.tempo}` -> `{converted.tempo}`",
        f"- Time signature id: `{source.time_signature}` -> "
        f"`{converted.time_signature}`",
    ]
    if content.differences:
        lines += ["", "Differences:", ""]
        for difference in content.differences:
            lines.append(
                f"- **{difference.category}** `{difference.key}`: "
                f"{difference.message}"
            )
    return lines


def _residual_lines(result: ConversionResult) -> list[str]:
    if result.residual is None:
        return [
            "No target template was supplied, so no residual comparison is available.",
        ]
    summary = result.residual.summary
    lines = [
        "| Metric | Count |",
        "| --- | ---: |",
    ]
    for key, value in summary.items():
        lines.append(f"| {key} | {value} |")
    lines.append("")
    if summary.get("schema_changes"):
        lines.append(
            f"{summary['schema_changes']} non-volatile difference(s) remain against "
            "the target template. Inspect the JSON report before opening the file."
        )
    else:
        lines.append(
            "No non-volatile structural differences remain against the target "
            "template. This is not a compatibility proof."
        )
    return lines


def format_conversion_markdown(result: ConversionResult) -> str:
    status = "PASS" if result.validation.ok else "FAIL"
    lines = [
        "# LiveBridge conversion report",
        "",
        "> LiveBridge cannot prove Ableton compatibility. Only opening the "
        "converted project in the target Live version can do that.",
        "",
        "## Summary",
        "",
        f"- Status: **{status}**",
        f"- Mode: `{result.mode}`",
        f"- Dry run: {'yes' if result.dry_run else 'no'}",
        f"- Written: {'yes' if result.written else 'no'}",
        f"- Source: `{result.source['path']}`",
        f"- Source SHA-256 (compressed): `{result.source['sha256_compressed']}`",
        f"- Source unchanged: {'yes' if result.source['unchanged'] else 'NO'}",
        f"- Target profile: {result.target['creator']} "
        f"(`{result.target['minor_version']}`, schema "
        f"{result.target['schema_change_count']})",
        f"- Target template: `{result.target['source']}`",
    ]
    if result.output_path is not None:
        lines.append(f"- Output: `{result.output_path}`")
        lines.append(f"- Output SHA-256: `{result.output_sha256}`")
    if result.dry_run:
        lines.append("- Output: not written (dry run)")

    lines += ["", "## Analysis issues", ""]
    lines += _issue_lines(result)

    lines += ["", "## Applied rules", ""]
    lines += _rule_lines(result)

    lines += ["", "## Validation", ""]
    lines += _validation_lines(result)

    if result.validation.warnings:
        lines += ["", "### Validation warnings", ""]
        lines += [f"- {warning}" for warning in result.validation.warnings]

    lines += ["", "## Content preservation", ""]
    lines += _content_lines(result)

    if result.warnings:
        lines += ["", "### Converter warnings", ""]
        lines += [f"- {warning}" for warning in result.warnings]

    lines += ["", "## Residual differences vs target template", ""]
    lines += _residual_lines(result)

    if result.residual is not None:
        lines += [
            "",
            format_residual_classification_markdown(
                classify_comparison(result.residual)
            ),
        ]

    lines += [
        "",
        "## Required manual verification",
        "",
        "1. Open the converted file in the target Ableton Live version.",
        "2. Check that the project loads without repair or upgrade prompts.",
        "3. Verify tracks, clips, notes, devices, automation, tempo and references.",
        "4. Save a copy under a new name and compare it with the original project.",
        "5. Record the result; until then the conversion is unverified.",
        "",
    ]
    return "\n".join(lines)


def write_conversion_json(result: ConversionResult, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(result.as_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return destination


def write_conversion_markdown(result: ConversionResult, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(format_conversion_markdown(result), encoding="utf-8")
    return destination


def format_analysis_json(analysis: Any) -> str:
    return json.dumps(analysis.as_dict(), indent=2, ensure_ascii=False) + "\n"

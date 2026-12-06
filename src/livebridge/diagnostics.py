"""Read-only dry-run report for arbitrary Live 13 projects.

The dry run answers whether a project can be converted under the selected
policy before any output file is written.  It reuses the analyzer and, when
strict conversion is possible, a full in-memory conversion with content and
validation checks.  Reports are written next to the source by default while
the source project and its referenced samples are never touched.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .analyzer import AnalysisIssue, AnalysisResult
from .comparator import ComparisonReport
from .content import ContentVerification
from .converter import ConversionResult
from .residuals import (
    ResidualSummary,
    classify_comparison,
    format_residual_classification_markdown,
)
from .validator import ValidationResult


def default_report_base(source: str | Path) -> Path:
    """Return the default report base path next to the original project."""
    path = Path(source)
    return path.with_name(f"{path.stem}.livebridge-report")


def report_paths(base: str | Path) -> tuple[Path, Path]:
    base_path = Path(base)
    suffix = base_path.suffix.lower()
    if suffix == ".json":
        return base_path, base_path.with_suffix(".md")
    if suffix == ".md":
        return base_path.with_suffix(".json"), base_path
    # Append instead of using ``with_suffix`` so that a base such as
    # ``project.livebridge-report`` keeps its full name.
    return (
        base_path.with_name(base_path.name + ".json"),
        base_path.with_name(base_path.name + ".md"),
    )


def _content_counts(snapshot: Any) -> dict[str, int]:
    return {
        "tracks": len(snapshot.tracks),
        "scenes": len(snapshot.scenes),
        "session_clips": len(snapshot.session_clips),
        "arrangement_clips": len(snapshot.arrangement_clips),
        "locators": len(snapshot.locators),
        "automation_envelopes": len(snapshot.automation),
        "devices": len(snapshot.devices),
        "routing_entries": len(snapshot.routing),
        "sample_references": len(snapshot.sample_references),
        "midi_clips": snapshot.midi_clip_count,
        "midi_notes": snapshot.midi_note_count,
        "audio_clips": snapshot.audio_clip_count,
        "warp_markers": snapshot.warp_marker_count,
    }


def _issue_rows(issues: list[AnalysisIssue]) -> list[str]:
    rows = ["| Severity | Category | Rule | Message |", "| --- | --- | --- | --- |"]
    for issue in issues:
        rows.append(
            f"| {issue.severity} | {issue.category} | "
            f"{issue.rule_id or '—'} | {issue.message} |"
        )
    return rows


def _assessment_rows(analysis: AnalysisResult) -> list[str]:
    rows = [
        "| Rule | Applicable | Risk | Blocking | Details |",
        "| --- | ---: | --- | --- | --- |",
    ]
    for assessment in analysis.rule_assessments:
        details = "; ".join(assessment.get("details", [])) or "—"
        unresolved = "; ".join(assessment.get("unresolved", []))
        if unresolved:
            details = f"{details}; unresolved: {unresolved}"
        rows.append(
            f"| `{assessment['rule_id']}` | {assessment['applicable']} | "
            f"{assessment['effective_risk']} | "
            f"{'yes' if assessment['blocking'] else 'no'} | {details} |"
        )
    return rows


def _validation_rows(validation: ValidationResult) -> list[str]:
    rows = ["| Check | Result | Message |", "| --- | --- | --- |"]
    for check in validation.checks:
        rows.append(
            f"| `{check.name}` | {'PASS' if check.ok else 'FAIL'} | "
            f"{check.message} |"
        )
    return rows


@dataclass
class DryRunReport:
    source: str
    mode: str
    analysis: AnalysisResult
    conversion: ConversionResult | None = None
    template: str | None = None
    blocked: bool = False
    block_reason: str | None = None
    residual_classification: ResidualSummary = field(
        default_factory=ResidualSummary
    )

    @property
    def residual(self) -> ComparisonReport | None:
        return self.conversion.residual if self.conversion is not None else None

    @property
    def validation(self) -> ValidationResult | None:
        return self.conversion.validation if self.conversion is not None else None

    @property
    def content(self) -> ContentVerification | None:
        return self.conversion.content if self.conversion is not None else None

    @property
    def verdict(self) -> str:
        if self.blocked:
            return "BLOCKED"
        if self.validation is not None and not self.validation.ok:
            return "FAIL"
        if self.analysis.strict_ready:
            return "STRICT READY"
        return "REVIEW REQUIRED"

    @property
    def ok(self) -> bool:
        return not self.blocked and (
            self.validation is None or self.validation.ok
        )

    def as_dict(self) -> dict[str, Any]:
        conversion_payload = None
        if self.conversion is not None:
            content = self.conversion.content
            conversion_payload = {
                "ok": self.conversion.ok,
                "written": self.conversion.written,
                "output_path": (
                    str(self.conversion.output_path)
                    if self.conversion.output_path
                    else None
                ),
                "rules": [
                    {
                        "rule_id": outcome.rule_id,
                        "applied": outcome.applied,
                        "changes": outcome.changes,
                        "details": outcome.details,
                        "warnings": outcome.warnings,
                        "lossy_features": outcome.lossy_features,
                    }
                    for outcome in self.conversion.outcomes
                ],
                "validation": self.conversion.validation.as_dict(),
                "content": {
                    "ok": content.ok,
                    "source": _content_counts(content.source),
                    "converted": _content_counts(content.converted),
                    "differences": [
                        difference.as_dict()
                        for difference in content.differences
                    ],
                },
                "warnings": self.conversion.warnings,
            }
        return {
            "source": self.source,
            "target_template": self.template,
            "mode": self.mode,
            "verdict": self.verdict,
            "ok": self.ok,
            "blocked": self.blocked,
            "block_reason": self.block_reason,
            "analysis": self.analysis.as_dict(),
            "conversion": conversion_payload,
            "residual_summary": (
                self.residual.summary if self.residual is not None else None
            ),
            "residual_classification": self.residual_classification.as_dict(),
        }

    def markdown(self) -> str:
        analysis = self.analysis
        lines = [
            "# LiveBridge dry-run incompatibility report",
            "",
            "> This report is read-only. No project file, sample or Ableton "
            "installation was modified. A structural report is not a "
            "compatibility proof.",
            "",
            "## Verdict",
            "",
            f"- Result: **{self.verdict}**",
            f"- Mode: `{self.mode}`",
            f"- Source: `{self.source}`",
            f"- Target template: `{self.template or 'none'}`",
            f"- Source version: Live {analysis.source_version.get('label')} "
            f"(beta={analysis.source_version.get('is_beta')})",
            f"- Strict-ready: {'yes' if analysis.strict_ready else 'no'}",
        ]
        if self.block_reason:
            lines.append(f"- Blocked because: {self.block_reason}")
        lines += ["", "## Features", "", "| Feature | Value |", "| --- | ---: |"]
        for key, value in analysis.features.items():
            lines.append(f"| {key} | {value} |")

        errors = [issue for issue in analysis.issues if issue.severity == "error"]
        warnings = [
            issue for issue in analysis.issues if issue.severity == "warning"
        ]
        info = [issue for issue in analysis.issues if issue.severity == "info"]

        lines += ["", "## Blocking incompatibilities", ""]
        lines += _issue_rows(errors) if errors else ["None."]
        lines += ["", "## Warnings", ""]
        lines += _issue_rows(warnings) if warnings else ["None."]
        if info:
            lines += ["", "## Information", ""]
            lines += _issue_rows(info)

        lines += ["", "## Rule assessments", ""]
        lines += _assessment_rows(analysis)

        if self.validation is not None:
            lines += ["", "## Validation", ""]
            lines += _validation_rows(self.validation)
            if self.validation.warnings:
                lines += ["", "### Validation warnings", ""]
                lines += [f"- {warning}" for warning in self.validation.warnings]

        if self.content is not None:
            content = self.content
            lines += [
                "",
                "## Content preservation",
                "",
                f"Result: **{'PASS' if content.ok else 'FAIL'}**",
                "",
                f"- MIDI clips: {content.source.midi_clip_count} → "
                f"{content.converted.midi_clip_count}",
                f"- MIDI notes: {content.source.midi_note_count} → "
                f"{content.converted.midi_note_count}",
                f"- Audio clips: {content.source.audio_clip_count} → "
                f"{content.converted.audio_clip_count}",
                f"- Warp markers: {content.source.warp_marker_count} → "
                f"{content.converted.warp_marker_count}",
                f"- Arrangement clips: {len(content.source.arrangement_clips)} → "
                f"{len(content.converted.arrangement_clips)}",
                f"- Automation envelopes: {len(content.source.automation)} → "
                f"{len(content.converted.automation)}",
                f"- Devices: {len(content.source.devices)} → "
                f"{len(content.converted.devices)}",
                f"- Sample references: {len(content.source.sample_references)} → "
                f"{len(content.converted.sample_references)}",
            ]
            if content.differences:
                lines += ["", "### Content differences", ""]
                for difference in content.differences:
                    lines.append(
                        f"- **{difference.category}** `{difference.key}`: "
                        f"{difference.message}"
                    )

        if self.residual is not None:
            summary = self.residual.summary
            lines += [
                "",
                "## Residual differences vs target template",
                "",
                f"- Non-volatile schema changes: {summary['schema_changes']}",
                f"- Volatile differences: {summary['volatile_changes']}",
                f"- Added / removed elements: {summary['added_elements']} / "
                f"{summary['removed_elements']}",
                "",
                format_residual_classification_markdown(
                    self.residual_classification
                ),
            ]

        lines += [
            "",
            "## Required manual verification",
            "",
            "1. Open the converted project in the target Ableton Live version.",
            "2. Check playback, clips, devices, plugins, automation and routing.",
            "3. Save a copy and reopen it; compare it with the original project.",
            "4. Record the result in the manual verification matrix.",
            "",
        ]
        return "\n".join(lines)


def build_dry_run_report(
    source: str,
    mode: str,
    analysis: AnalysisResult,
    *,
    template: str | None = None,
    conversion: ConversionResult | None = None,
    blocked: bool = False,
    block_reason: str | None = None,
) -> DryRunReport:
    return DryRunReport(
        source=source,
        mode=mode,
        analysis=analysis,
        conversion=conversion,
        template=template,
        blocked=blocked,
        block_reason=block_reason,
        residual_classification=classify_comparison(
            conversion.residual if conversion is not None else None
        ),
    )


def write_dry_run_report(
    report: DryRunReport, base: str | Path | None = None
) -> tuple[Path, Path]:
    json_path, markdown_path = report_paths(
        base if base is not None else default_report_base(report.source)
    )
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(report.as_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(report.markdown(), encoding="utf-8")
    return json_path, markdown_path

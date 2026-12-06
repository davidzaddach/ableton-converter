"""Conversion orchestration for LiveBridge.

The converter owns the safety policy:

* the source tree is deep-copied before any rule runs,
* the source file is hashed before and after conversion and must not change,
* strict mode aborts when a rule reports a blocking lossy feature,
* lossy mode requires an explicit opt-in,
* output is never written to the source path and never overwrites by default,
* validation runs before a file is written.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ElementTree
from copy import deepcopy

from .als_reader import AlsDocument, read_als, sha256_file
from .als_writer import default_output_path, serialize_als_xml, write_als
from .analyzer import AnalysisResult, analyze_document
from .comparator import ComparisonReport, compare_trees
from .content import ContentVerification, verify_content
from .rules.base import RuleContext, RuleOutcome, TargetProfile
from .rules.live13_to_live12 import DEFAULT_TARGET_PROFILE
from .rules.registry import get_rule_set
from .residuals import classify_comparison
from .validator import ValidationCheck, ValidationResult, validate_conversion

VALID_MODES = ("strict", "best-effort", "lossy")


class ConversionError(RuntimeError):
    """Base class for conversion failures."""


class ConversionBlockedError(ConversionError):
    """Strict mode refused a conversion because data would be lost."""

    def __init__(self, message: str, analysis: AnalysisResult | None = None):
        super().__init__(message)
        self.analysis = analysis


class ConversionValidationError(ConversionError):
    """Validation failed; no output was written."""

    def __init__(self, message: str, validation: ValidationResult):
        super().__init__(message)
        self.validation = validation


@dataclass
class ConversionOptions:
    mode: str = "strict"
    target: TargetProfile = field(default_factory=lambda: DEFAULT_TARGET_PROFILE)
    target_template: Path | None = None
    output: Path | None = None
    overwrite: bool = False
    dry_run: bool = False
    compare_to_template: bool = True

    def validate(self) -> None:
        if self.mode not in VALID_MODES:
            raise ConversionError(
                f"Unknown mode {self.mode!r}; expected one of {', '.join(VALID_MODES)}"
            )


@dataclass
class ConversionResult:
    source: dict[str, Any]
    target: dict[str, Any]
    mode: str
    dry_run: bool
    written: bool
    output_path: Path | None
    output_sha256: str | None
    analysis: AnalysisResult
    outcomes: list[RuleOutcome]
    validation: ValidationResult
    content: ContentVerification
    residual: ComparisonReport | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.validation.ok and (self.written or self.dry_run)

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "target": self.target,
            "mode": self.mode,
            "dry_run": self.dry_run,
            "written": self.written,
            "output_path": str(self.output_path) if self.output_path else None,
            "output_sha256": self.output_sha256,
            "ok": self.ok,
            "analysis": self.analysis.as_dict(),
            "rules": [
                {
                    "rule_id": outcome.rule_id,
                    "applied": outcome.applied,
                    "changes": outcome.changes,
                    "details": outcome.details,
                    "warnings": outcome.warnings,
                    "lossy_features": outcome.lossy_features,
                    "removed_paths": outcome.removed_paths,
                }
                for outcome in self.outcomes
            ],
            "validation": self.validation.as_dict(),
            "content": self.content.as_dict(),
            "residual": self.residual.as_dict() if self.residual else None,
            "residual_classification": classify_comparison(
                self.residual
            ).as_dict(),
            "warnings": self.warnings,
        }


def _most_common_value(root: Any, tag: str) -> str | None:
    from collections import Counter

    values = [
        element.attrib.get("Value")
        for element in root.iter(tag)
        if element.attrib.get("Value") is not None
    ]
    if not values:
        return None
    return Counter(values).most_common(1)[0][0]


def _resource_prefix(root: Any) -> str | None:
    for element in root.iter("Path"):
        value = element.attrib.get("Value", "")
        marker = ".app/Contents/App-Resources"
        if marker in value:
            return value[: value.index(marker) + len(marker)]
    return None


def resolve_target_profile(
    document: AlsDocument, template: AlsDocument | None
) -> TargetProfile:
    """Derive target metadata from a template, falling back to fixtures."""
    profile = DEFAULT_TARGET_PROFILE
    if template is not None:
        root = template.root
        profile = replace(
            profile,
            major_version=root.attrib.get("MajorVersion", profile.major_version),
            minor_version=root.attrib.get("MinorVersion", profile.minor_version),
            schema_change_count=root.attrib.get(
                "SchemaChangeCount", profile.schema_change_count
            ),
            creator=root.attrib.get("Creator", profile.creator),
            revision=root.attrib.get("Revision", profile.revision),
            source=f"target template {template.path}",
            view_state_fx_slot_count=(
                _most_common_value(root, "ViewStateFxSlotCount")
                or profile.view_state_fx_slot_count
            ),
            overwrite_protection_number=(
                _most_common_value(root, "OverwriteProtectionNumber")
                or profile.overwrite_protection_number
            ),
        )
        target_prefix = _resource_prefix(root)
        if target_prefix:
            profile = replace(profile, target_app_resources=target_prefix)

    source_prefix = _resource_prefix(document.root)
    if source_prefix:
        profile = replace(profile, source_app_resources=source_prefix)
    return profile


def _select_output(
    document: AlsDocument,
    options: ConversionOptions,
    target_label: str,
) -> Path:
    if options.output is not None:
        destination = options.output.expanduser()
        if destination.exists() and not options.overwrite:
            raise ConversionError(
                f"Output file already exists; refusing to overwrite: {destination}"
            )
        return destination
    return default_output_path(
        document.path, target_label=target_label, output_directory=None
    )


def convert_document(
    document: AlsDocument,
    options: ConversionOptions | None = None,
) -> ConversionResult:
    options = options or ConversionOptions()
    options.validate()
    if options.mode == "lossy" and not options.overwrite:
        # Lossy is allowed, but the caller still must opt in through the mode.
        pass

    template_document: AlsDocument | None = None
    if options.target_template is not None:
        template_document = read_als(options.target_template)
        if template_document.version.family != 12:
            raise ConversionError(
                "Target template must be a Live 12 project; "
                f"got family {template_document.version.family!r}"
            )

    rule_set = get_rule_set(document.version.family, 12)
    profile = resolve_target_profile(document, template_document)
    template_tree = template_document.tree if template_document is not None else None

    analysis = analyze_document(
        document, profile, target_template=template_tree
    )
    blocking_reasons = [
        f"{issue.rule_id}: {issue.message}"
        if issue.rule_id
        else f"{issue.category}: {issue.message}"
        for issue in analysis.errors
    ]
    if options.mode == "strict" and blocking_reasons:
        raise ConversionBlockedError(
            "Strict conversion refused because data would be lost: "
            + "; ".join(blocking_reasons),
            analysis=analysis,
        )

    source_sha_before = document.compressed_sha256
    working_root = deepcopy(document.root)
    context = RuleContext(
        root=working_root,
        target=profile,
        mode=options.mode,
        target_template=template_tree,
        project_dir=str(document.path.parent),
    )

    outcomes: list[RuleOutcome] = []
    warnings: list[str] = list(document.warnings)
    for rule in rule_set.rules:
        if options.mode not in rule.modes:
            warnings.append(
                f"Rule {rule.id} skipped because mode {options.mode!r} is not supported."
            )
            continue
        outcome = rule.apply(context)
        outcomes.append(outcome)
        warnings.extend(f"{rule.id}: {message}" for message in outcome.warnings)

    converted_tree = ElementTree(working_root)
    validation = validate_conversion(
        document.tree, converted_tree, outcomes, profile, mode=options.mode
    )
    content = verify_content(document.tree, converted_tree)
    validation.checks.append(
        ValidationCheck(
            "content_preservation",
            content.ok,
            "Tempo, tracks, clips, notes, automation, arrangement, samples and "
            "warp state are unchanged."
            if content.ok
            else f"{len(content.differences)} semantic content difference(s) "
            "detected; first: "
            + "; ".join(
                f"{difference.key}: {difference.message}"
                for difference in content.differences[:3]
            ),
        )
    )

    source_sha_after = sha256_file(document.path)
    if source_sha_after != source_sha_before:
        raise ConversionError(
            "Source file changed during conversion; refusing to continue. "
            f"Before={source_sha_before} after={source_sha_after}"
        )

    residual: ComparisonReport | None = None
    if options.compare_to_template and template_tree is not None:
        residual = compare_trees(converted_tree, template_tree)

    output_path: Path | None = None
    output_sha: str | None = None
    written = False
    if validation.ok and not options.dry_run:
        output_path = _select_output(document, options, "12")
        xml_bytes = serialize_als_xml(converted_tree)
        written_path = write_als(
            output_path,
            xml_bytes,
            source=document.path,
            overwrite=options.overwrite,
        )
        output_path = written_path
        output_sha = hashlib.sha256(written_path.read_bytes()).hexdigest()
        written = True

    result = ConversionResult(
        source={
            "path": str(document.path),
            "sha256_compressed": document.compressed_sha256,
            "sha256_xml": document.sha256,
            "version": document.version.as_dict(),
            "unchanged": source_sha_before == source_sha_after,
        },
        target=profile.as_dict(),
        mode=options.mode,
        dry_run=options.dry_run,
        written=written,
        output_path=output_path,
        output_sha256=output_sha,
        analysis=analysis,
        outcomes=outcomes,
        validation=validation,
        content=content,
        residual=residual,
        warnings=warnings,
    )

    if not validation.ok:
        raise ConversionValidationError(
            "Validation failed; no output was written: "
            + "; ".join(check.message for check in validation.errors),
            validation,
        )
    return result


def convert_file(
    path: str | Path, options: ConversionOptions | None = None
) -> ConversionResult:
    return convert_document(read_als(path), options)


def target_label_for(profile: TargetProfile) -> str:
    return str(profile.minor_version).split("_", 1)[0] or "12"

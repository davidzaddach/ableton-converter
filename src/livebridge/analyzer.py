"""Read-only feature analysis for a conversion attempt.

The analyzer answers a different question than the comparator: given a source
document and a target profile, which features are likely to survive, which are
known lossy, and which need a target template?  It never mutates the document.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from xml.etree.ElementTree import Element, ElementTree

from .als_reader import AlsDocument
from .inspector import inspect_document
from .rules.base import RuleContext, TargetProfile
from .rules.live13_to_live12 import RULES

@dataclass
class AnalysisIssue:
    severity: str
    category: str
    message: str
    path: str | None = None
    rule_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "severity": self.severity,
            "category": self.category,
            "message": self.message,
        }
        if self.path:
            data["path"] = self.path
        if self.rule_id:
            data["rule_id"] = self.rule_id
        return data


@dataclass
class AnalysisResult:
    source_version: dict[str, Any]
    target: dict[str, Any]
    features: dict[str, Any] = field(default_factory=dict)
    issues: list[AnalysisIssue] = field(default_factory=list)
    rule_assessments: list[dict[str, Any]] = field(default_factory=list)

    @property
    def errors(self) -> list[AnalysisIssue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[AnalysisIssue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def strict_ready(self) -> bool:
        return not self.errors and not any(
            assessment.get("blocking") for assessment in self.rule_assessments
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_version": self.source_version,
            "target": self.target,
            "features": self.features,
            "issues": [issue.as_dict() for issue in self.issues],
            "rule_assessments": self.rule_assessments,
            "strict_ready": self.strict_ready,
        }


def _value(element: Element) -> str | None:
    return element.attrib.get("Value")


def _parents(root: Element) -> dict[Element, Element]:
    return {child: parent for parent in root.iter() for child in parent}


def _in_groove_pool(element: Element, parents: dict[Element, Element]) -> bool:
    current = parents.get(element)
    while current is not None:
        if current.tag == "GroovePool":
            return True
        current = parents.get(current)
    return False


def _active_step_sequencer(element: Element) -> bool:
    for step in element.iter("StepSequencerStep"):
        if step.attrib.get("IsOn", "false").lower() == "true":
            return True
    return False


def _track_sequencer_has_content(sequencer: Element) -> bool:
    if list(sequencer.iter("MidiClip")) or list(sequencer.iter("AudioClip")):
        return True
    for events in sequencer.iter("Events"):
        if len(events):
            return True
    return False


def analyze_document(
    document: AlsDocument,
    target: TargetProfile,
    *,
    target_template: ElementTree | None = None,
) -> AnalysisResult:
    summary = inspect_document(document)
    root = document.root
    parents = _parents(root)

    issues: list[AnalysisIssue] = []
    features: dict[str, Any] = {
        "source_family": document.version.family,
        "source_label": document.version.label,
        "is_beta": document.version.is_beta,
        "plugin_count": summary["plugins"]["count"],
        "max_device_count": summary["devices"]["counts_by_kind"].get("max_for_live", 0),
        "audio_clip_count": summary["clips"]["audio_count"],
        "sample_count": summary["references"]["sample_count"],
        "missing_sample_count": summary["references"]["missing_sample_count"],
        "midi_clip_count": summary["clips"]["midi_count"],
        "automation_envelope_count": summary["automation"]["envelope_count"],
        "track_count": summary["tracks"]["total"],
        "macro_mapping_mode_count": len(list(root.iter("MacroMappingMode"))),
        "non_default_macro_mapping_mode_count": sum(
            1
            for element in root.iter("MacroMappingMode")
            if _value(element) not in (None, "0")
        ),
        "step_sequencer_count": len(list(root.iter("StepSequencer"))),
        "active_step_sequencer_count": sum(
            1 for element in root.iter("StepSequencer") if _active_step_sequencer(element)
        ),
        "mx_sequencer_slot_count": len(list(root.iter("MxSequencerSlot"))),
        "midi_clip_type_count": len(list(root.iter("MidiClipType"))),
        "ara_archive_present": root.find("LiveSet/AraArchives") is not None,
        "ara_archive_non_empty": (
            root.find("LiveSet/AraArchives") is not None
            and len(list(root.find("LiveSet/AraArchives"))) > 0
        ),
        "saved_playing_track_count": sum(
            1
            for track in root.iter()
            if track.tag in {"ReturnTrack", "MainTrack", "PreHearTrack"}
            and track.find("SavedPlayingSlot") is not None
        ),
        "return_main_sequencer_count": sum(
            1
            for track in root.iter("ReturnTrack")
            if track.find("DeviceChain/MainSequencer") is not None
        ),
        "return_main_sequencer_with_content_count": sum(
            1
            for track in root.iter("ReturnTrack")
            if (sequencer := track.find("DeviceChain/MainSequencer")) is not None
            and _track_sequencer_has_content(sequencer)
        ),
        "return_freeze_slot_count": sum(
            1
            for track in root.iter("ReturnTrack")
            for slot in track.findall("DeviceChain/FreezeSequencer/ClipSlotList/ClipSlot")
        ),
        "filled_return_freeze_slot_count": sum(
            1
            for track in root.iter("ReturnTrack")
            for slot in track.findall("DeviceChain/FreezeSequencer/ClipSlotList/ClipSlot")
            if (value := slot.find("ClipSlot/Value")) is not None and len(value)
        ),
        "target_template_supplied": target_template is not None,
    }

    if document.version.family != 13:
        issues.append(
            AnalysisIssue(
                "error",
                "version",
                f"Source declares Live family {document.version.family!r}; "
                "only Live 13 -> Live 12 is implemented.",
            )
        )
    if document.version.is_beta:
        issues.append(
            AnalysisIssue(
                "info",
                "version",
                "Source is a Live 13 Beta build; conversion evidence comes from "
                "Live 13.0b28 fixtures.",
            )
        )

    if features["plugin_count"]:
        issues.append(
            AnalysisIssue(
                "warning",
                "plugin",
                f"{features['plugin_count']} third-party plugin device(s) will be "
                "preserved byte-for-byte; plugin availability and state "
                "compatibility cannot be verified by LiveBridge.",
            )
        )
    if features["max_device_count"]:
        issues.append(
            AnalysisIssue(
                "warning",
                "device",
                f"{features['max_device_count']} Max for Live device(s) will be "
                "preserved; their compatibility depends on the installed Max "
                "runtime.",
            )
        )
    if features["missing_sample_count"]:
        issues.append(
            AnalysisIssue(
                "warning",
                "reference",
                f"{features['missing_sample_count']} sample reference(s) point to "
                "files that do not exist on this machine.",
            )
        )
    if features["non_default_macro_mapping_mode_count"]:
        issues.append(
            AnalysisIssue(
                "error",
                "lossy",
                f"{features['non_default_macro_mapping_mode_count']} non-default "
                "MacroMappingMode value(s) represent Live 13 macro curve state "
                "that has no verified Live 12 equivalent.",
            )
        )
    if features["active_step_sequencer_count"]:
        issues.append(
            AnalysisIssue(
                "error",
                "lossy",
                f"{features['active_step_sequencer_count']} active step sequencer(s) "
                "contain data that has no verified Live 12 equivalent.",
            )
        )
    if features["ara_archive_non_empty"]:
        issues.append(
            AnalysisIssue(
                "error",
                "lossy",
                "A non-empty ARA archive cannot be represented in Live 12.",
            )
        )
    if features["return_main_sequencer_with_content_count"]:
        issues.append(
            AnalysisIssue(
                "error",
                "lossy",
                f"{features['return_main_sequencer_with_content_count']} return-track "
                "MainSequencer node(s) contain clips or automation.",
            )
        )
    if features["filled_return_freeze_slot_count"]:
        issues.append(
            AnalysisIssue(
                "error",
                "lossy",
                f"{features['filled_return_freeze_slot_count']} filled return-track "
                "freeze slot(s) cannot be represented in Live 12.",
            )
        )
    if target_template is None:
        issues.append(
            AnalysisIssue(
                "warning",
                "metadata",
                "No --target-template supplied. Live 13 removed per-parameter "
                "MidiControllerRange/MidiCCOnOffThresholds metadata that Live 12 "
                "writes; without a template those nodes cannot be restored.",
            )
        )

    context = RuleContext(
        root=root,
        target=target,
        mode="strict",
        target_template=target_template,
    )
    assessments: list[dict[str, Any]] = []
    for rule in RULES:
        assessment = rule.assess(context)
        assessments.append(
            {
                "rule_id": assessment.rule_id,
                "applicable": assessment.applicable,
                "blocking": assessment.blocking,
                "effective_risk": assessment.effective_risk.value,
                "details": assessment.details,
                "unresolved": assessment.unresolved,
            }
        )
        if assessment.blocking:
            issues.append(
                AnalysisIssue(
                    "error",
                    "rule",
                    "; ".join(assessment.unresolved)
                    or f"Rule {assessment.rule_id} cannot run in strict mode.",
                    rule_id=assessment.rule_id,
                )
            )

    return AnalysisResult(
        source_version=document.version.as_dict(),
        target=target.as_dict(),
        features=features,
        issues=issues,
        rule_assessments=assessments,
    )


def format_analysis_markdown(result: AnalysisResult) -> str:
    features = result.features
    lines = [
        "# LiveBridge analysis",
        "",
        f"- Source: Live {result.source_version.get('label')} "
        f"(beta={result.source_version.get('is_beta')})",
        f"- Target: {result.target.get('creator')} "
        f"({result.target.get('minor_version')})",
        f"- Strict-ready: {'yes' if result.strict_ready else 'no'}",
        "",
        "## Features",
        "",
        "| Feature | Value |",
        "| --- | ---: |",
    ]
    for key, value in features.items():
        lines.append(f"| {key} | {value} |")
    lines += ["", "## Issues", ""]
    if not result.issues:
        lines.append("None.")
    else:
        for issue in result.issues:
            suffix = f" (`{issue.path}`)" if issue.path else ""
            rule = f" [{issue.rule_id}]" if issue.rule_id else ""
            lines.append(
                f"- **{issue.severity}** ({issue.category}){rule}: "
                f"{issue.message}{suffix}"
            )
    lines += ["", "## Rule assessments", ""]
    for assessment in result.rule_assessments:
        state = "blocking" if assessment["blocking"] else "ok"
        lines.append(
            f"- `{assessment['rule_id']}`: {assessment['applicable']} target(s), "
            f"{assessment['effective_risk']}, {state}"
        )
        for detail in assessment["details"]:
            lines.append(f"  - {detail}")
    lines += [
        "",
        "## Caveat",
        "",
        "This analysis is based on structural evidence from the supplied fixtures. "
        "It does not prove that Live 12 will open or preserve the project.",
        "",
    ]
    return "\n".join(lines)

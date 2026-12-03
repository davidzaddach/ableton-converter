"""Post-conversion validation.

Validation is intentionally conservative: it checks structural invariants that
follow directly from the implemented rules and from the target fixtures.  It
does not claim Ableton compatibility.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from xml.etree.ElementTree import Element, ElementTree

from .als_reader import AlsFormatError, parse_als_xml
from .als_writer import serialize_als_xml
from .comparator import build_records
from .inspector import GLOBAL_ID_TAGS, PLUGIN_DEVICE_TAGS
from .rules.base import RuleOutcome, TargetProfile
from .rules.live13_to_live12 import VIEW_STATE_PATHS, _path_matches


@dataclass
class ValidationCheck:
    name: str
    ok: bool
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ok": self.ok, "message": self.message}


@dataclass
class ValidationResult:
    checks: list[ValidationCheck] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(check.ok for check in self.checks)

    @property
    def errors(self) -> list[ValidationCheck]:
        return [check for check in self.checks if not check.ok]

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "checks": [check.as_dict() for check in self.checks],
            "warnings": self.warnings,
        }


def _parents(root: Element) -> dict[Element, Element]:
    return {child: parent for parent in root.iter() for child in parent}


def _descendants(paths: set[str], allowed: set[str]) -> bool:
    return all(
        path in allowed
        or any(path.startswith(prefix + "/") for prefix in allowed)
        for path in paths
    )


def _global_ids(root: Element) -> dict[str, list[str]]:
    owners: dict[str, list[str]] = {}
    for element in root.iter():
        if element.tag in GLOBAL_ID_TAGS:
            value = element.attrib.get("Id")
            if value is not None:
                owners.setdefault(value, []).append(element.tag)
    return owners


def validate_conversion(
    source: ElementTree,
    converted: ElementTree,
    outcomes: list[RuleOutcome],
    target: TargetProfile,
    *,
    mode: str = "strict",
) -> ValidationResult:
    result = ValidationResult()
    source_root = source.getroot()
    converted_root = converted.getroot()

    try:
        serialized = serialize_als_xml(converted)
        parse_als_xml(serialized)
        result.checks.append(
            ValidationCheck("xml_roundtrip", True, "Converted XML serializes and reparses.")
        )
    except AlsFormatError as exc:
        result.checks.append(
            ValidationCheck("xml_roundtrip", False, f"Converted XML is invalid: {exc}")
        )

    expected = target.root_attributes()
    mismatches = {
        key: (converted_root.attrib.get(key), value)
        for key, value in expected.items()
        if converted_root.attrib.get(key) != value
    }
    result.checks.append(
        ValidationCheck(
            "target_version",
            not mismatches,
            "Root version attributes match the target profile."
            if not mismatches
            else f"Root version mismatches: {mismatches}",
        )
    )

    source_records = build_records(source)
    converted_records = build_records(converted)
    removed_paths = set(source_records) - set(converted_records)
    allowed_removals: set[str] = set()
    for outcome in outcomes:
        allowed_removals.update(outcome.removed_paths)
    unexpected = {
        path
        for path in removed_paths
        if not _descendants({path}, allowed_removals)
    }
    result.checks.append(
        ValidationCheck(
            "no_unexpected_removals",
            not unexpected,
            "No elements were removed outside the rule-reported paths."
            if not unexpected
            else f"{len(unexpected)} element(s) were removed outside rule paths; "
            f"first: {sorted(unexpected)[:5]}",
        )
    )

    parents = _parents(converted_root)
    remaining_view_state: list[str] = []
    for path in VIEW_STATE_PATHS:
        for element in converted_root.iter(path[-1]):
            if _path_matches(element, path, parents):
                remaining_view_state.append("/".join(path))
    result.checks.append(
        ValidationCheck(
            "no_live13_view_state",
            not remaining_view_state,
            "No Live 13-only view-state elements remain."
            if not remaining_view_state
            else f"Remaining Live 13 view-state: {sorted(set(remaining_view_state))}",
        )
    )

    remaining_saved_playing = [
        track.tag
        for track in converted_root.iter()
        if track.tag in {"ReturnTrack", "MainTrack", "PreHearTrack"}
        and (track.find("SavedPlayingSlot") is not None)
    ]
    result.checks.append(
        ValidationCheck(
            "saved_playing_state",
            not remaining_saved_playing,
            "No Live 13-only SavedPlaying state remains on return/main/pre-hear tracks."
            if not remaining_saved_playing
            else f"Remaining SavedPlaying state on: {sorted(set(remaining_saved_playing))}",
        )
    )

    remaining_return_sequencers = [
        track
        for track in converted_root.iter("ReturnTrack")
        if track.find("DeviceChain/MainSequencer") is not None
    ]
    preserved_return_sequencers = bool(remaining_return_sequencers) and mode != "strict"
    result.checks.append(
        ValidationCheck(
            "return_main_sequencer",
            not remaining_return_sequencers or preserved_return_sequencers,
            "No empty return-track MainSequencer remains."
            if not remaining_return_sequencers
            else f"{len(remaining_return_sequencers)} return-track MainSequencer(s) "
            "remain; preserved because they contain data.",
        )
    )
    if preserved_return_sequencers:
        result.warnings.append(
            "Return-track MainSequencer data was preserved; Live 12 compatibility "
            "is unverified."
        )

    ara = converted_root.find("LiveSet/AraArchives")
    preserved_ara = ara is not None and mode != "strict"
    result.checks.append(
        ValidationCheck(
            "ara_archives",
            ara is None or preserved_ara,
            "No Live 13-only AraArchives container remains."
            if ara is None
            else "AraArchives remains; preserved because it contains data.",
        )
    )
    if preserved_ara:
        result.warnings.append(
            "ARA archive data was preserved; Live 12 compatibility is unverified."
        )

    active_step = [
        element
        for element in converted_root.iter("StepSequencer")
        if any(
            step.attrib.get("IsOn", "false").lower() == "true"
            for step in element.iter("StepSequencerStep")
        )
    ]
    preserved_step = bool(active_step) and mode != "strict"
    result.checks.append(
        ValidationCheck(
            "step_sequencer",
            not active_step or preserved_step,
            "No active Live 13 step-sequencer data remains."
            if not active_step
            else f"{len(active_step)} active step sequencer(s) remain; preserved "
            "because removing them would lose data.",
        )
    )
    if preserved_step:
        result.warnings.append(
            "Active step-sequencer data was preserved; Live 12 has no verified "
            "representation for it."
        )

    macro_modes = list(converted_root.iter("MacroMappingMode"))
    preserved_macro = bool(macro_modes) and mode != "strict"
    result.checks.append(
        ValidationCheck(
            "macro_mapping_mode",
            not macro_modes or preserved_macro,
            "No Live 13-only MacroMappingMode nodes remain."
            if not macro_modes
            else f"{len(macro_modes)} MacroMappingMode node(s) remain; preserved "
            "because they carry non-default macro curve state.",
        )
    )
    if preserved_macro:
        result.warnings.append(
            "Non-default MacroMappingMode data was preserved; Live 12 has no "
            "verified representation for it."
        )

    global_owners = _global_ids(converted_root)
    duplicates = {
        value: tags for value, tags in global_owners.items() if len(tags) > 1
    }
    result.checks.append(
        ValidationCheck(
            "global_id_uniqueness",
            not duplicates,
            "Global automation/modulation target ids are unique."
            if not duplicates
            else f"Duplicate global ids: {duplicates}",
        )
    )

    defined = set(global_owners)
    unresolved = sorted(
        {
            element.attrib.get("Value", "")
            for element in converted_root.iter("PointeeId")
            if element.attrib.get("Value") not in defined
        }
    )
    result.checks.append(
        ValidationCheck(
            "pointee_references",
            not unresolved,
            "All PointeeId references resolve to a defined target."
            if not unresolved
            else f"Unresolved PointeeId references: {unresolved[:20]}",
        )
    )

    source_prefix = target.source_app_resources.rstrip("/") + "/"
    remaining_resource_paths = [
        element.attrib.get("Value", "")
        for element in converted_root.iter("Path")
        if element.attrib.get("Value", "").startswith(source_prefix)
    ]
    result.checks.append(
        ValidationCheck(
            "application_resource_paths",
            not remaining_resource_paths,
            "No Live 13 application-resource paths remain."
            if not remaining_resource_paths
            else f"{len(remaining_resource_paths)} Live 13 application-resource "
            "path(s) remain.",
        )
    )

    plugin_count = sum(
        1
        for container in converted_root.iter("Devices")
        for device in list(container)
        if device.tag in PLUGIN_DEVICE_TAGS
    )
    source_plugin_count = sum(
        1
        for container in source_root.iter("Devices")
        for device in list(container)
        if device.tag in PLUGIN_DEVICE_TAGS
    )
    result.checks.append(
        ValidationCheck(
            "plugin_preservation",
            plugin_count == source_plugin_count,
            "Plugin device count is unchanged."
            if plugin_count == source_plugin_count
            else f"Plugin count changed from {source_plugin_count} to {plugin_count}.",
        )
    )

    if mode == "lossy":
        result.warnings.append(
            "Lossy mode was requested; validation allows rule-reported data removal."
        )
    return result

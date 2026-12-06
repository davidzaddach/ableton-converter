"""Live 13 Beta -> Live 12 conversion rules.

All rules below are derived from the supplied fixture pairs:

* ``fixtures/live12/01-empty.als`` vs ``fixtures/live13/01-empty.als``
* ``fixtures/live12/02-midi.als`` vs ``fixtures/live13/02-midi.als``

Live 12 fixtures were written by Ableton Live 12.4.16
(``MinorVersion="12.0_12402"``, ``SchemaChangeCount="5"``); Live 13 fixtures
by Ableton Live 13.0b28 (``MinorVersion="13.0_13014"``,
``SchemaChangeCount="1"``).  No rule is based on an assumed schema.
"""

from __future__ import annotations

from copy import deepcopy
from xml.etree.ElementTree import Element

from .base import (
    Category,
    ConversionRule,
    Risk,
    RuleAssessment,
    RuleContext,
    RuleOutcome,
    TargetProfile,
    element_path,
    has_content,
    remove_element,
)

# Target fingerprint observed in both supplied Live 12 fixtures.  This is a
# concrete build, not a guess.  Use --target-template for a different Live 12
# installation/build.
DEFAULT_TARGET_PROFILE = TargetProfile(
    major_version="5",
    minor_version="12.0_12402",
    schema_change_count="5",
    creator="Ableton Live 12.4.16",
    revision="e33287a1c79501580a1e0f9f907e320757d3be44",
    source="fixtures/live12/*.als (Ableton Live 12.4.16)",
    view_state_fx_slot_count="4",
    overwrite_protection_number="3076",
    source_app_resources=(
        "/Applications/Ableton Live 13 Beta.app/Contents/App-Resources"
    ),
    target_app_resources=(
        "/Applications/Ableton Live 12 Suite.app/Contents/App-Resources"
    ),
)

TRACK_TAGS = {"MidiTrack", "AudioTrack", "GroupTrack", "ReturnTrack", "MainTrack", "PreHearTrack"}

VIEW_STATE_PATHS = (
    ("LiveSet", "PushData"),
    ("LiveSet", "ShowSendsAsSliders"),
    ("LiveSet", "IsMacroMappingCurveEditorVisible"),
    ("LiveSet", "ViewStateSessionMixerDeviceSlotsSectionHeight"),
    ("LiveSet", "ViewStateArrangerMixerDeviceSlotsSectionHeight"),
    ("LiveSet", "ViewStates", "SessionDeviceSlots"),
    ("LiveSet", "ViewStates", "ArrangerMixerDeviceSlots"),
)


def _parents(root: Element) -> dict[Element, Element]:
    return {child: parent for parent in root.iter() for child in parent}


def _direct_children(element: Element, tag: str) -> list[Element]:
    return [child for child in element if child.tag == tag]


def _remove_direct(element: Element, tag: str) -> int:
    removed = 0
    for child in list(element):
        if child.tag == tag:
            element.remove(child)
            removed += 1
    return removed


def _path_matches(element: Element, path: tuple[str, ...], parents: dict[Element, Element]) -> bool:
    chain: list[str] = []
    current: Element | None = element
    while current is not None:
        chain.append(current.tag)
        current = parents.get(current)
    chain.reverse()
    return tuple(chain[-len(path) :]) == path


def _in_groove_pool(element: Element, parents: dict[Element, Element]) -> bool:
    current = parents.get(element)
    while current is not None:
        if current.tag == "GroovePool":
            return True
        current = parents.get(current)
    return False


def _value(element: Element) -> str | None:
    return element.attrib.get("Value")


def _has_active_step_sequencer(element: Element) -> bool:
    for step in element.iter("StepSequencerStep"):
        if step.attrib.get("IsOn", "false").lower() == "true":
            return True
    return False


def _numbered_suffix(tag: str, prefix: str) -> int | None:
    """Return N for tags such as ``MacroControls.7`` and ``MacroColor.12``."""
    if not tag.startswith(prefix + "."):
        return None
    suffix = tag[len(prefix) + 1 :]
    return int(suffix) if suffix.isdigit() else None


def _value_is(element: Element | None, expected: str) -> bool:
    return element is not None and element.attrib.get("Value") == expected


class VersionMetadataRule(ConversionRule):
    id = "LB001"
    description = "Map the root <Ableton> version attributes to the target build."
    evidence = (
        "Root attributes differ between fixture pairs: Live 12.4.16 has "
        "MinorVersion=12.0_12402, SchemaChangeCount=5; Live 13.0b28 has "
        "13.0_13014 / 1. Values are taken from the target profile, never by "
        "global string replacement."
    )
    risk = Risk.SAFE
    category = Category.VERSION_METADATA

    def assess(self, context: RuleContext) -> RuleAssessment:
        target = context.target.root_attributes()
        current = context.root.attrib
        differences = {
            key: (current.get(key), value)
            for key, value in target.items()
            if current.get(key) != value
        }
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(differences),
            effective_risk=Risk.SAFE,
            details=[
                f"{key}: {old!r} -> {new!r}" for key, (old, new) in differences.items()
            ],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        target = context.target.root_attributes()
        changes = 0
        details: list[str] = []
        for key, value in target.items():
            if context.root.attrib.get(key) != value:
                old = context.root.attrib.get(key)
                context.root.set(key, value)
                changes += 1
                details.append(f"{key}: {old!r} -> {value!r}")
        return RuleOutcome(self.id, applied=changes > 0, changes=changes, details=details)


class OverwriteProtectionNumberRule(ConversionRule):
    id = "LB002"
    description = "Map OverwriteProtectionNumber values to the target build value."
    evidence = (
        "Every OverwriteProtectionNumber value in the Live 13 fixture is 3328; "
        "the corresponding Live 12 values are 3076. The field is a document/"
        "device protection counter, not project content. The exact semantics "
        "are not publicly documented, so this rule is WARNING risk."
    )
    risk = Risk.WARNING
    category = Category.VERSION_METADATA

    def assess(self, context: RuleContext) -> RuleAssessment:
        target_value = context.target.overwrite_protection_number
        if target_value is None:
            return RuleAssessment(self.id)
        candidates = [
            element
            for element in context.root.iter("OverwriteProtectionNumber")
            if _value(element) != target_value
        ]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            effective_risk=Risk.WARNING,
            details=[f"Map {len(candidates)} OverwriteProtectionNumber values to {target_value}"],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        target_value = context.target.overwrite_protection_number
        if target_value is None:
            return RuleOutcome(self.id)
        changes = 0
        for element in context.root.iter("OverwriteProtectionNumber"):
            if _value(element) != target_value:
                element.set("Value", target_value)
                changes += 1
        return RuleOutcome(
            self.id,
            applied=changes > 0,
            changes=changes,
            details=[f"Mapped {changes} OverwriteProtectionNumber values to {target_value}"],
            warnings=[
                "OverwriteProtectionNumber semantics are undocumented; value was "
                "mapped to the target fixture value."
            ]
            if changes
            else [],
        )


class ViewStateCleanupRule(ConversionRule):
    id = "LB003"
    description = "Remove Live 13-only view-state containers that Live 12 does not know."
    evidence = (
        "These paths are present in the Live 13 fixtures and absent in the "
        "corresponding Live 12 fixtures. They contain only UI/view state "
        "(mixer section heights, send display mode, Push data, curve editor "
        "visibility, sequencer client size)."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def _candidates(self, context: RuleContext) -> list[Element]:
        parents = _parents(context.root)
        found: list[Element] = []
        for path in VIEW_STATE_PATHS:
            for element in context.root.iter(path[-1]):
                if _path_matches(element, path, parents):
                    found.append(element)
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            effective_risk=Risk.SAFE,
            details=[f"Remove {len(candidates)} Live 13-only view-state elements"],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        paths: list[str] = []
        for element in reversed(self._candidates(context)):
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        return RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} view-state elements"],
            removed_paths=paths,
        )


class AddTargetViewStateRule(ConversionRule):
    id = "LB004"
    description = "Restore target-only view-state defaults required by Live 12 fixtures."
    evidence = (
        "Live 12 fixtures contain LiveSet/ViewStateFxSlotCount (Value=4); the "
        "Live 13 fixtures omit it. This is view state only."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def assess(self, context: RuleContext) -> RuleAssessment:
        live_set = context.root.find("LiveSet")
        if live_set is None or live_set.find("ViewStateFxSlotCount") is not None:
            return RuleAssessment(self.id)
        return RuleAssessment(
            rule_id=self.id,
            applicable=1,
            effective_risk=Risk.SAFE,
            details=["Add LiveSet/ViewStateFxSlotCount"],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        live_set = context.root.find("LiveSet")
        if live_set is None or live_set.find("ViewStateFxSlotCount") is not None:
            return RuleOutcome(self.id)
        element = Element("ViewStateFxSlotCount", {"Value": context.target.view_state_fx_slot_count})
        anchor = live_set.find("ViewStateSessionMixerVolumeSectionHeight")
        if anchor is not None:
            children = list(live_set)
            live_set.insert(children.index(anchor), element)
        else:
            live_set.append(element)
        return RuleOutcome(
            self.id,
            applied=True,
            changes=1,
            details=[
                "Added LiveSet/ViewStateFxSlotCount="
                f"{context.target.view_state_fx_slot_count}"
            ],
        )


class MacroMappingModeRule(ConversionRule):
    id = "LB005"
    description = "Remove Live 13 MacroMappingMode nodes when they only carry the default value 0."
    evidence = (
        "Live 13 adds MacroMappingMode to every automatable parameter (103 "
        "instances in 01-empty, 169 in 02-midi); Live 12 fixtures have none. "
        "All fixture values are 0. A non-zero value represents the Live 13 "
        "macro curve editor state and is not removed in strict/best-effort."
    )
    risk = Risk.SAFE
    category = Category.PARAMETER

    def assess(self, context: RuleContext) -> RuleAssessment:
        elements = list(context.root.iter("MacroMappingMode"))
        non_default = [element for element in elements if _value(element) not in (None, "0")]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(elements),
            blocking=bool(non_default),
            effective_risk=Risk.LOSSY if non_default else Risk.SAFE,
            details=[f"{len(elements)} MacroMappingMode nodes, {len(non_default)} non-default"],
            unresolved=[
                "MacroMappingMode with a non-zero value cannot be represented in Live 12"
            ]
            if non_default
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        lossy = 0
        paths: list[str] = []
        for element in reversed(list(context.root.iter("MacroMappingMode"))):
            value = _value(element)
            if value in (None, "0") or context.mode == "lossy":
                path = element_path(element, parents)
                if remove_element(parents, element):
                    removed += 1
                    paths.append(path)
                if value not in (None, "0"):
                    lossy += 1
            else:
                lossy += 1
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} default MacroMappingMode nodes"],
            removed_paths=paths,
        )
        if lossy:
            outcome.warnings.append(
                f"Preserved {lossy} non-default MacroMappingMode nodes"
            )
            outcome.lossy_features.append(
                f"{lossy} non-default MacroMappingMode values (Live 13 macro curve state)"
            )
        return outcome


class TrackPointeeRule(ConversionRule):
    id = "LB006"
    description = "Remove Live 13 direct-child Pointee references on tracks when nothing references them."
    evidence = (
        "Live 13 adds a direct <Pointee Id=...> child to MidiTrack, ReturnTrack, "
        "MainTrack and PreHearTrack; Live 12 fixtures have no such child. In "
        "both fixture pairs no PointeeId points at these new ids."
    )
    risk = Risk.SAFE
    category = Category.REFERENCE

    def _candidates(self, context: RuleContext) -> list[Element]:
        candidates: list[Element] = []
        for track in context.root.iter():
            if track.tag not in TRACK_TAGS:
                continue
            for child in track:
                if child.tag == "Pointee" and child.attrib.get("Id") is not None:
                    candidates.append(child)
        return candidates

    def _referenced_ids(self, context: RuleContext) -> set[str]:
        referenced: set[str] = set()
        for element in context.root.iter("PointeeId"):
            value = element.attrib.get("Value")
            if value is not None:
                referenced.add(value)
        return referenced

    def assess(self, context: RuleContext) -> RuleAssessment:
        referenced = self._referenced_ids(context)
        candidates = self._candidates(context)
        referenced_candidates = [
            element for element in candidates if element.attrib.get("Id") in referenced
        ]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            blocking=False,
            effective_risk=Risk.WARNING if referenced_candidates else Risk.SAFE,
            details=[f"{len(candidates)} direct track Pointee nodes"],
            unresolved=[
                "Referenced track Pointee nodes cannot be removed safely"
            ]
            if referenced_candidates
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        referenced = self._referenced_ids(context)
        parents = _parents(context.root)
        removed = 0
        kept = 0
        paths: list[str] = []
        for element in reversed(self._candidates(context)):
            if element.attrib.get("Id") in referenced:
                kept += 1
                continue
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} unreferenced track Pointee nodes"],
            removed_paths=paths,
        )
        if kept:
            outcome.warnings.append(f"Preserved {kept} referenced track Pointee nodes")
        return outcome


class SavedPlayingStateRule(ConversionRule):
    id = "LB007"
    description = "Remove Live 13 SavedPlayingSlot/SavedPlayingOffset playback state."
    evidence = (
        "Live 13 adds SavedPlayingSlot (Value=-1) and SavedPlayingOffset "
        "(Value=0) as direct track children; Live 12 fixtures do not have "
        "them on return, main, pre-hear or group tracks. They describe the "
        "last transport position, not project content."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def _candidates(self, context: RuleContext) -> list[Element]:
        found: list[Element] = []
        # Live 12 already stores this playback state on MIDI/audio/group
        # tracks.  Live 13 additionally writes it for return, main and
        # pre-hear tracks, where Live 12 does not expect it.  The 07
        # arrangement fixture shows the same for GroupTrack.
        affected = {"ReturnTrack", "MainTrack", "PreHearTrack", "GroupTrack"}
        for track in context.root.iter():
            if track.tag not in affected:
                continue
            for child in track:
                if child.tag in {"SavedPlayingSlot", "SavedPlayingOffset"}:
                    found.append(child)
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            effective_risk=Risk.SAFE,
            details=[f"Remove {len(candidates)} SavedPlaying* elements"],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        paths: list[str] = []
        for element in reversed(self._candidates(context)):
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        return RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} SavedPlaying* elements"],
            removed_paths=paths,
        )


class EffectiveFreezeRule(ConversionRule):
    id = "LB008"
    description = "Remove Live 13 EffectiveFreeze=false markers on return tracks."
    evidence = (
        "Live 13 adds <EffectiveFreeze Value=\"false\"/> to return tracks; "
        "Live 12 fixtures do not contain it. A true value is preserved and "
        "reported because it may represent freeze state."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def _candidates(self, context: RuleContext) -> list[Element]:
        found: list[Element] = []
        for track in context.root.iter("ReturnTrack"):
            for child in track:
                if child.tag == "EffectiveFreeze":
                    found.append(child)
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        true_values = [element for element in candidates if _value(element) == "true"]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            effective_risk=Risk.WARNING if true_values else Risk.SAFE,
            details=[f"{len(candidates)} EffectiveFreeze markers"],
            unresolved=["EffectiveFreeze=true cannot be represented in Live 12"]
            if true_values
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        kept = 0
        paths: list[str] = []
        for element in reversed(self._candidates(context)):
            if _value(element) == "true":
                kept += 1
                continue
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} EffectiveFreeze=false markers"],
            removed_paths=paths,
        )
        if kept:
            outcome.warnings.append(f"Preserved {kept} EffectiveFreeze=true markers")
        return outcome


class ReturnTrackMainSequencerRule(ConversionRule):
    id = "LB009"
    description = "Remove the empty MainSequencer that Live 13 adds to return tracks."
    evidence = (
        "Live 13 return tracks contain DeviceChain/MainSequencer with empty clip "
        "slots and no events; Live 12 return tracks have no MainSequencer. A "
        "MainSequencer containing clips or automation is not removed."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def _candidates(self, context: RuleContext) -> list[Element]:
        found: list[Element] = []
        for track in context.root.iter("ReturnTrack"):
            sequencer = track.find("./DeviceChain/MainSequencer")
            if sequencer is not None:
                found.append(sequencer)
        return found

    def _has_content(self, sequencer: Element) -> bool:
        if list(sequencer.iter("MidiClip")) or list(sequencer.iter("AudioClip")):
            return True
        for events in sequencer.iter("Events"):
            if len(events):
                return True
        for envelope in sequencer.iter("AutomationEnvelope"):
            if list(envelope.iter("Events")) and any(
                len(events) for events in envelope.iter("Events")
            ):
                return True
        return False

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        with_content = [element for element in candidates if self._has_content(element)]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            blocking=bool(with_content),
            effective_risk=Risk.LOSSY if with_content else Risk.SAFE,
            details=[f"{len(candidates)} return-track MainSequencer nodes"],
            unresolved=[
                "A return-track MainSequencer with clips/automation cannot be removed safely"
            ]
            if with_content
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        kept = 0
        paths: list[str] = []
        for element in reversed(self._candidates(context)):
            if self._has_content(element) and context.mode != "lossy":
                kept += 1
                continue
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} empty return-track MainSequencer nodes"],
            removed_paths=paths,
        )
        if kept:
            outcome.warnings.append(
                f"Preserved {kept} return-track MainSequencer nodes with content"
            )
            outcome.lossy_features.append(
                "Return-track MainSequencer content (Live 13-only structure)"
            )
        return outcome


class ReturnTrackFreezeSlotsRule(ConversionRule):
    id = "LB010"
    description = "Remove empty FreezeSequencer clip slots that Live 13 adds to return tracks."
    evidence = (
        "Live 13 return tracks have eight empty FreezeSequencer/ClipSlotList/"
        "ClipSlot entries; Live 12 return tracks have none. Filled slots are "
        "preserved and reported."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def _lists(self, context: RuleContext) -> list[Element]:
        lists: list[Element] = []
        for track in context.root.iter("ReturnTrack"):
            slot_list = track.find("./DeviceChain/FreezeSequencer/ClipSlotList")
            if slot_list is not None:
                lists.append(slot_list)
        return lists

    @staticmethod
    def _is_empty(slot: Element) -> bool:
        inner = slot.find("ClipSlot")
        if inner is None:
            return True
        value = inner.find("Value")
        return value is None or len(value) == 0

    def assess(self, context: RuleContext) -> RuleAssessment:
        slots = [
            slot
            for slot_list in self._lists(context)
            for slot in _direct_children(slot_list, "ClipSlot")
        ]
        filled = [slot for slot in slots if not self._is_empty(slot)]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(slots),
            blocking=bool(filled),
            effective_risk=Risk.LOSSY if filled else Risk.SAFE,
            details=[f"{len(slots)} return-track freeze slots, {len(filled)} filled"],
            unresolved=["Filled return-track freeze slots cannot be removed safely"]
            if filled
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        kept = 0
        paths: list[str] = []
        for slot_list in reversed(self._lists(context)):
            for slot in reversed(list(slot_list)):
                if slot.tag != "ClipSlot":
                    continue
                if not self._is_empty(slot) and context.mode != "lossy":
                    kept += 1
                    continue
                path = element_path(slot, parents)
                if remove_element(parents, slot):
                    removed += 1
                    paths.append(path)
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} empty return-track freeze slots"],
            removed_paths=paths,
        )
        if kept:
            outcome.warnings.append(f"Preserved {kept} filled return-track freeze slots")
            outcome.lossy_features.append("Filled return-track freeze slots")
        return outcome


class AraArchivesRule(ConversionRule):
    id = "LB011"
    description = "Remove empty Live 13 AraArchives containers."
    evidence = (
        "Live 13 fixtures contain an empty LiveSet/AraArchives element; Live 12 "
        "fixtures do not. A non-empty ARA archive is preserved and reported as "
        "unsupported."
    )
    risk = Risk.SAFE
    category = Category.UNSUPPORTED

    def _candidate(self, context: RuleContext) -> Element | None:
        live_set = context.root.find("LiveSet")
        if live_set is None:
            return None
        return live_set.find("AraArchives")

    def assess(self, context: RuleContext) -> RuleAssessment:
        element = self._candidate(context)
        if element is None:
            return RuleAssessment(self.id)
        non_empty = has_content(element)
        return RuleAssessment(
            rule_id=self.id,
            applicable=1,
            blocking=non_empty,
            effective_risk=Risk.LOSSY if non_empty else Risk.SAFE,
            details=["AraArchives is " + ("non-empty" if non_empty else "empty")],
            unresolved=["Non-empty ARA archives have no Live 12 equivalent"]
            if non_empty
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        element = self._candidate(context)
        if element is None:
            return RuleOutcome(self.id)
        if has_content(element) and context.mode != "lossy":
            return RuleOutcome(
                self.id,
                warnings=["Preserved non-empty AraArchives"],
                lossy_features=["ARA archive data"],
            )
        parents = _parents(context.root)
        path = element_path(element, parents)
        removed = remove_element(parents, element)
        return RuleOutcome(
            self.id,
            applied=removed,
            changes=1 if removed else 0,
            details=["Removed empty AraArchives"] if removed else [],
            removed_paths=[path] if removed else [],
        )


class GroovePoolClipFeaturesRule(ConversionRule):
    id = "LB012"
    description = "Remove Live 13 clip feature nodes from generated GroovePool clips when they carry no active data."
    evidence = (
        "Live 13 adds StepSequencer, MxSequencerSlot, TakeId and MidiClipType "
        "to the built-in GroovePool clips; Live 12 has none. In the fixtures "
        "all step-sequencer steps are off, MxSequencerSlot is empty, and "
        "TakeId/MidiClipType are 0. Active step data is never removed."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def _candidates(self, context: RuleContext) -> list[tuple[Element, bool]]:
        parents = _parents(context.root)
        found: list[tuple[Element, bool]] = []
        for tag in ("StepSequencer", "MxSequencerSlot", "MidiClipType"):
            for element in context.root.iter(tag):
                if _in_groove_pool(element, parents):
                    found.append((element, self._is_safe(element)))
        return found

    @staticmethod
    def _is_safe(element: Element) -> bool:
        if element.tag == "StepSequencer":
            return not _has_active_step_sequencer(element)
        if element.tag == "MxSequencerSlot":
            return not has_content(element)
        return _value(element) in (None, "0")

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        unsafe = [element for element, safe in candidates if not safe]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            blocking=bool(unsafe),
            effective_risk=Risk.LOSSY if unsafe else Risk.SAFE,
            details=[f"{len(candidates)} GroovePool Live 13 clip feature nodes"],
            unresolved=["Active GroovePool step-sequencer data has no Live 12 equivalent"]
            if unsafe
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        kept = 0
        paths: list[str] = []
        for element, safe in reversed(self._candidates(context)):
            if not safe and context.mode != "lossy":
                kept += 1
                continue
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} GroovePool clip feature nodes"],
            removed_paths=paths,
        )
        if kept:
            outcome.warnings.append(f"Preserved {kept} active GroovePool clip feature nodes")
            outcome.lossy_features.append("Active GroovePool step-sequencer data")
        return outcome


class ProjectClipFeaturesRule(ConversionRule):
    id = "LB013"
    description = "Remove Live 13 clip feature nodes outside GroovePool when they carry no active data."
    evidence = (
        "Live 13 adds StepSequencer, MxSequencerSlot, TakeId and MidiClipType "
        "to project clips; Live 12 has none. All fixture step steps are off, "
        "MxSequencerSlot is empty, and TakeId/MidiClipType are 0. Any active "
        "data is preserved and blocks strict conversion."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def _candidates(self, context: RuleContext) -> list[tuple[Element, bool]]:
        parents = _parents(context.root)
        found: list[tuple[Element, bool]] = []
        for tag in ("StepSequencer", "MxSequencerSlot", "MidiClipType"):
            for element in context.root.iter(tag):
                if not _in_groove_pool(element, parents):
                    found.append((element, GroovePoolClipFeaturesRule._is_safe(element)))
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        unsafe = [element for element, safe in candidates if not safe]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            blocking=bool(unsafe),
            effective_risk=Risk.LOSSY if unsafe else Risk.SAFE,
            details=[f"{len(candidates)} project-clip Live 13 feature nodes"],
            unresolved=[
                "Active step-sequencer / take data has no verified Live 12 equivalent"
            ]
            if unsafe
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        kept = 0
        paths: list[str] = []
        for element, safe in reversed(self._candidates(context)):
            if not safe and context.mode != "lossy":
                kept += 1
                continue
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} project-clip feature nodes"],
            removed_paths=paths,
        )
        if kept:
            outcome.warnings.append(f"Preserved {kept} active project-clip feature nodes")
            outcome.lossy_features.append(
                "Active step-sequencer / take data on a project clip"
            )
        return outcome


class AppResourcePathRule(ConversionRule):
    id = "LB015"
    description = "Rewrite Ableton application-resource paths from Live 13 to Live 12."
    evidence = (
        "Live 13 fixtures reference device default presets under "
        "``/Applications/Ableton Live 13 Beta.app/Contents/App-Resources``; "
        "Live 12 fixtures reference the identical relative files under "
        "``/Applications/Ableton Live 12 Suite.app/Contents/App-Resources``. "
        "Only paths inside the application bundle are rewritten."
    )
    risk = Risk.WARNING
    category = Category.REFERENCE

    def _candidates(self, context: RuleContext) -> list[Element]:
        source = context.target.source_app_resources.rstrip("/") + "/"
        found: list[Element] = []
        for element in context.root.iter("Path"):
            value = element.attrib.get("Value", "")
            if value.startswith(source):
                found.append(element)
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            effective_risk=Risk.WARNING,
            details=[
                f"Rewrite {len(candidates)} application-resource paths to "
                f"{context.target.target_app_resources}"
            ],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        source = context.target.source_app_resources.rstrip("/")
        target = context.target.target_app_resources.rstrip("/")
        candidates = self._candidates(context)
        for element in candidates:
            value = element.attrib.get("Value", "")
            element.set("Value", target + value[len(source) :])
        return RuleOutcome(
            self.id,
            applied=bool(candidates),
            changes=len(candidates),
            details=[f"Rewrote {len(candidates)} Ableton resource paths"],
            warnings=[
                "Application-resource paths were rewritten to the configured "
                f"target path {target!r}."
            ]
            if candidates
            else [],
        )


def _relative_index_path(element: Element, stop: Element, parents: dict[Element, Element]) -> str:
    chain: list[Element] = []
    current: Element | None = element
    while current is not None and current is not stop:
        chain.append(current)
        current = parents.get(current)
    parts: list[str] = []
    for item in reversed(chain):
        parent = parents.get(item)
        if parent is None:
            parts.append(item.tag)
            continue
        same = [child for child in parent if child.tag == item.tag]
        parts.append(f"{item.tag}[{same.index(item)}]")
    return "/".join(parts)


def _owner_element(element: Element, parents: dict[Element, Element]) -> Element:
    current: Element = element
    while True:
        parent = parents.get(current)
        if parent is None:
            return current
        if current.tag in {"Mixer", "FreezeSequencer", "MainSequencer", "AudioSequencer"}:
            return current
        if parent.tag == "Devices":
            return current
        current = parent


def _absolute_index_path(element: Element, parents: dict[Element, Element]) -> str:
    parts: list[str] = []
    current: Element | None = element
    while current is not None:
        parent = parents.get(current)
        if parent is None:
            parts.append(current.tag)
        else:
            same = [child for child in parent if child.tag == current.tag]
            parts.append(f"{current.tag}[{same.index(current)}]")
        current = parent
    return "/".join(reversed(parts))


def _owner_signature(owner: Element) -> str:
    """Stable identity of a parameter owner.

    The absolute index path alone can point at a different device when a
    generic Live 12 template is supplied.  Including the device type, id and
    plugin identifiers prevents parameter metadata from being copied across
    unrelated devices.
    """
    parts = [owner.tag]
    device_id = owner.find("DeviceId")
    if device_id is not None:
        identity = device_id.attrib.get("Name") or device_id.attrib.get("Value")
        if identity:
            parts.append(f"DeviceId={identity}")
    user_name = owner.find("UserName")
    if user_name is not None:
        parts.append(f"UserName={user_name.attrib.get('Value', '')}")
    for info_tag in ("Vst3PluginInfo", "VstPluginInfo", "AuPluginInfo"):
        info = owner.find(f"PluginDesc/{info_tag}")
        if info is None:
            continue
        name = _value(info.find("Name"))
        if name:
            parts.append(f"PluginName={name}")
        uid = info.find("Uid")
        if uid is not None:
            fields = "|".join(
                f"{child.tag}={child.attrib.get('Value', '')}"
                for child in uid
                if child.tag.startswith("Fields.")
            )
            if fields:
                parts.append(f"PluginUid={fields}")
    return "|".join(parts)


def _parameter_key(
    parameter: Element, child_tag: str, parents: dict[Element, Element]
) -> tuple[str, str, str, str, str]:
    owner = _owner_element(parameter, parents)
    return (
        _absolute_index_path(owner, parents),
        _relative_index_path(parameter, owner, parents),
        _owner_signature(owner),
        parameter.tag,
        child_tag,
    )


class AudioClipAraMetadataRule(ConversionRule):
    id = "LB017"
    description = (
        "Remove empty Live 13 per-audio-clip ARA plugin metadata that Live 12 "
        "does not write."
    )
    evidence = (
        "All 22 audio clips in the 03-audio, 05-plugins, 06-automation and "
        "07-arrangement pairs contain AraPluginId Value=\"\", "
        "AraPluginName Value=\"\" and an empty AraArchive. The matching Live 12 "
        "fixtures contain none of these nodes. Non-empty ARA metadata is "
        "preserved and reported as unsupported."
    )
    risk = Risk.SAFE
    category = Category.UNSUPPORTED

    CLIP_TAGS = {"AudioClip"}

    def _candidates(
        self, context: RuleContext
    ) -> list[tuple[Element, list[Element], bool]]:
        found: list[tuple[Element, list[Element], bool]] = []
        for clip in context.root.iter():
            if clip.tag not in self.CLIP_TAGS:
                continue
            plugin_id = clip.find("AraPluginId")
            plugin_name = clip.find("AraPluginName")
            archive = clip.find("AraArchive")
            if plugin_id is None and plugin_name is None and archive is None:
                continue
            empty = (
                (plugin_id is None or _value_is(plugin_id, ""))
                and (plugin_name is None or _value_is(plugin_name, ""))
                and (archive is None or not has_content(archive))
            )
            elements = [
                element
                for element in (plugin_id, plugin_name, archive)
                if element is not None
            ]
            found.append((clip, elements, empty))
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        non_empty = [clip for clip, _, empty in candidates if not empty]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            blocking=bool(non_empty),
            effective_risk=Risk.LOSSY if non_empty else Risk.SAFE,
            details=[
                f"{len(candidates)} audio clips with ARA metadata "
                f"({len(candidates) - len(non_empty)} empty)"
            ],
            unresolved=[
                "Non-empty ARA plugin metadata has no verified Live 12 mapping"
            ]
            if non_empty
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        kept = 0
        paths: list[str] = []
        for clip, elements, empty in self._candidates(context):
            if not empty:
                kept += 1
                continue
            for element in reversed(elements):
                path = element_path(element, parents)
                if remove_element(parents, element):
                    removed += 1
                    paths.append(path)
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} empty ARA metadata elements"],
            removed_paths=paths,
        )
        if kept:
            outcome.warnings.append(f"Preserved ARA metadata on {kept} audio clips")
            outcome.lossy_features.append("non-empty ARA plugin metadata")
        return outcome


class SampleDefaultChannelCountRule(ConversionRule):
    id = "LB018"
    description = "Remove Live 13-only SampleRef DefaultChannelCount metadata."
    evidence = (
        "Every SampleRef in the 03-audio, 04-devices, 05-plugins, "
        "06-automation and 07-arrangement Live 13 fixtures has a "
        "DefaultChannelCount child (Value=2). The matching Live 12 fixtures "
        "have none; they keep DefaultDuration and DefaultSampleRate."
    )
    risk = Risk.WARNING
    category = Category.PARAMETER

    def _candidates(self, context: RuleContext) -> list[Element]:
        found: list[Element] = []
        for sample_ref in context.root.iter("SampleRef"):
            element = sample_ref.find("DefaultChannelCount")
            if element is not None:
                found.append(element)
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            effective_risk=Risk.WARNING,
            details=[f"Remove {len(candidates)} SampleRef DefaultChannelCount nodes"],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        paths: list[str] = []
        for element in reversed(self._candidates(context)):
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        return RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} SampleRef DefaultChannelCount nodes"],
            warnings=[
                "DefaultChannelCount is sample metadata that Live 12 derives "
                "from the file; the value was removed to match the target."
            ]
            if removed
            else [],
            removed_paths=paths,
        )


class AudioClipAraCloneIdRule(ConversionRule):
    id = "LB019"
    description = "Remove the Live 13 sentinel AraCloneSrcPersistentId attribute."
    evidence = (
        "Every audio clip in the Live 13 fixtures has "
        "AraCloneSrcPersistentId=\"-2147483648\"; the matching Live 12 "
        "fixtures have no such attribute. Non-sentinel values are preserved "
        "and reported as unsupported ARA clone references."
    )
    risk = Risk.SAFE
    category = Category.UNSUPPORTED
    SENTINEL = "-2147483648"

    def _candidates(self, context: RuleContext) -> list[Element]:
        return [
            clip
            for clip in context.root.iter("AudioClip")
            if "AraCloneSrcPersistentId" in clip.attrib
        ]

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        non_sentinel = [
            clip
            for clip in candidates
            if clip.attrib.get("AraCloneSrcPersistentId") != self.SENTINEL
        ]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            blocking=bool(non_sentinel),
            effective_risk=Risk.LOSSY if non_sentinel else Risk.SAFE,
            details=[
                f"{len(candidates)} audio clips with AraCloneSrcPersistentId "
                f"({len(candidates) - len(non_sentinel)} sentinel values)"
            ],
            unresolved=[
                "Non-sentinel ARA clone references have no verified mapping"
            ]
            if non_sentinel
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        changes = 0
        kept = 0
        for clip in self._candidates(context):
            if clip.attrib.get("AraCloneSrcPersistentId") != self.SENTINEL:
                kept += 1
                continue
            del clip.attrib["AraCloneSrcPersistentId"]
            changes += 1
        outcome = RuleOutcome(
            self.id,
            applied=changes > 0,
            changes=changes,
            details=[f"Removed {changes} sentinel ARA clone ids"],
        )
        if kept:
            outcome.warnings.append(f"Preserved {kept} non-sentinel ARA clone ids")
            outcome.lossy_features.append("non-sentinel ARA clone references")
        return outcome


class RackMacroLayoutRule(ConversionRule):
    id = "LB020"
    description = (
        "Convert the Live 13 32-macro rack layout to the Live 12 16-macro "
        "layout."
    )
    evidence = (
        "Live 13 rack devices wrap MacroControls.0..31 in a MacroControls "
        "container and write MacroAnnotations/MacroDefaults/MacroDisplayNames/"
        "MacroColor/ExcludeMacroFromRandomization for 32 macros, plus "
        "MacroIndicesInVisibleOrder/MacroValueDisplayFormat/MacroAppearance. "
        "The 04-devices Live 12 target writes MacroControls.0..15 directly on "
        "the device, keeps the other numbered metadata only for 0..15, and "
        "has none of the three Live 13-only tag families. Macros 16..31 were "
        "at their default values in all fixtures; non-default extra macros "
        "block strict conversion."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE
    MAX_TARGET_MACROS = 16
    FORCE_DISPLAY_COUNT = 16
    GROUP_DEVICE_TAGS = {"DrumGroupDevice", "InstrumentGroupDevice"}

    EXTRA_TAG_PREFIXES = (
        "MacroControls",
        "MacroAnnotations",
        "MacroDefaults",
        "MacroDisplayNames",
        "MacroColor",
        "ExcludeMacroFromRandomization",
        "ExcludeMacroFromSnapshots",
    )
    LIVE13_ONLY_PREFIXES = (
        "MacroIndicesInVisibleOrder",
        "MacroValueDisplayFormat",
        "MacroAppearance",
    )

    def _containers(self, context: RuleContext) -> list[Element]:
        return [
            element
            for element in context.root.iter("MacroControls")
            if any(
                _numbered_suffix(child.tag, "MacroControls") is not None
                for child in element
            )
        ]

    def _device(self, container: Element, parents: dict[Element, Element]) -> Element | None:
        return parents.get(container)

    def _extra_macro_is_default(
        self, device: Element, container: Element, index: int
    ) -> bool:
        control = container.find(f"MacroControls.{index}")
        if control is not None:
            if not _value_is(control.find("Manual"), "0"):
                return False
            for target_tag in ("AutomationTarget", "ModulationTarget"):
                target = control.find(target_tag)
                if target is not None and not _value_is(
                    target.find("LockEnvelope"), "0"
                ):
                    return False
            for child in control:
                if child.tag not in {
                    "LomId",
                    "MacroMappingMode",
                    "Manual",
                    "AutomationTarget",
                    "ModulationTarget",
                }:
                    return False
        checks = (
            (f"MacroDefaults.{index}", "-1"),
            (f"MacroDisplayNames.{index}", f"Macro {index + 1}"),
            (f"MacroColor.{index}", "-1"),
            (f"MacroValueDisplayFormat.{index}", "0"),
            (f"MacroAppearance.{index}", "0"),
            (f"ExcludeMacroFromRandomization.{index}", "false"),
            (f"MacroIndicesInVisibleOrder.{index}", str(index)),
        )
        for tag, expected in checks:
            element = device.find(tag)
            if element is not None and not _value_is(element, expected):
                return False
        annotation = device.find(f"MacroAnnotations.{index}")
        if annotation is not None and not _value_is(annotation, ""):
            return False
        return True

    def _non_default_extras(self, context: RuleContext) -> list[Element]:
        parents = _parents(context.root)
        found: list[Element] = []
        for container in self._containers(context):
            device = self._device(container, parents)
            if device is None:
                continue
            for index in range(self.MAX_TARGET_MACROS, 32):
                if not self._extra_macro_is_default(device, container, index):
                    found.append(container)
                    break
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        containers = self._containers(context)
        non_default = self._non_default_extras(context)
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(containers),
            blocking=bool(non_default),
            effective_risk=Risk.LOSSY if non_default else Risk.SAFE,
            details=[
                f"{len(containers)} Live 13 rack macro layouts "
                f"({len(non_default)} with non-default macros 16..31)"
            ],
            unresolved=[
                "Non-default macros above 16 cannot be represented in Live 12"
            ]
            if non_default
            else [],
        )

    def _convert_device(
        self,
        device: Element,
        container: Element,
        parents: dict[Element, Element],
        removed_paths: list[str],
    ) -> int:
        controls = [
            child
            for child in list(container)
            if _numbered_suffix(child.tag, "MacroControls") is not None
        ]
        index = list(device).index(container)
        changes = 0
        for control in controls:
            number = _numbered_suffix(control.tag, "MacroControls")
            if number is None:
                continue
            if number < self.MAX_TARGET_MACROS:
                device.insert(index, control)
                index += 1
                changes += 1
            else:
                changes += 1
        device.remove(container)
        changes += 1

        for child in list(device):
            for prefix in self.LIVE13_ONLY_PREFIXES:
                if _numbered_suffix(child.tag, prefix) is not None:
                    removed_paths.append(element_path(child, parents))
                    device.remove(child)
                    changes += 1
                    break
            else:
                for prefix in self.EXTRA_TAG_PREFIXES[1:]:
                    number = _numbered_suffix(child.tag, prefix)
                    if number is not None and number >= self.MAX_TARGET_MACROS:
                        removed_paths.append(element_path(child, parents))
                        device.remove(child)
                        changes += 1
                        break
        changes += self._add_force_display_flags(device)
        return changes

    def _add_force_display_flags(self, device: Element) -> int:
        """Write the Live 12 per-macro ForceDisplayGenericValue defaults.

        Both Live 12 rack fixtures carry 16 ``false`` nodes; Live 13 has none.
        """
        if device.tag not in self.GROUP_DEVICE_TAGS:
            return 0
        if any(
            child.tag.startswith("ForceDisplayGenericValue.")
            for child in device
        ):
            return 0
        anchor = device.find("AreMacroControlsVisible")
        index = (
            list(device).index(anchor)
            if anchor is not None
            else len(list(device))
        )
        added = 0
        for number in range(self.FORCE_DISPLAY_COUNT):
            element = Element(f"ForceDisplayGenericValue.{number}")
            element.set("Value", "false")
            device.insert(index + added, element)
            added += 1
        return added

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        non_default = {
            id(container) for container in self._non_default_extras(context)
        }
        changes = 0
        kept = 0
        removed_paths: list[str] = []
        converted = 0
        for container in self._containers(context):
            if id(container) in non_default:
                kept += 1
                continue
            device = self._device(container, parents)
            if device is None:
                continue
            removed_paths.append(element_path(container, parents))
            changes += self._convert_device(
                device, container, parents, removed_paths
            )
            converted += 1
        outcome = RuleOutcome(
            self.id,
            applied=changes > 0,
            changes=changes,
            details=[f"Converted {converted} rack macro layouts"],
            removed_paths=removed_paths,
        )
        if kept:
            outcome.warnings.append(
                f"Preserved {kept} rack layouts with non-default macros 16..31"
            )
            outcome.lossy_features.append("macros above 16")
        return outcome


class PowerMacroMappingCurveRule(ConversionRule):
    id = "LB021"
    description = "Convert Live 13 PowerMacroMappingCurve to Live 12 PowerMacroMappingRange."
    evidence = (
        "The 05-plugins and 06-automation Live 13 fixtures store "
        "PowerMacroMappingCurve (InMin/InMax plus default curve breakpoints) "
        "in plugin presets. The Live 12 targets store PowerMacroMappingRange "
        "with Min/Max equal to the source InMin/InMax. All three occurrences "
        "per fixture use the default curve; non-default curves block strict "
        "conversion."
    )
    risk = Risk.WARNING
    category = Category.RENAME

    def _candidates(self, context: RuleContext) -> list[Element]:
        return list(context.root.iter("PowerMacroMappingCurve"))

    def _is_default(self, curve: Element) -> bool:
        if not _value_is(curve.find("OutMin"), "0"):
            return False
        if not _value_is(curve.find("OutMax"), "1"):
            return False
        if not _value_is(curve.find("ModulationOutMin"), "-1"):
            return False
        if not _value_is(curve.find("ModulationOutMax"), "1"):
            return False
        if curve.find("InMin") is None or curve.find("InMax") is None:
            return False
        breakpoints = list(curve.iter("MappingCurveBreakpoint"))
        points = [
            (
                point.attrib.get("X"),
                point.attrib.get("Y"),
                point.attrib.get("Bend"),
            )
            for point in breakpoints
        ]
        return points == [("0", "0", "0"), ("0", "1", "0"), ("1", "0", "0")]

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        non_default = [curve for curve in candidates if not self._is_default(curve)]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            blocking=bool(non_default),
            effective_risk=Risk.LOSSY if non_default else Risk.WARNING,
            details=[
                f"{len(candidates)} PowerMacroMappingCurve nodes "
                f"({len(candidates) - len(non_default)} default)"
            ],
            unresolved=["Non-default macro mapping curves have no verified mapping"]
            if non_default
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        changes = 0
        kept = 0
        removed_paths: list[str] = []
        for curve in self._candidates(context):
            if not self._is_default(curve):
                kept += 1
                continue
            parent = parents.get(curve)
            if parent is None:
                continue
            minimum = curve.find("InMin")
            maximum = curve.find("InMax")
            if minimum is None or maximum is None:
                kept += 1
                continue
            removed_paths.append(element_path(curve, parents))
            replacement = Element("PowerMacroMappingRange")
            replacement.append(deepcopy(minimum))
            replacement[-1].tag = "Min"
            replacement.append(deepcopy(maximum))
            replacement[-1].tag = "Max"
            index = list(parent).index(curve)
            parent.insert(index, replacement)
            parent.remove(curve)
            changes += 1
        outcome = RuleOutcome(
            self.id,
            applied=changes > 0,
            changes=changes,
            details=[f"Converted {changes} macro mapping curves"],
            removed_paths=removed_paths,
            warnings=[
                "Macro mapping curve shape was reduced to Min/Max as the "
                "Live 12 target does."
            ]
            if changes
            else [],
        )
        if kept:
            outcome.warnings.append(f"Preserved {kept} non-default mapping curves")
            outcome.lossy_features.append("non-default macro mapping curves")
        return outcome


class ChainSelectorLayoutRule(ConversionRule):
    id = "LB022"
    description = (
        "Flatten the Live 13 ChainSelector Timeable wrapper and move "
        "RelativePosition to the Live 12 ChainSelectorRelativePosition."
    )
    evidence = (
        "In the 04-devices pair the DrumGroupDevice and InstrumentGroupDevice "
        "ChainSelector in Live 13 contains <Timeable> (LomId, Manual, "
        "AutomationTarget, ModulationTarget) and <RelativePosition "
        "Value=\"-1073741824\">. The Live 12 targets write those Timeable "
        "children directly under ChainSelector, insert a MidiControllerRange "
        "0..127 after Manual, and store the same relative position as the "
        "device-level <ChainSelectorRelativePosition Value=\"-1073741824\"> "
        "immediately after ChainSelector."
    )
    risk = Risk.WARNING
    category = Category.RESTRUCTURE

    ALLOWED_TIMEABLE_CHILDREN = {
        "LomId",
        "MacroMappingMode",
        "Manual",
        "AutomationTarget",
        "ModulationTarget",
    }

    def _selectors(self, context: RuleContext) -> list[Element]:
        return [
            selector
            for selector in context.root.iter("ChainSelector")
            if selector.find("Timeable") is not None
            or selector.find("RelativePosition") is not None
        ]

    def _unknown_children(self, selector: Element) -> list[str]:
        timeable = selector.find("Timeable")
        if timeable is None:
            return []
        return [
            child.tag
            for child in timeable
            if child.tag not in self.ALLOWED_TIMEABLE_CHILDREN
        ]

    def assess(self, context: RuleContext) -> RuleAssessment:
        selectors = self._selectors(context)
        unknown = [
            tag
            for selector in selectors
            for tag in self._unknown_children(selector)
        ]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(selectors),
            blocking=bool(unknown),
            effective_risk=Risk.LOSSY if unknown else Risk.WARNING,
            details=[f"{len(selectors)} Live 13 ChainSelector layouts"],
            unresolved=[
                f"Unhandled ChainSelector Timeable child: {sorted(set(unknown))}"
            ]
            if unknown
            else [],
        )

    @staticmethod
    def _midi_controller_range() -> Element:
        element = Element("MidiControllerRange")
        minimum = Element("Min")
        minimum.set("Value", "0")
        maximum = Element("Max")
        maximum.set("Value", "127")
        element.append(minimum)
        element.append(maximum)
        return element

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        changes = 0
        kept = 0
        removed_paths: list[str] = []
        selectors = self._selectors(context)
        for selector in selectors:
            if self._unknown_children(selector):
                kept += 1
                continue
            timeable = selector.find("Timeable")
            if timeable is not None:
                removed_paths.append(element_path(timeable, parents))
                index = list(selector).index(timeable)
                for offset, child in enumerate(list(timeable)):
                    selector.insert(index + offset, child)
                selector.remove(timeable)
                changes += 1
            if (
                selector.find("MidiControllerRange") is None
                and selector.find("Manual") is not None
            ):
                manual = selector.find("Manual")
                selector.insert(
                    list(selector).index(manual) + 1,
                    self._midi_controller_range(),
                )
                changes += 1
            relative = selector.find("RelativePosition")
            device = parents.get(selector)
            if relative is not None and device is not None:
                removed_paths.append(element_path(relative, parents))
                selector.remove(relative)
                relative.tag = "ChainSelectorRelativePosition"
                device.insert(list(device).index(selector) + 1, relative)
                changes += 1
        outcome = RuleOutcome(
            self.id,
            applied=changes > 0,
            changes=changes,
            details=[f"Normalised {len(selectors) - kept} chain selectors"],
            removed_paths=removed_paths,
            warnings=[
                "Chain selector layout was restructured and a default MIDI "
                "controller range 0..127 was added; verify rack chain "
                "selection after opening the converted project."
            ]
            if changes
            else [],
        )
        if kept:
            outcome.warnings.append(
                f"Preserved {kept} unhandled chain selectors"
            )
            outcome.lossy_features.append("unhandled ChainSelector children")
        return outcome


class NoteDispatchSettingsRule(ConversionRule):
    id = "LB023"
    description = "Remove default Live 13 NoteDispatchSettings from instrument racks."
    evidence = (
        "The 04-devices Live 13 InstrumentGroupDevice carries one "
        "NoteDispatchSettings node (RoundRobinEnabled=false, Mode=0, "
        "ResetPeriod=0, RandomSeed=1935311863). The matching Live 12 target "
        "has no NoteDispatchSettings or RoundRobinEnabled node anywhere. "
        "Non-default round-robin settings have no verified Live 12 mapping."
    )
    risk = Risk.WARNING
    category = Category.PARAMETER

    def _candidates(self, context: RuleContext) -> list[Element]:
        return list(context.root.iter("NoteDispatchSettings"))

    @staticmethod
    def _settings_are_default(element: Element) -> bool:
        for tag, expected in (
            ("RoundRobinEnabled", "false"),
            ("Mode", "0"),
            ("ResetPeriod", "0"),
        ):
            child = element.find(tag)
            if child is not None and not _value_is(child.find("Manual"), expected):
                return False
        return True

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        non_default = [
            element
            for element in candidates
            if not self._settings_are_default(element)
        ]
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            blocking=bool(non_default),
            effective_risk=Risk.LOSSY if non_default else Risk.WARNING,
            details=[
                f"{len(candidates)} NoteDispatchSettings nodes "
                f"({len(candidates) - len(non_default)} default)"
            ],
            unresolved=[
                "Non-default note dispatch settings have no verified Live 12 mapping"
            ]
            if non_default
            else [],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        parents = _parents(context.root)
        removed = 0
        kept = 0
        paths: list[str] = []
        for element in self._candidates(context):
            if not self._settings_are_default(element):
                kept += 1
                continue
            path = element_path(element, parents)
            if remove_element(parents, element):
                removed += 1
                paths.append(path)
        outcome = RuleOutcome(
            self.id,
            applied=removed > 0,
            changes=removed,
            details=[f"Removed {removed} default NoteDispatchSettings nodes"],
            warnings=[
                "NoteDispatchSettings is not written by Live 12; default "
                "round-robin state was dropped. Verify instrument note "
                "dispatch after opening the converted project."
            ]
            if removed
            else [],
            removed_paths=paths,
        )
        if kept:
            outcome.warnings.append(f"Preserved {kept} non-default NoteDispatchSettings")
            outcome.lossy_features.append("note dispatch settings")
        return outcome


class ClipTakeMetadataRule(ConversionRule):
    id = "LB024"
    description = "Restore per-clip TakeId values from a Live 12 target template."
    evidence = (
        "TakeId is not a deterministic version mapping: across the 01..07 "
        "pairs Live 13 TakeId=0 stays 0 in some clips (01, 03, 06) but becomes "
        "-1 in others (02, 04, 05, 07), and Live 12 accepts both. TakeId "
        "describes per-clip take state, so a matching Live 12 template clip is "
        "the only trustworthy source. Without a template the Live 13 values "
        "are preserved. SamplesToAutoWarp shows the same fixture-level "
        "variation and is left untouched because it changes warp behaviour."
    )
    risk = Risk.WARNING
    category = Category.PARAMETER
    modes = ("strict", "best-effort", "lossy")
    CLIP_TAGS = ("MidiClip", "AudioClip")

    def _tracks(self, root: Element) -> list[Element]:
        live_set = root.find("LiveSet")
        tracks = live_set.find("Tracks") if live_set is not None else None
        if tracks is None:
            return []
        return [child for child in tracks if isinstance(child.tag, str)]

    def _clips(self, track: Element) -> list[Element]:
        return [
            element
            for element in track.iter()
            if element.tag in self.CLIP_TAGS
        ]

    @staticmethod
    def _value(element: Element | None) -> str | None:
        return element.attrib.get("Value") if element is not None else None

    def _clip_signature(self, clip: Element) -> tuple:
        """Identity that must match before per-clip template data is copied.

        TakeId is intentionally excluded: it is the value being restored.
        SamplesToAutoWarp is excluded because the rule leaves it untouched.
        The remaining fields describe the clip itself, so a generic Live 12
        template without the same clips cannot donate take metadata.
        """
        loop = clip.find("Loop")
        note_count = len(list(clip.iter("MidiNoteEvent")))
        sample_paths = tuple(
            sorted(
                self._value(sample.find("FileRef/RelativePath"))
                or self._value(sample.find("FileRef/Path"))
                or ""
                for sample in clip.iter("SampleRef")
            )
        )
        return (
            clip.tag,
            self._value(clip.find("Name")) or "",
            clip.attrib.get("Time"),
            self._value(clip.find("CurrentStart")),
            self._value(clip.find("CurrentEnd")),
            self._value(loop.find("LoopStart")) if loop is not None else None,
            self._value(loop.find("LoopEnd")) if loop is not None else None,
            self._value(loop.find("LoopOn")) if loop is not None else None,
            note_count,
            sample_paths,
        )

    def _track_signature(self, track: Element) -> tuple[str, str]:
        return (track.tag, self._value(track.find("Name")) or "")

    def _pairs(
        self, context: RuleContext
    ) -> list[tuple[Element, Element]]:
        """Pair clips only when the whole project layout corresponds.

        A generic Live 12 template is allowed, but per-clip take state is
        project-specific.  If tracks, track names, clip counts or clip
        identities differ, no take metadata is copied at all.
        """
        if context.target_template is None:
            return []
        source_tracks = self._tracks(context.root)
        template_tracks = self._tracks(context.target_template.getroot())
        if len(source_tracks) != len(template_tracks):
            return []
        pairs: list[tuple[Element, Element]] = []
        for source_track, template_track in zip(
            source_tracks, template_tracks
        ):
            if self._track_signature(source_track) != self._track_signature(
                template_track
            ):
                return []
            source_clips = self._clips(source_track)
            template_clips = self._clips(template_track)
            if len(source_clips) != len(template_clips):
                return []
            for source_clip, template_clip in zip(
                source_clips, template_clips
            ):
                if self._clip_signature(source_clip) != self._clip_signature(
                    template_clip
                ):
                    return []
                pairs.append((source_clip, template_clip))
        return pairs

    def _restorable(
        self, context: RuleContext
    ) -> list[tuple[Element, Element]]:
        """Return (target node, template node) pairs that differ in value."""
        restorable: list[tuple[Element, Element]] = []
        for source_clip, template_clip in self._pairs(context):
            source_take = source_clip.find("TakeId")
            template_take = template_clip.find("TakeId")
            if (
                source_take is not None
                and template_take is not None
                and _value(source_take) != _value(template_take)
            ):
                restorable.append((source_take, template_take))
        return restorable

    def assess(self, context: RuleContext) -> RuleAssessment:
        if context.target_template is None:
            return RuleAssessment(self.id)
        restorable = self._restorable(context)
        details = [
            f"{len(restorable)} clip metadata values restorable from the template"
        ]
        if not self._pairs(context):
            details.append(
                "Template track/clip layout does not correspond; no per-clip "
                "metadata is copied."
            )
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(restorable),
            effective_risk=Risk.WARNING,
            details=details,
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        restorable = self._restorable(context)
        for target, template in restorable:
            target.set("Value", template.attrib.get("Value", ""))
        outcome = RuleOutcome(
            self.id,
            applied=bool(restorable),
            changes=len(restorable),
            details=[
                f"Restored {len(restorable)} TakeId values from the target template"
            ],
            warnings=[
                "TakeId values were copied from the Live 12 template; verify "
                "take behaviour after opening the converted project."
            ]
            if restorable
            else [],
        )
        return outcome


class ParameterRangeRestoreRule(ConversionRule):
    id = "LB016"
    description = (
        "Restore MidiControllerRange/MidiCCOnOffThresholds metadata from a "
        "Live 12 target template."
    )
    evidence = (
        "Live 13 removes the per-parameter MidiControllerRange and "
        "MidiCCOnOffThresholds nodes that Live 12 writes for every automatable "
        "parameter. The ranges are device metadata, not project content. When "
        "a Live 12 template with the same devices is supplied, missing nodes "
        "are copied from the structurally matching parameter."
    )
    risk = Risk.WARNING
    category = Category.PARAMETER
    modes = ("strict", "best-effort", "lossy")

    def _template_children(
        self, context: RuleContext
    ) -> dict[tuple[str, str, str, str, str], Element]:
        if context.target_template is None:
            return {}
        parents = _parents(context.target_template.getroot())
        result: dict[tuple[str, str, str, str, str], Element] = {}
        for parameter in context.target_template.getroot().iter():
            for child in parameter:
                if child.tag in {"MidiControllerRange", "MidiCCOnOffThresholds"}:
                    result[_parameter_key(parameter, child.tag, parents)] = child
        return result

    def _missing(
        self, context: RuleContext
    ) -> list[tuple[Element, Element]]:
        template = self._template_children(context)
        if not template:
            return []
        parents = _parents(context.root)
        parameter_tags = {key[3] for key in template}
        by_key: dict[tuple[str, tuple[str, str, str, str, str]], Element] = {}
        present: set[tuple[str, str, str, str, str]] = set()
        for parameter in context.root.iter():
            if parameter.tag not in parameter_tags:
                continue
            for child_tag in ("MidiControllerRange", "MidiCCOnOffThresholds"):
                key = _parameter_key(parameter, child_tag, parents)
                by_key[(parameter.tag, key)] = parameter
                if parameter.find(child_tag) is not None:
                    present.add(key)
        missing: list[tuple[Element, Element]] = []
        for key, template_child in template.items():
            if key in present:
                continue
            parameter_tag, child_tag = key[3], key[4]
            parameter = by_key.get((parameter_tag, key))
            if parameter is not None and parameter.find(child_tag) is None:
                missing.append((parameter, template_child))
        return missing

    def assess(self, context: RuleContext) -> RuleAssessment:
        if context.target_template is None:
            return RuleAssessment(self.id)
        missing = self._missing(context)
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(missing),
            effective_risk=Risk.WARNING,
            details=[
                f"{len(missing)} parameter range nodes available from the target template"
            ],
        )

    @staticmethod
    def _insert(parameter: Element, child: Element) -> None:
        anchor = None
        for existing in parameter:
            if existing.tag in {"AutomationTarget", "ModulationTarget"}:
                anchor = existing
                break
        if anchor is not None:
            parameter.insert(list(parameter).index(anchor), deepcopy(child))
            return
        manual = parameter.find("Manual")
        if manual is not None:
            index = list(parameter).index(manual) + 1
            parameter.insert(index, deepcopy(child))
            return
        parameter.append(deepcopy(child))

    def apply(self, context: RuleContext) -> RuleOutcome:
        missing = self._missing(context)
        for parameter, child in missing:
            self._insert(parameter, child)
        return RuleOutcome(
            self.id,
            applied=bool(missing),
            changes=len(missing),
            details=[f"Restored {len(missing)} parameter range nodes from template"],
            warnings=[
                "Parameter ranges were copied from a Live 12 template; verify "
                "device behaviour after opening the converted project."
            ]
            if missing
            else [],
        )


RULES: tuple[ConversionRule, ...] = (
    VersionMetadataRule(),
    OverwriteProtectionNumberRule(),
    ViewStateCleanupRule(),
    AddTargetViewStateRule(),
    MacroMappingModeRule(),
    TrackPointeeRule(),
    SavedPlayingStateRule(),
    EffectiveFreezeRule(),
    ReturnTrackMainSequencerRule(),
    ReturnTrackFreezeSlotsRule(),
    AraArchivesRule(),
    GroovePoolClipFeaturesRule(),
    ProjectClipFeaturesRule(),
    AppResourcePathRule(),
    AudioClipAraMetadataRule(),
    SampleDefaultChannelCountRule(),
    AudioClipAraCloneIdRule(),
    RackMacroLayoutRule(),
    ChainSelectorLayoutRule(),
    NoteDispatchSettingsRule(),
    PowerMacroMappingCurveRule(),
    ClipTakeMetadataRule(),
    ParameterRangeRestoreRule(),
)

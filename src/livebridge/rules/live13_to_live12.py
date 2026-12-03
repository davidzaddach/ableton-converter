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
        "them. They describe the last transport position, not project content."
    )
    risk = Risk.SAFE
    category = Category.RESTRUCTURE

    def _candidates(self, context: RuleContext) -> list[Element]:
        found: list[Element] = []
        # Live 12 already stores this playback state on MIDI/audio/group
        # tracks.  Live 13 additionally writes it for return, main and
        # pre-hear tracks, where Live 12 does not expect it.
        affected = {"ReturnTrack", "MainTrack", "PreHearTrack"}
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


class ProjectClipTakeIdRule(ConversionRule):
    id = "LB014"
    description = "Map Live 13 project MIDI-clip TakeId=0 to the Live 12 sentinel -1."
    evidence = (
        "Both Live 12 fixtures store TakeId=-1 on the project MIDI clip and "
        "TakeId=0 on the built-in GroovePool clip; Live 13 stores 0 on both. "
        "The field is a take identifier, not audio content. Audio clips are "
        "not covered by the fixtures, so the rule does not touch them."
    )
    risk = Risk.WARNING
    category = Category.PARAMETER

    def _candidates(self, context: RuleContext) -> list[Element]:
        parents = _parents(context.root)
        found: list[Element] = []
        for clip in context.root.iter("MidiClip"):
            if _in_groove_pool(clip, parents):
                continue
            take_id = clip.find("TakeId")
            if take_id is not None and _value(take_id) == "0":
                found.append(take_id)
        return found

    def assess(self, context: RuleContext) -> RuleAssessment:
        candidates = self._candidates(context)
        return RuleAssessment(
            rule_id=self.id,
            applicable=len(candidates),
            effective_risk=Risk.WARNING,
            details=[f"{len(candidates)} project-clip TakeId=0 values"],
        )

    def apply(self, context: RuleContext) -> RuleOutcome:
        candidates = self._candidates(context)
        for element in candidates:
            element.set("Value", "-1")
        return RuleOutcome(
            self.id,
            applied=bool(candidates),
            changes=len(candidates),
            details=[f"Mapped {len(candidates)} project-clip TakeId values to -1"],
            warnings=[
                "TakeId=0 was mapped to -1 based on the Live 12 fixtures; "
                "take semantics are not publicly documented."
            ]
            if candidates
            else [],
        )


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


def _parameter_key(
    parameter: Element, child_tag: str, parents: dict[Element, Element]
) -> tuple[str, str, str, str]:
    owner = _owner_element(parameter, parents)
    return (
        _absolute_index_path(owner, parents),
        _relative_index_path(parameter, owner, parents),
        parameter.tag,
        child_tag,
    )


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
    ) -> dict[tuple[str, str, str, str], Element]:
        if context.target_template is None:
            return {}
        parents = _parents(context.target_template.getroot())
        result: dict[tuple[str, str, str, str], Element] = {}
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
        present = {
            _parameter_key(parameter, child.tag, parents)
            for parameter in context.root.iter()
            for child in parameter
            if child.tag in {"MidiControllerRange", "MidiCCOnOffThresholds"}
        }
        missing: list[tuple[Element, Element]] = []
        for key, template_child in template.items():
            if key in present:
                continue
            owner_path, relative_path, parameter_tag, child_tag = key
            for parameter in context.root.iter(parameter_tag):
                if _parameter_key(parameter, child_tag, parents) != key:
                    continue
                if parameter.find(child_tag) is None:
                    missing.append((parameter, template_child))
                break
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
    ProjectClipTakeIdRule(),
    AppResourcePathRule(),
    ParameterRangeRestoreRule(),
)

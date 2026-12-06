"""Semantic content verification for converted ALS projects.

Structural comparison answers "does the XML look like the target?".  This
module answers a different question: "did the musical and project content
survive?"  It extracts tempo, time signatures, tracks, scenes, clips, MIDI
notes, automation, arrangement data, sample references, warp state, device
state and routing, then compares the source with the converted document.

The snapshot deliberately ignores values that conversion is allowed to change
(for example ``TakeId`` sentinels, ``MacroMappingMode`` defaults, view state and
generated ids).  A content difference is a safety failure and blocks writing.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any
from xml.etree.ElementTree import Element, ElementTree

from .inspector import (
    AUDIO_EXTENSIONS,
    MAX_DEVICE_TAGS,
    PLUGIN_DEVICE_TAGS,
    TRACK_TAGS,
)

# Clips inside these containers are not project clips.  Freeze sequencer slots
# are cache data, the GroovePool contains the built-in groove preview, and take
# lanes are handled separately as arrangement content.
NON_PROJECT_CONTAINERS = {"GroovePool", "FreezeSequencer"}

# Clip children that are allowed to change during conversion and therefore must
# not be part of the semantic snapshot.
IGNORED_CLIP_CHILDREN = {
    "TakeId",
    "MidiClipType",
    "StepSequencer",
    "MxSequencerSlot",
    "MacroMappingMode",
}

# Sub-trees whose exact structure is musical content.  Comparing a canonical
# representation catches changes that a summary count would miss.
MIDI_DETAIL_TAGS = (
    "PerNoteEventStore",
    "NoteProbabilityGroups",
    "ProbabilityGroupIdGenerator",
    "NoteIdGenerator",
    "ScaleInformation",
    "GrooveSettings",
    "AutomationEnvelopes",
)

AUDIO_DETAIL_TAGS = (
    "SampleRef",
    "WarpMode",
    "IsWarped",
    "WarpMarkers",
    "AutomationEnvelopes",
)

# Nodes that the documented conversion rules may add, remove or rewrite.  They
# are excluded from device/routing state hashes so that a legitimate conversion
# change does not look like lost plugin state.
CONVERSION_MUTABLE_TAGS = {
    "MacroMappingMode",
    "MidiControllerRange",
    "MidiCCOnOffThresholds",
    "ViewStateFxSlotCount",
    "OverwriteProtectionNumber",
}

# Tags that LB018 removes from SampleRef. They are version-specific metadata,
# not musical content or sample identity.
AUDIO_METADATA_TAGS = {
    "DefaultChannelCount",
}

# Device layout that LB020/LB021 may restructure.  The device hash compares
# semantic state, so it hoists the Live 13 MacroControls container and drops
# macro data that has no Live 12 representation.
DEVICE_ONLY_TAG_PREFIXES = (
    "MacroIndicesInVisibleOrder.",
    "MacroValueDisplayFormat.",
    "MacroAppearance.",
    "ForceDisplayGenericValue.",
)
DEVICE_IGNORED_TAGS = {
    "ChainSelectorRelativePosition",
    # LB023 removes default Live 13 note-dispatch settings; the rule reports
    # the removal and blocks non-default values.
    "NoteDispatchSettings",
}
DEVICE_NUMBERED_TAG_PREFIXES = (
    "MacroControls.",
    "MacroAnnotations.",
    "MacroDefaults.",
    "MacroDisplayNames.",
    "MacroColor.",
    "ExcludeMacroFromRandomization.",
    "ExcludeMacroFromSnapshots.",
)
DEVICE_MAX_TARGET_MACROS = 16


def _tag_number(tag: str, prefix: str) -> int | None:
    if not tag.startswith(prefix):
        return None
    suffix = tag[len(prefix) :]
    return int(suffix) if suffix.isdigit() else None


def _ignored_device_tag(tag: str) -> bool:
    if tag in CONVERSION_MUTABLE_TAGS:
        return True
    if tag in DEVICE_IGNORED_TAGS:
        return True
    if tag.startswith(DEVICE_ONLY_TAG_PREFIXES):
        return True
    for prefix in DEVICE_NUMBERED_TAG_PREFIXES:
        number = _tag_number(tag, prefix)
        if number is not None and number >= DEVICE_MAX_TARGET_MACROS:
            return True
    return False

# Routing and mixer state that must survive conversion.  The paths are relative
# to a track element; absent paths are simply omitted.
ROUTING_PATHS = (
    "DeviceChain/AudioInputRouting",
    "DeviceChain/AudioOutputRouting",
    "DeviceChain/MidiInputRouting",
    "DeviceChain/MidiOutputRouting",
    "DeviceChain/Mixer/Volume",
    "DeviceChain/Mixer/Pan",
    "DeviceChain/Mixer/Sends",
    "DeviceChain/Mixer/CrossFadeState",
    "DeviceChain/Mixer/SoloSink",
    "TrackGroupId",
    "LinkedTrackGroupId",
    "Freeze",
    "PostProcessFreezeClips",
)


def _value(element: Element | None, name: str | None = None) -> str | None:
    if element is None:
        return None
    if name is None:
        return element.attrib.get("Value")
    return _value(element.find(name))


def _child_value(element: Element | None, path: str) -> str | None:
    if element is None:
        return None
    return _value(element.find(path))


def _parents(root: Element) -> dict[Element, Element]:
    return {child: parent for parent in root.iter() for child in parent}


def _ancestors(element: Element, parents: dict[Element, Element]) -> list[Element]:
    chain: list[Element] = []
    current = parents.get(element)
    while current is not None:
        chain.append(current)
        current = parents.get(current)
    return chain


def _owner_track(
    element: Element, parents: dict[Element, Element]
) -> Element | None:
    for ancestor in _ancestors(element, parents):
        if ancestor.tag in TRACK_TAGS:
            return ancestor
    return None


def _track_key(track: Element) -> str:
    return f"{track.tag}:{track.attrib.get('Id', '?')}"


def _track_name(track: Element) -> str:
    name = track.find("Name")
    if name is not None:
        for key in ("EffectiveName", "UserName", "MemorizedFirstClipName"):
            value = _child_value(name, key)
            if value:
                return value
    return ""


def _canonical(
    element: Element | None,
    path: str = "",
    ignore_tags: frozenset[str] = frozenset(),
    device_mode: bool = False,
) -> dict[str, Any] | None:
    """Return an order-preserving, whitespace-insensitive representation."""
    if element is None or element.tag in ignore_tags:
        return None
    if element.tag in AUDIO_METADATA_TAGS:
        return None
    if device_mode and _ignored_device_tag(element.tag):
        return None
    if device_mode and element.tag == "PowerMacroMappingCurve":
        minimum = element.find("InMin")
        maximum = element.find("InMax")
        if minimum is not None and maximum is not None:
            mapped_path = path.rsplit("/", 1)[0] + "/PowerMacroMappingRange"
            return {
                "path": mapped_path,
                "tag": "PowerMacroMappingRange",
                "attributes": dict(element.attrib),
                "children": [
                    {
                        "path": f"{mapped_path}/Min",
                        "tag": "Min",
                        "attributes": dict(minimum.attrib),
                    },
                    {
                        "path": f"{mapped_path}/Max",
                        "tag": "Max",
                        "attributes": dict(maximum.attrib),
                    },
                ],
            }
    attributes = dict(element.attrib)
    # Application-bundle paths are intentionally rewritten by LB015.  Compare
    # their resource suffix instead of the installation prefix.
    if element.tag == "Path":
        value = attributes.get("Value")
        marker = ".app/Contents/App-Resources"
        if value and marker in value:
            attributes["Value"] = "<APP_RESOURCES>" + value[
                value.index(marker) + len(marker) :
            ]
    node: dict[str, Any] = {
        "path": path,
        "tag": element.tag,
        "attributes": attributes,
    }
    text = (element.text or "").strip()
    if text:
        node["text"] = text
    children: list[dict[str, Any]] = []
    for child in element:
        if not isinstance(child.tag, str):
            continue
        if (
            device_mode
            and child.tag == "MacroControls"
            and any(
                _tag_number(grandchild.tag, "MacroControls.") is not None
                for grandchild in child
            )
        ):
            for grandchild in child:
                nested = _canonical(
                    grandchild,
                    f"{path}/{grandchild.tag}",
                    ignore_tags,
                    device_mode=True,
                )
                if nested is not None:
                    children.append(nested)
            continue
        if device_mode and child.tag == "Timeable":
            # LB022 flattens the Live 13 Timeable wrapper into ChainSelector.
            for grandchild in child:
                nested = _canonical(
                    grandchild,
                    f"{path}/{grandchild.tag}",
                    ignore_tags,
                    device_mode=True,
                )
                if nested is not None:
                    children.append(nested)
            continue
        if (
            device_mode
            and element.tag == "ChainSelector"
            and child.tag == "RelativePosition"
        ):
            # LB022 moves this to the device-level ChainSelectorRelativePosition.
            continue
        nested = _canonical(
            child, f"{path}/{child.tag}", ignore_tags, device_mode
        )
        if nested is not None:
            children.append(nested)
    if children:
        node["children"] = children
    return node


def _canonical_list(
    parent: Element | None,
    tags: tuple[str, ...],
    ignore_tags: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    if parent is None:
        return {}
    return {
        tag: _canonical(parent.find(tag), tag, ignore_tags)
        for tag in tags
        if parent.find(tag) is not None
    }


def _clip_kind(clip: Element, parents: dict[Element, Element]) -> str:
    ancestors = {ancestor.tag for ancestor in _ancestors(clip, parents)}
    if "GroovePool" in ancestors:
        return "groove_pool"
    if "TakeLanes" in ancestors:
        return "take_lane"
    # Live 12 and 13 store arrangement clips in the track's ArrangerAutomation
    # container. The ArrangementClipsListWrapper is present but empty in the
    # observed fixtures, so it cannot be used as the only marker.
    if ancestors & {"ArrangerAutomation", "ArrangementClipsListWrapper"}:
        return "arrangement"
    return "session"


def _session_slot_index(
    clip: Element, parents: dict[Element, Element]
) -> int | None:
    current: Element | None = parents.get(clip)
    while current is not None and current.tag not in TRACK_TAGS:
        parent = parents.get(current)
        if (
            current.tag == "ClipSlot"
            and parent is not None
            and parent.tag == "ClipSlotList"
        ):
            return list(parent).index(current)
        current = parent
    return None


def _lane_index(clip: Element, parents: dict[Element, Element]) -> int | None:
    current: Element | None = parents.get(clip)
    while current is not None and current.tag not in TRACK_TAGS:
        if current.tag == "TakeLane":
            parent = parents.get(current)
            if parent is not None:
                return list(parent).index(current)
        current = parents.get(current)
    return None


def _midi_notes(clip: Element) -> list[dict[str, Any]]:
    notes: list[dict[str, Any]] = []
    for key_track in clip.iter("KeyTrack"):
        key = _child_value(key_track, "MidiKey")
        key_track_id = key_track.attrib.get("Id")
        for note in key_track.iter("MidiNoteEvent"):
            entry = {
                "key": key,
                "key_track_id": key_track_id,
                "time": note.attrib.get("Time"),
                "duration": note.attrib.get("Duration"),
                "velocity": note.attrib.get("Velocity"),
                "off_velocity": note.attrib.get("OffVelocity"),
                "note_id": note.attrib.get("NoteId"),
            }
            # Preserve any additional per-note attributes Ableton may add.
            for name, value in note.attrib.items():
                if name not in {"Time", "Duration", "Velocity", "OffVelocity", "NoteId"}:
                    entry[f"extra_{name}"] = value
            notes.append(entry)
    notes.sort(
        key=lambda item: (
            item.get("time") or "",
            item.get("key") or "",
            item.get("note_id") or "",
        )
    )
    return notes


def _sample_references(clip: Element) -> list[dict[str, Any]]:
    references: list[dict[str, Any]] = []
    for sample in clip.iter("SampleRef"):
        for file_ref in sample.iter("FileRef"):
            relative = _child_value(file_ref, "RelativePath")
            absolute = _child_value(file_ref, "Path")
            suffix = (relative or absolute or "").rsplit(".", 1)[-1].lower()
            references.append(
                {
                    "relative_path": relative,
                    "absolute_path": absolute,
                    "relative_path_type": _child_value(file_ref, "RelativePathType"),
                    "file_type": _child_value(file_ref, "Type"),
                    "is_audio": f".{suffix}" in AUDIO_EXTENSIONS if suffix else False,
                    "canonical": _canonical(
                        sample, "SampleRef", frozenset(AUDIO_METADATA_TAGS)
                    ),
                }
            )
    references.sort(key=lambda item: (item["relative_path"] or "", item["absolute_path"] or ""))
    return references


def _warp_state(clip: Element) -> list[dict[str, Any]]:
    state: list[dict[str, Any]] = []
    for element in clip.iter():
        if not isinstance(element.tag, str) or "Warp" not in element.tag:
            continue
        state.append(_canonical(element, element.tag))
    return state


def _clip_entry(clip: Element, parents: dict[Element, Element]) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "kind": _clip_kind(clip, parents),
        "id": clip.attrib.get("Id"),
        "name": _child_value(clip, "Name") or "",
        "time": clip.attrib.get("Time"),
        "current_start": _child_value(clip, "CurrentStart"),
        "current_end": _child_value(clip, "CurrentEnd"),
        "loop": _canonical(clip.find("Loop"), "Loop"),
        "time_signature": _canonical(clip.find("TimeSignature"), "TimeSignature"),
        "disabled": _child_value(clip, "Disabled"),
        "color": _child_value(clip, "Color"),
    }
    if clip.tag == "MidiClip":
        entry["notes"] = _midi_notes(clip)
        entry["midi_details"] = _canonical_list(clip, MIDI_DETAIL_TAGS)
        entry["automation"] = _canonical(
            clip.find("AutomationEnvelopes"), "AutomationEnvelopes"
        )
    elif clip.tag == "AudioClip":
        entry["sample_references"] = _sample_references(clip)
        entry["warp_state"] = _warp_state(clip)
        entry["audio_details"] = _canonical_list(clip, AUDIO_DETAIL_TAGS)
        entry["automation"] = _canonical(
            clip.find("AutomationEnvelopes"), "AutomationEnvelopes"
        )
    return entry


def _track_elements(root: Element) -> list[Element]:
    live_set = root.find("LiveSet")
    tracks_parent = live_set.find("Tracks") if live_set is not None else None
    if tracks_parent is None:
        return []
    return [track for track in list(tracks_parent) if isinstance(track.tag, str)]


def _device_name(device: Element) -> str:
    user_name = _child_value(device, "UserName")
    if user_name:
        return user_name
    device_id = device.find("DeviceId")
    if device_id is not None and device_id.attrib.get("Name"):
        return device_id.attrib["Name"]
    return device.tag


def _device_kind(device: Element) -> str:
    if device.tag in PLUGIN_DEVICE_TAGS:
        return "plugin"
    if device.tag in MAX_DEVICE_TAGS:
        return "max_for_live"
    return "native"


def _count_nodes(node: dict[str, Any] | None) -> int:
    if node is None:
        return 0
    return 1 + sum(_count_nodes(child) for child in node.get("children", []))


def _state_digest(element: Element) -> tuple[str, int]:
    canonical = _canonical(
        element,
        element.tag,
        frozenset(CONVERSION_MUTABLE_TAGS),
        device_mode=True,
    )
    payload = json.dumps(
        canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest(), _count_nodes(canonical)


def _devices(root: Element) -> dict[str, dict[str, Any]]:
    devices: dict[str, dict[str, Any]] = {}
    for track in _track_elements(root):
        track_key = _track_key(track)
        for container_index, container in enumerate(track.iter("Devices")):
            for device_index, device in enumerate(list(container)):
                if not isinstance(device.tag, str):
                    continue
                digest, node_count = _state_digest(device)
                key = (
                    f"{track_key}/devices[{container_index}]"
                    f"[{device_index}]"
                )
                devices[key] = {
                    "track": track_key,
                    "index": device_index,
                    "tag": device.tag,
                    "id": device.attrib.get("Id"),
                    "name": _device_name(device),
                    "kind": _device_kind(device),
                    "state_sha256": digest,
                    "state_element_count": node_count,
                }
    return devices


def _routing(root: Element) -> dict[str, dict[str, Any]]:
    routing: dict[str, dict[str, Any]] = {}
    ignored = frozenset(CONVERSION_MUTABLE_TAGS)
    for track in _track_elements(root):
        state = {
            path: _canonical(track.find(path), path, ignored)
            for path in ROUTING_PATHS
            if track.find(path) is not None
        }
        routing[_track_key(track)] = {
            "type": track.tag,
            "name": _track_name(track),
            "state": state,
        }
    return routing


def _session_clips(
    root: Element, parents: dict[Element, Element]
) -> dict[str, dict[str, Any]]:
    clips: dict[str, dict[str, Any]] = {}
    for clip in root.iter():
        if clip.tag not in {"MidiClip", "AudioClip"}:
            continue
        if _clip_kind(clip, parents) != "session":
            continue
        ancestors = {ancestor.tag for ancestor in _ancestors(clip, parents)}
        if ancestors & NON_PROJECT_CONTAINERS:
            continue
        slot = _session_slot_index(clip, parents)
        if slot is None:
            continue
        track = _owner_track(clip, parents)
        if track is None:
            continue
        key = f"{_track_key(track)}/scene[{slot}]"
        clips[key] = _clip_entry(clip, parents)
    return clips


def _arrangement_clips(
    root: Element, parents: dict[Element, Element]
) -> list[dict[str, Any]]:
    clips: list[dict[str, Any]] = []
    for clip in root.iter():
        if clip.tag not in {"MidiClip", "AudioClip"}:
            continue
        kind = _clip_kind(clip, parents)
        if kind not in {"arrangement", "take_lane"}:
            continue
        ancestors = {ancestor.tag for ancestor in _ancestors(clip, parents)}
        if ancestors & NON_PROJECT_CONTAINERS:
            continue
        track = _owner_track(clip, parents)
        if track is None:
            continue
        entry = _clip_entry(clip, parents)
        entry["track"] = _track_key(track)
        entry["lane"] = _lane_index(clip, parents) if kind == "take_lane" else None
        clips.append(entry)
    clips.sort(
        key=lambda item: (
            item["track"],
            item["kind"],
            item["lane"] if item["lane"] is not None else -1,
            item.get("time") or "",
            item.get("name") or "",
        )
    )
    return clips


def _tracks(root: Element) -> list[dict[str, Any]]:
    tracks: list[dict[str, Any]] = []
    for index, track in enumerate(_track_elements(root)):
        tracks.append(
            {
                "index": index,
                "type": track.tag,
                "id": track.attrib.get("Id"),
                "name": _track_name(track),
                "group_id": _child_value(track, "TrackGroupId"),
                "color": _child_value(track, "Color"),
            }
        )
    return tracks


def _scenes(root: Element) -> list[dict[str, Any]]:
    live_set = root.find("LiveSet")
    scenes_parent = live_set.find("Scenes") if live_set is not None else None
    scenes: list[dict[str, Any]] = []
    if scenes_parent is None:
        return scenes
    for index, scene in enumerate(list(scenes_parent)):
        if not isinstance(scene.tag, str):
            continue
        scenes.append(
            {
                "index": index,
                "id": scene.attrib.get("Id"),
                "name": _child_value(scene, "Name") or "",
                "color": _child_value(scene, "Color"),
                "tempo": _child_value(scene, "Tempo"),
                "is_tempo_enabled": _child_value(scene, "IsTempoEnabled"),
            }
        )
    return scenes


def _locators(root: Element) -> list[dict[str, Any]]:
    locators = []
    for locator in root.iter("Locator"):
        locators.append(
            {
                "id": locator.attrib.get("Id"),
                "time": _child_value(locator, "Time"),
                "name": _child_value(locator, "Name") or "",
            }
        )
    locators.sort(key=lambda item: (item["time"] or "", item["id"] or ""))
    return locators


def _time_signatures(
    root: Element, parents: dict[Element, Element]
) -> list[dict[str, Any]]:
    signatures = []
    for signature in root.iter("RemoteableTimeSignature"):
        # Clip-local signatures are captured by the clip entry instead.
        if any(
            ancestor.tag in {"MidiClip", "AudioClip"}
            for ancestor in _ancestors(signature, parents)
        ):
            continue
        signatures.append(
            {
                "id": signature.attrib.get("Id"),
                "numerator": _child_value(signature, "Numerator"),
                "denominator": _child_value(signature, "Denominator"),
                "time": _child_value(signature, "Time"),
            }
        )
    signatures.sort(key=lambda item: (item["time"] or "", item["id"] or ""))
    return signatures


def _automation(
    root: Element, parents: dict[Element, Element]
) -> dict[str, dict[str, Any]]:
    envelopes: dict[str, dict[str, Any]] = {}
    counters: dict[tuple[str, str], int] = {}
    for envelope in root.iter("AutomationEnvelope"):
        ancestors = {ancestor.tag for ancestor in _ancestors(envelope, parents)}
        if "GroovePool" in ancestors:
            continue
        track = _owner_track(envelope, parents)
        owner = _track_key(track) if track is not None else "global"
        target = _child_value(envelope, "EnvelopeTarget/PointeeId") or ""
        counter_key = (owner, target)
        index = counters.get(counter_key, 0)
        counters[counter_key] = index + 1
        key = f"{owner}/target[{target}][{index}]"
        events = envelope.find("Automation/Events")
        envelopes[key] = {
            "target": target,
            "events": _canonical(events, "Events"),
        }
    return envelopes


def _sample_reference_list(root: Element) -> list[dict[str, Any]]:
    references: list[dict[str, Any]] = []
    for sample in root.iter("SampleRef"):
        for file_ref in sample.iter("FileRef"):
            relative = _child_value(file_ref, "RelativePath")
            absolute = _child_value(file_ref, "Path")
            suffix = (relative or absolute or "").rsplit(".", 1)[-1].lower()
            references.append(
                {
                    "relative_path": relative,
                    "absolute_path": absolute,
                    "relative_path_type": _child_value(file_ref, "RelativePathType"),
                    "file_type": _child_value(file_ref, "Type"),
                    "is_audio": f".{suffix}" in AUDIO_EXTENSIONS if suffix else False,
                }
            )
    references.sort(key=lambda item: (item["relative_path"] or "", item["absolute_path"] or ""))
    return references


@dataclass
class ContentSnapshot:
    tempo: str | None = None
    time_signature: str | None = None
    tracks: list[dict[str, Any]] = field(default_factory=list)
    scenes: list[dict[str, Any]] = field(default_factory=list)
    time_signatures: list[dict[str, Any]] = field(default_factory=list)
    session_clips: dict[str, dict[str, Any]] = field(default_factory=dict)
    arrangement_clips: list[dict[str, Any]] = field(default_factory=list)
    locators: list[dict[str, Any]] = field(default_factory=list)
    automation: dict[str, dict[str, Any]] = field(default_factory=dict)
    devices: dict[str, dict[str, Any]] = field(default_factory=dict)
    routing: dict[str, dict[str, Any]] = field(default_factory=dict)
    sample_references: list[dict[str, Any]] = field(default_factory=list)
    midi_note_count: int = 0
    midi_clip_count: int = 0
    audio_clip_count: int = 0
    warp_marker_count: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "tempo": self.tempo,
            "time_signature": self.time_signature,
            "tracks": self.tracks,
            "scenes": self.scenes,
            "time_signatures": self.time_signatures,
            "session_clips": self.session_clips,
            "arrangement_clips": self.arrangement_clips,
            "locators": self.locators,
            "automation": self.automation,
            "devices": self.devices,
            "routing": self.routing,
            "sample_references": self.sample_references,
            "midi_note_count": self.midi_note_count,
            "midi_clip_count": self.midi_clip_count,
            "audio_clip_count": self.audio_clip_count,
            "warp_marker_count": self.warp_marker_count,
        }


def snapshot_document(document: ElementTree | Element) -> ContentSnapshot:
    """Extract musical/project content from a parsed ALS document."""
    root = document.getroot() if isinstance(document, ElementTree) else document
    parents = _parents(root)
    live_set = root.find("LiveSet")
    mixer = live_set.find("MainTrack/DeviceChain/Mixer") if live_set is not None else None
    tempo = _child_value(mixer, "Tempo/Manual")
    time_signature = _child_value(mixer, "TimeSignature/Manual")

    session = _session_clips(root, parents)
    arrangement = _arrangement_clips(root, parents)
    all_clips = list(session.values()) + arrangement

    midi_clips = [clip for clip in all_clips if "notes" in clip]
    audio_clips = [clip for clip in all_clips if "sample_references" in clip]
    warp_count = sum(
        len([entry for entry in clip.get("warp_state", []) if entry.get("tag") == "WarpMarker"])
        for clip in audio_clips
    )

    return ContentSnapshot(
        tempo=tempo,
        time_signature=time_signature,
        tracks=_tracks(root),
        scenes=_scenes(root),
        time_signatures=_time_signatures(root, parents),
        session_clips=session,
        arrangement_clips=arrangement,
        locators=_locators(root),
        automation=_automation(root, parents),
        devices=_devices(root),
        routing=_routing(root),
        sample_references=_sample_reference_list(root),
        midi_note_count=sum(len(clip.get("notes", [])) for clip in midi_clips),
        midi_clip_count=len(midi_clips),
        audio_clip_count=len(audio_clips),
        warp_marker_count=warp_count,
    )


@dataclass
class ContentDifference:
    category: str
    key: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"category": self.category, "key": self.key, "message": self.message}


@dataclass
class ContentVerification:
    source: ContentSnapshot
    converted: ContentSnapshot
    differences: list[ContentDifference] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.differences

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "source": self.source.as_dict(),
            "converted": self.converted.as_dict(),
            "differences": [difference.as_dict() for difference in self.differences],
        }


def _short(value: Any, limit: int = 400) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if len(text) <= limit:
        return text
    return text[:limit] + "..."


def _compare_scalar(
    category: str,
    name: str,
    source: Any,
    converted: Any,
    differences: list[ContentDifference],
) -> None:
    if source != converted:
        differences.append(
            ContentDifference(
                category,
                name,
                f"{name} changed from {_short(source)} to {_short(converted)}.",
            )
        )


def _first_difference(
    left: Any, right: Any, path: str = ""
) -> tuple[str, Any, Any]:
    """Return the first differing field path and its two values."""
    if type(left) is not type(right):
        return path or "value", left, right
    if isinstance(left, dict):
        for key in sorted(set(left) | set(right)):
            child_path = f"{path}.{key}" if path else key
            if key not in left:
                return child_path, None, right[key]
            if key not in right:
                return child_path, left[key], None
            if left[key] != right[key]:
                return _first_difference(left[key], right[key], child_path)
        return path or "value", left, right
    if isinstance(left, list):
        if len(left) != len(right):
            index = min(len(left), len(right))
            return f"{path}[{index}]", len(left), len(right)
        for index, (left_item, right_item) in enumerate(zip(left, right)):
            if left_item != right_item:
                return _first_difference(left_item, right_item, f"{path}[{index}]")
        return path or "value", left, right
    return path or "value", left, right


def _compare_list(
    category: str,
    name: str,
    source: list[Any],
    converted: list[Any],
    differences: list[ContentDifference],
) -> None:
    if source == converted:
        return
    if len(source) != len(converted):
        differences.append(
            ContentDifference(
                category,
                name,
                f"{name} count changed from {len(source)} to {len(converted)}.",
            )
        )
    for index, (left, right) in enumerate(zip(source, converted)):
        if left != right:
            field, old, new = _first_difference(left, right)
            differences.append(
                ContentDifference(
                    category,
                    f"{name}[{index}]",
                    f"{name}[{index}] changed at {field}: "
                    f"{_short(old)} -> {_short(new)}.",
                )
            )
            break


def _compare_mapping(
    category: str,
    name: str,
    source: dict[str, Any],
    converted: dict[str, Any],
    differences: list[ContentDifference],
) -> None:
    for key in sorted(set(source) - set(converted)):
        differences.append(
            ContentDifference(category, key, f"{name} entry {key} is missing.")
        )
    for key in sorted(set(converted) - set(source)):
        differences.append(
            ContentDifference(category, key, f"{name} entry {key} was added.")
        )
    for key in sorted(set(source) & set(converted)):
        if source[key] != converted[key]:
            field, old, new = _first_difference(source[key], converted[key])
            differences.append(
                ContentDifference(
                    category,
                    key,
                    f"{name} entry {key} changed at {field}: "
                    f"{_short(old)} -> {_short(new)}.",
                )
            )


def verify_content(
    source: ElementTree | Element, converted: ElementTree | Element
) -> ContentVerification:
    """Compare musical/project content between source and converted trees."""
    source_snapshot = snapshot_document(source)
    converted_snapshot = snapshot_document(converted)
    differences: list[ContentDifference] = []

    _compare_scalar(
        "transport", "tempo", source_snapshot.tempo, converted_snapshot.tempo, differences
    )
    _compare_scalar(
        "transport",
        "time_signature",
        source_snapshot.time_signature,
        converted_snapshot.time_signature,
        differences,
    )
    _compare_list(
        "transport",
        "time_signatures",
        source_snapshot.time_signatures,
        converted_snapshot.time_signatures,
        differences,
    )
    _compare_list(
        "tracks", "tracks", source_snapshot.tracks, converted_snapshot.tracks, differences
    )
    _compare_list(
        "scenes", "scenes", source_snapshot.scenes, converted_snapshot.scenes, differences
    )
    _compare_mapping(
        "clips",
        "session_clips",
        source_snapshot.session_clips,
        converted_snapshot.session_clips,
        differences,
    )
    _compare_list(
        "arrangement",
        "arrangement_clips",
        source_snapshot.arrangement_clips,
        converted_snapshot.arrangement_clips,
        differences,
    )
    _compare_list(
        "arrangement",
        "locators",
        source_snapshot.locators,
        converted_snapshot.locators,
        differences,
    )
    _compare_mapping(
        "automation",
        "automation",
        source_snapshot.automation,
        converted_snapshot.automation,
        differences,
    )
    _compare_mapping(
        "devices",
        "devices",
        source_snapshot.devices,
        converted_snapshot.devices,
        differences,
    )
    _compare_mapping(
        "routing",
        "routing",
        source_snapshot.routing,
        converted_snapshot.routing,
        differences,
    )
    _compare_list(
        "references",
        "sample_references",
        source_snapshot.sample_references,
        converted_snapshot.sample_references,
        differences,
    )
    _compare_scalar(
        "summary",
        "midi_note_count",
        source_snapshot.midi_note_count,
        converted_snapshot.midi_note_count,
        differences,
    )
    _compare_scalar(
        "summary",
        "midi_clip_count",
        source_snapshot.midi_clip_count,
        converted_snapshot.midi_clip_count,
        differences,
    )
    _compare_scalar(
        "summary",
        "audio_clip_count",
        source_snapshot.audio_clip_count,
        converted_snapshot.audio_clip_count,
        differences,
    )
    _compare_scalar(
        "summary",
        "warp_marker_count",
        source_snapshot.warp_marker_count,
        converted_snapshot.warp_marker_count,
        differences,
    )

    return ContentVerification(
        source=source_snapshot,
        converted=converted_snapshot,
        differences=differences,
    )


def format_content_verification(
    verification: ContentVerification,
    *,
    source_label: str | None = None,
    converted_label: str | None = None,
) -> str:
    status = "PASS" if verification.ok else "FAIL"
    source = verification.source
    converted = verification.converted
    lines = [
        "# LiveBridge content verification",
        "",
        f"- Result: **{status}**",
    ]
    if source_label:
        lines.append(f"- Source: `{source_label}`")
    if converted_label:
        lines.append(f"- Converted: `{converted_label}`")
    lines += [
        "",
        "## Preserved content",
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
        "## Transport",
        "",
        f"- Tempo: `{source.tempo}` -> `{converted.tempo}`",
        f"- Time signature id: `{source.time_signature}` -> "
        f"`{converted.time_signature}`",
    ]
    if source.time_signatures:
        lines.append("")
        lines.append("Time signatures:")
        for signature in source.time_signatures:
            lines.append(
                f"- Id={signature['id']}: {signature['numerator']}/"
                f"{signature['denominator']} at {signature['time']}"
            )

    lines += ["", "## Differences", ""]
    if verification.ok:
        lines.append(
            "No semantic content differences detected. This verifies data "
            "preservation, not Ableton compatibility."
        )
    else:
        for difference in verification.differences:
            lines.append(
                f"- **{difference.category}** `{difference.key}`: "
                f"{difference.message}"
            )
    lines.append("")
    return "\n".join(lines)

"""Read-only structural inspection of ALS projects.

The inspector only reports facts that can be extracted from the XML.  It does
not guess at plugin internals and never opens audio files; for external file
references it performs a read-only ``Path.exists`` check to flag missing
samples.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable
from xml.etree.ElementTree import Element

from .als_reader import AlsDocument
from .version import LiveVersion

TRACK_TAGS = {
    "AudioTrack",
    "MidiTrack",
    "GroupTrack",
    "ReturnTrack",
    "MainTrack",
    "PreHearTrack",
}

PLUGIN_DEVICE_TAGS = {
    "PluginDevice",
    "VstPluginDevice",
    "Vst3PluginDevice",
    "AuPluginDevice",
    "AUsPluginDevice",
}

MAX_DEVICE_TAGS = {
    "MxDeviceAudioEffect",
    "MxDeviceInstrument",
    "MxDeviceMidiEffect",
}

AUDIO_EXTENSIONS = {
    ".wav",
    ".aif",
    ".aiff",
    ".mp3",
    ".flac",
    ".m4a",
    ".ogg",
    ".rex",
    ".rx2",
    ".sd2",
}

# Tags whose values are known to be generated per save and therefore not
# meaningful for a structural comparison.  They are still preserved in the
# project; the comparator only de-emphasises them.
VOLATILE_TAGS = {
    "LomId",
    "LomIdView",
    "NextPointeeId",
    "ViewData",
    "SessionScrollPos",
    "SelectedBreakpointValue",
    "TimeSelection",
    "SequencerNavigator",
    "VideoWindowRect",
    "OverwriteProtectionNumber",
    "PreferredContentViewMode",
    # Observed to change after a pure Live 12 open/save without content edits.
    "AutomationMode",
    "CurrentTime",
    "IsContentSelectedInDocument",
    "NoteEditorFoldOutScroll",
    "NoteEditorFoldOutZoom",
    "SelectedDevice",
    "SelectedEnvelope",
    "LastSelectedClipEnvelopeIndex",
    "LastSelectedTimeableIndex",
    "HighlightedTrackIndex",
    "SavedPlayingSlot",
    "SavedPlayingOffset",
}

VOLATILE_PATH_PARTS = {
    "ViewState",
    "ViewStates",
    "TracksListWrapper",
    "VisibleTracksListWrapper",
    "ReturnTracksListWrapper",
    "ScenesListWrapper",
    "CuePointsListWrapper",
    "SequencerNavigator",
}


def _value(element: Element | None) -> str | None:
    if element is None:
        return None
    return element.attrib.get("Value")


def _child_value(element: Element, name: str) -> str | None:
    return _value(element.find(name))


def _parent_map(root: Element) -> dict[Element, Element]:
    return {child: parent for parent in root.iter() for child in parent}


def _ancestor_path(element: Element, parents: dict[Element, Element]) -> list[Element]:
    chain: list[Element] = []
    current = parents.get(element)
    while current is not None:
        chain.append(current)
        current = parents.get(current)
    return chain


def _owning_track(
    element: Element, parents: dict[Element, Element]
) -> Element | None:
    for ancestor in _ancestor_path(element, parents):
        if ancestor.tag in TRACK_TAGS:
            return ancestor
    return None


def _track_name(track: Element) -> str:
    name = track.find("Name")
    if name is not None:
        for key in ("EffectiveName", "UserName", "MemorizedFirstClipName"):
            value = _child_value(name, key)
            if value:
                return value
    return ""


def _device_name(device: Element) -> str:
    user_name = _child_value(device, "UserName")
    if user_name:
        return user_name
    device_id = device.find("DeviceId")
    if device_id is not None and device_id.attrib.get("Name"):
        return device_id.attrib["Name"]
    branch = _child_value(device, "BranchDeviceId")
    if branch:
        return branch
    return device.tag


def _is_plugin(device: Element) -> bool:
    return device.tag in PLUGIN_DEVICE_TAGS or any(
        "Plugin" in child.tag for child in device
    )


def _is_max(device: Element) -> bool:
    return device.tag in MAX_DEVICE_TAGS


def _clip_kind(clip: Element, parents: dict[Element, Element]) -> str:
    path = [ancestor.tag for ancestor in _ancestor_path(clip, parents)]
    if "GroovePool" in path:
        return "groove_pool"
    if "TakeLanes" in path:
        return "take_lane"
    if "ArrangementClipsListWrapper" in path:
        return "arrangement"
    return "session"


def _float_attr(element: Element, name: str) -> float | None:
    raw = element.attrib.get(name)
    if raw is None:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _clip_summary(clip: Element, parents: dict[Element, Element]) -> dict[str, Any]:
    notes = list(clip.iter("MidiNoteEvent"))
    pitches: list[int] = []
    velocities: list[int] = []
    for note in notes:
        try:
            velocities.append(int(note.attrib.get("Velocity", "0")))
        except ValueError:
            pass
    # The pitch is encoded by the enclosing KeyTrack's MidiKey value.
    for key_track in clip.iter("KeyTrack"):
        key = key_track.find("MidiKey")
        if key is not None:
            try:
                pitches.append(int(key.attrib.get("Value", "0")))
            except ValueError:
                pass

    loop = clip.find("Loop")
    summary: dict[str, Any] = {
        "kind": _clip_kind(clip, parents),
        "id": clip.attrib.get("Id"),
        "time": _float_attr(clip, "Time"),
        "name": _child_value(clip, "Name") or "",
        "current_start": _child_value(clip, "CurrentStart"),
        "current_end": _child_value(clip, "CurrentEnd"),
        "note_count": len(notes),
        "note_id_count": len({n.attrib.get("NoteId") for n in notes}),
        "pitch_min": min(pitches) if pitches else None,
        "pitch_max": max(pitches) if pitches else None,
        "velocity_min": min(velocities) if velocities else None,
        "velocity_max": max(velocities) if velocities else None,
    }
    if loop is not None:
        summary["loop_start"] = _child_value(loop, "LoopStart")
        summary["loop_end"] = _child_value(loop, "LoopEnd")
        summary["loop_on"] = _child_value(loop, "LoopOn")
    return summary


def _collect_file_references(root: Element) -> list[dict[str, Any]]:
    references: list[dict[str, Any]] = []
    for file_ref in root.iter("FileRef"):
        relative = _child_value(file_ref, "RelativePath")
        absolute = _child_value(file_ref, "Path")
        if not relative and not absolute:
            continue
        suffix = Path(relative or absolute or "").suffix.lower()
        references.append(
            {
                "relative_path": relative,
                "absolute_path": absolute,
                "relative_path_type": _child_value(file_ref, "RelativePathType"),
                "file_type": _child_value(file_ref, "Type"),
                "suffix": suffix,
                "is_sample": suffix in AUDIO_EXTENSIONS,
            }
        )
    return references


def _check_reference(reference: dict[str, Any], project_dir: Path) -> dict[str, Any]:
    result = dict(reference)
    absolute = reference.get("absolute_path")
    relative = reference.get("relative_path")
    absolute_exists = bool(absolute) and Path(absolute).exists()
    relative_candidate = (
        (project_dir / relative).resolve() if relative and not Path(relative).is_absolute() else None
    )
    relative_exists = bool(relative_candidate) and relative_candidate.exists()
    result["absolute_exists"] = absolute_exists
    result["relative_exists"] = relative_exists
    result["missing"] = not (absolute_exists or relative_exists)
    return result


def _collect_devices(
    root: Element, parents: dict[Element, Element]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    devices: list[dict[str, Any]] = []
    plugins: list[dict[str, Any]] = []
    for container in root.iter("Devices"):
        owner = _owning_track(container, parents)
        for device in list(container):
            if not isinstance(device.tag, str):
                continue
            entry = {
                "tag": device.tag,
                "id": device.attrib.get("Id"),
                "name": _device_name(device),
                "track": _track_name(owner) if owner is not None else "",
                "track_type": owner.tag if owner is not None else "",
                "kind": (
                    "plugin"
                    if _is_plugin(device)
                    else "max_for_live"
                    if _is_max(device)
                    else "native"
                ),
                "child_tags": [child.tag for child in list(device)[:20]],
            }
            devices.append(entry)
            if entry["kind"] != "native":
                state_characters = 0
                state_elements = 0
                for element in device.iter():
                    if "State" in element.tag or "Preset" in element.tag:
                        state_elements += 1
                        state_characters += sum(len(v) for v in element.attrib.values())
                        state_characters += len((element.text or "").strip())
                plugins.append(
                    {
                        **entry,
                        "opaque_state_elements": state_elements,
                        "opaque_state_characters": state_characters,
                    }
                )
    return devices, plugins


# Ids that Ableton uses as global automation/modulation targets.  Other Id
# attributes are scoped (for example every track has ClipSlot ids 0..n), so
# they must not be reported as duplicate identifiers.
GLOBAL_ID_TAGS = {"AutomationTarget", "ModulationTarget", "Pointee"}


def _collect_identifiers(root: Element) -> dict[str, Any]:
    ids: list[str] = []
    global_owners: dict[str, list[str]] = defaultdict(list)
    for element in root.iter():
        value = element.attrib.get("Id")
        if value is None:
            continue
        ids.append(value)
        if element.tag in GLOBAL_ID_TAGS:
            global_owners[value].append(element.tag)

    pointee_ids = [
        element.attrib.get("Value")
        for element in root.iter("PointeeId")
        if element.attrib.get("Value") is not None
    ]
    defined = set(global_owners)
    unresolved = sorted({value for value in pointee_ids if value not in defined})
    duplicates = {
        value: tags for value, tags in global_owners.items() if len(tags) > 1
    }
    next_pointee = _child_value(root.find("LiveSet"), "NextPointeeId")
    return {
        "id_attribute_count": len(ids),
        "unique_id_count": len(set(ids)),
        "global_id_count": len(defined),
        "duplicate_global_ids": duplicates,
        "pointee_reference_count": len(pointee_ids),
        "unresolved_pointee_ids": unresolved,
        "next_pointee_id": next_pointee,
    }


def inspect_document(document: AlsDocument) -> dict[str, Any]:
    """Return a JSON-serialisable structural summary of an ALS document."""
    root = document.root
    live_set = document.live_set
    parents = _parent_map(root)
    project_dir = document.path.parent

    tracks_parent = live_set.find("Tracks")
    tracks: list[dict[str, Any]] = []
    if tracks_parent is not None:
        for index, track in enumerate(list(tracks_parent)):
            if not isinstance(track.tag, str):
                continue
            group_id = _child_value(track, "TrackGroupId")
            tracks.append(
                {
                    "index": index,
                    "type": track.tag,
                    "id": track.attrib.get("Id"),
                    "name": _track_name(track),
                    "group_id": group_id,
                    "preferred_content_view_mode": _child_value(
                        track, "PreferredContentViewMode"
                    ),
                    "device_count": sum(
                        1
                        for container in track.iter("Devices")
                        for device in list(container)
                    ),
                    "clip_count": sum(
                        1
                        for clip in track.iter()
                        if clip.tag in {"MidiClip", "AudioClip"}
                        and _clip_kind(clip, parents) in {"session", "arrangement"}
                    ),
                }
            )

    midi_clips: list[dict[str, Any]] = []
    audio_clips: list[dict[str, Any]] = []
    for clip in root.iter():
        if clip.tag == "MidiClip":
            summary = _clip_summary(clip, parents)
            if summary["kind"] != "groove_pool":
                midi_clips.append(summary)
        elif clip.tag == "AudioClip":
            summary = _clip_summary(clip, parents)
            if summary["kind"] != "groove_pool":
                audio_clips.append(summary)

    devices, plugins = _collect_devices(root, parents)
    references = [
        _check_reference(reference, project_dir)
        for reference in _collect_file_references(root)
    ]
    samples = [ref for ref in references if ref["is_sample"]]
    other_refs = [ref for ref in references if not ref["is_sample"]]

    envelope_targets = [
        element.attrib.get("Value")
        for element in root.iter("PointeeId")
        if element.attrib.get("Value") is not None
    ]
    automation_envelopes = [
        element
        for element in root.iter("AutomationEnvelope")
        if "GroovePool" not in [a.tag for a in _ancestor_path(element, parents)]
    ]

    mixer = live_set.find("./MainTrack/DeviceChain/Mixer")
    tempo = _child_value(mixer, "Tempo/Manual") if mixer is not None else None
    time_signature_id = (
        _child_value(mixer, "TimeSignature/Manual") if mixer is not None else None
    )
    time_signatures: list[dict[str, Any]] = []
    for signature in root.iter("RemoteableTimeSignature"):
        time_signatures.append(
            {
                "id": signature.attrib.get("Id"),
                "numerator": _child_value(signature, "Numerator"),
                "denominator": _child_value(signature, "Denominator"),
            }
        )

    scenes = list(live_set.iter("Scene"))
    clip_slots = list(live_set.iter("ClipSlot"))
    filled_slots = 0
    for slot in clip_slots:
        inner = slot.find("ClipSlot")
        if inner is None:
            continue
        value = inner.find("Value")
        if value is not None and len(value) > 0:
            filled_slots += 1
    arrangement_clips = [
        clip
        for clip in root.iter()
        if clip.tag in {"MidiClip", "AudioClip"}
        and _clip_kind(clip, parents) == "arrangement"
    ]
    locators = list(root.iter("Locator"))

    tag_counts = Counter(
        element.tag for element in root.iter() if isinstance(element.tag, str)
    )

    return {
        "file": {
            "path": str(document.path),
            "compressed_size": document.source_size,
            "decompressed_size": len(document.xml_bytes),
            "sha256_xml": document.sha256,
            "sha256_compressed": document.compressed_sha256,
        },
        "version": document.version.as_dict(),
        "root_attributes": dict(root.attrib),
        "tracks": {
            "total": len(tracks),
            "counts_by_type": dict(Counter(track["type"] for track in tracks)),
            "items": tracks,
        },
        "clips": {
            "midi_count": len(midi_clips),
            "audio_count": len(audio_clips),
            "midi_note_count": sum(clip["note_count"] for clip in midi_clips),
            "midi": midi_clips,
            "audio": audio_clips,
        },
        "devices": {
            "total": len(devices),
            "counts_by_kind": dict(Counter(device["kind"] for device in devices)),
            "counts_by_tag": dict(Counter(device["tag"] for device in devices)),
            "items": devices,
        },
        "plugins": {
            "count": len(plugins),
            "items": plugins,
        },
        "automation": {
            "envelope_count": len(automation_envelopes),
            "envelope_target_count": len(envelope_targets),
            "automation_lane_count": len(list(root.iter("AutomationLane"))),
        },
        "arrangement": {
            "clip_count": len(arrangement_clips),
            "locator_count": len(locators),
        },
        "session": {
            "scene_count": len(scenes),
            "clip_slot_count": len(clip_slots),
            "filled_clip_slot_count": filled_slots,
        },
        "transport": {
            "tempo": tempo,
            "time_signature_id": time_signature_id,
            "time_signatures": time_signatures,
        },
        "references": {
            "sample_count": len(samples),
            "other_file_count": len(other_refs),
            "missing_sample_count": sum(1 for ref in samples if ref["missing"]),
            "samples": samples,
            "other_files": other_refs,
        },
        "identifiers": _collect_identifiers(root),
        "xml": {
            "element_count": sum(tag_counts.values()),
            "distinct_element_count": len(tag_counts),
            "top_elements": dict(tag_counts.most_common(25)),
        },
        "warnings": list(document.warnings),
    }


def _format_track(track: dict[str, Any]) -> str:
    name = track["name"] or "(unnamed)"
    group = f", group={track['group_id']}" if track["group_id"] not in (None, "-1") else ""
    return (
        f"- #{track['index']} {track['type']} \"{name}\" "
        f"(Id={track['id']}, devices={track['device_count']}, "
        f"clips={track['clip_count']}{group})"
    )


def format_inspection(summary: dict[str, Any]) -> str:
    """Render an inspection summary as human-readable Markdown."""
    version = summary["version"]
    file_info = summary["file"]
    lines = [
        "# LiveBridge inspection",
        "",
        f"- File: `{file_info['path']}`",
        f"- SHA-256 (XML): `{file_info['sha256_xml']}`",
        f"- Compressed / decompressed: {file_info['compressed_size']} / "
        f"{file_info['decompressed_size']} bytes",
        f"- Creator: `{version['creator']}`",
        f"- MinorVersion: `{version['minor_version']}`",
        f"- SchemaChangeCount: `{version['schema_change_count']}`",
        f"- Revision: `{version['revision']}`",
        f"- Detected family: {version['family']} (Beta: {version['is_beta']})",
        "",
        "## Root attributes",
        "",
    ]
    for key, value in summary["root_attributes"].items():
        lines.append(f"- `{key}` = `{value}`")
    lines += ["", "## Tracks", ""]
    lines.append(
        f"Total: {summary['tracks']['total']} "
        f"({summary['tracks']['counts_by_type']})"
    )
    lines += [_format_track(track) for track in summary["tracks"]["items"]]

    clips = summary["clips"]
    lines += [
        "",
        "## Clips",
        "",
        f"- MIDI clips: {clips['midi_count']}",
        f"- MIDI notes: {clips['midi_note_count']}",
        f"- Audio clips: {clips['audio_count']}",
    ]
    for clip in clips["midi"] + clips["audio"]:
        name = clip["name"] or "(unnamed)"
        lines.append(
            f"  - {clip['kind']} \"{name}\" at {clip.get('time')} "
            f"notes={clip['note_count']} pitch={clip['pitch_min']}..{clip['pitch_max']}"
        )

    devices = summary["devices"]
    lines += [
        "",
        "## Devices",
        "",
        f"Total: {devices['total']} ({devices['counts_by_kind']})",
    ]
    for device in devices["items"]:
        lines.append(
            f"- {device['tag']} \"{device['name']}\" on {device['track_type']} "
            f"\"{device['track']}\" ({device['kind']})"
        )

    plugins = summary["plugins"]
    lines += ["", "## Plugin references", ""]
    if not plugins["count"]:
        lines.append("None detected.")
    for plugin in plugins["items"]:
        lines.append(
            f"- {plugin['tag']} \"{plugin['name']}\" "
            f"(opaque state: {plugin['opaque_state_elements']} elements, "
            f"{plugin['opaque_state_characters']} characters)"
        )

    automation = summary["automation"]
    lines += [
        "",
        "## Automation",
        "",
        f"- Envelopes: {automation['envelope_count']}",
        f"- Envelope targets: {automation['envelope_target_count']}",
        f"- Automation lanes: {automation['automation_lane_count']}",
        "",
        "## Arrangement / Session",
        "",
        f"- Arrangement clips: {summary['arrangement']['clip_count']}",
        f"- Locators: {summary['arrangement']['locator_count']}",
        f"- Scenes: {summary['session']['scene_count']}",
        f"- Clip slots: {summary['session']['clip_slot_count']} "
        f"(filled: {summary['session']['filled_clip_slot_count']})",
        "",
        "## Transport",
        "",
        f"- Tempo: {summary['transport']['tempo']}",
        f"- Time signature id: {summary['transport']['time_signature_id']}",
    ]
    for signature in summary["transport"]["time_signatures"]:
        lines.append(
            f"  - Id={signature['id']}: "
            f"{signature['numerator']}/{signature['denominator']}"
        )

    references = summary["references"]
    lines += [
        "",
        "## External references",
        "",
        f"- Audio samples: {references['sample_count']} "
        f"(missing: {references['missing_sample_count']})",
        f"- Other files: {references['other_file_count']}",
    ]
    for reference in references["samples"]:
        status = "MISSING" if reference["missing"] else "ok"
        lines.append(
            f"- [{status}] `{reference['absolute_path']}` "
            f"(relative: `{reference['relative_path']}`)"
        )

    identifiers = summary["identifiers"]
    lines += [
        "",
        "## Identifiers",
        "",
        f"- Id attributes: {identifiers['id_attribute_count']}",
        f"- Unique ids: {identifiers['unique_id_count']}",
        f"- Global target ids: {identifiers['global_id_count']}",
        f"- Duplicate global ids: {len(identifiers['duplicate_global_ids'])}",
        f"- Pointee references: {identifiers['pointee_reference_count']}",
        f"- Unresolved pointees: {len(identifiers['unresolved_pointee_ids'])}",
        f"- NextPointeeId: {identifiers['next_pointee_id']}",
        "",
        "## XML",
        "",
        f"- Elements: {summary['xml']['element_count']}",
        f"- Distinct tags: {summary['xml']['distinct_element_count']}",
    ]
    if summary.get("warnings"):
        lines += ["", "## Warnings", ""]
        lines += [f"- {warning}" for warning in summary["warnings"]]
    return "\n".join(lines) + "\n"


def iter_elements(root: Element) -> Iterable[Element]:
    """Yield elements while skipping comment/PI nodes."""
    for element in root.iter():
        if isinstance(element.tag, str):
            yield element


def version_family(version: LiveVersion) -> int | None:
    return version.family

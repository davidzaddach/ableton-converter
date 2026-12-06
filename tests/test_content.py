from __future__ import annotations

import copy
from pathlib import Path

import pytest

from livebridge.als_reader import read_als
from livebridge.cli import main
from livebridge.content import (
    format_content_verification,
    snapshot_document,
    verify_content,
)
from livebridge.converter import ConversionOptions, convert_file

from .conftest import fixture

PAIRS = [
    ("live13/01-empty.als", "live12/01-empty.als"),
    ("live13/02-midi.als", "live12/02-midi.als"),
    ("live13/07-arrangement.als", "live12/07-arrangement.als"),
]


def test_snapshot_extracts_midi_content() -> None:
    snapshot = snapshot_document(read_als(fixture("live13/02-midi.als")).tree)
    assert snapshot.tempo == "120"
    assert snapshot.time_signature == "201"
    assert len(snapshot.tracks) == 3
    assert len(snapshot.scenes) == 8
    assert snapshot.midi_clip_count == 1
    assert snapshot.midi_note_count == 4
    assert snapshot.audio_clip_count == 0
    assert snapshot.warp_marker_count == 0
    assert len(snapshot.automation) == 2
    assert snapshot.sample_references == []

    clip = snapshot.session_clips["MidiTrack:12/scene[0]"]
    assert clip["name"] == ""
    assert clip["current_start"] == "0"
    assert clip["current_end"] == "4"
    assert clip["loop"]["children"][0]["attributes"]["Value"] == "0"
    notes = clip["notes"]
    assert [note["time"] for note in notes] == ["0", "1", "2", "3"]
    assert [note["key"] for note in notes] == ["60", "64", "67", "72"]
    assert [note["velocity"] for note in notes] == ["100", "90", "110", "100"]
    assert [note["duration"] for note in notes] == ["0.75", "0.75", "0.75", "0.75"]


def test_snapshot_extracts_devices_and_routing() -> None:
    snapshot = snapshot_document(read_als(fixture("live13/02-midi.als")).tree)
    assert len(snapshot.devices) == 3
    assert {device["kind"] for device in snapshot.devices.values()} == {"native"}
    assert {device["tag"] for device in snapshot.devices.values()} == {
        "Drift",
        "Reverb",
        "Delay",
    }
    assert set(snapshot.routing) == {"MidiTrack:12", "ReturnTrack:2", "ReturnTrack:3"}
    assert (
        snapshot.routing["MidiTrack:12"]["state"]["DeviceChain/AudioOutputRouting"][
            "children"
        ][0]["attributes"]["Value"]
        == "AudioOut/Main"
    )


def test_detects_device_state_change() -> None:
    document = read_als(fixture("live13/02-midi.als"))
    converted = copy.deepcopy(document.tree)
    device = next(converted.getroot().iter("Drift"))
    parameter = next(device.iter("Manual"))
    parameter.set("Value", "0.123")

    verification = verify_content(document.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "devices"
        and "state_sha256" in difference.message
        for difference in verification.differences
    )


def test_detects_routing_change() -> None:
    document = read_als(fixture("live13/02-midi.als"))
    converted = copy.deepcopy(document.tree)
    routing = converted.getroot().find(
        ".//Tracks/MidiTrack/DeviceChain/AudioOutputRouting/Target"
    )
    assert routing is not None
    routing.set("Value", "AudioOut/Other")

    verification = verify_content(document.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "routing"
        and "AudioOutputRouting" in difference.message
        for difference in verification.differences
    )


def test_snapshot_extracts_empty_project() -> None:
    snapshot = snapshot_document(read_als(fixture("live13/01-empty.als")).tree)
    assert snapshot.tempo == "120"
    assert snapshot.midi_clip_count == 0
    assert snapshot.midi_note_count == 0
    assert snapshot.audio_clip_count == 0
    assert snapshot.session_clips == {}
    assert snapshot.arrangement_clips == []
    assert snapshot.locators == []
    assert len(snapshot.automation) == 2


@pytest.mark.parametrize("source_name,target_name", PAIRS)
def test_source_and_target_fixtures_have_equal_content(
    source_name: str, target_name: str
) -> None:
    source = read_als(fixture(source_name))
    target = read_als(fixture(target_name))
    verification = verify_content(source.tree, target.tree)
    assert verification.ok, [
        difference.as_dict() for difference in verification.differences
    ]


@pytest.mark.parametrize("source_name,target_name", PAIRS)
def test_conversion_preserves_content(
    source_name: str, target_name: str, tmp_path: Path
) -> None:
    result = convert_file(
        fixture(source_name),
        ConversionOptions(
            target_template=fixture(target_name),
            output=tmp_path / "converted.als",
        ),
    )
    assert result.ok
    assert result.content.ok
    assert result.content.source.as_dict() == result.content.converted.as_dict()
    assert any(
        check.name == "content_preservation" and check.ok
        for check in result.validation.checks
    )


def test_detects_note_velocity_change() -> None:
    document = read_als(fixture("live13/02-midi.als"))
    converted = copy.deepcopy(document.tree)
    note = next(converted.getroot().iter("MidiNoteEvent"))
    note.set("Velocity", "1")

    verification = verify_content(document.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "clips" and "notes[0].velocity" in difference.message
        for difference in verification.differences
    )


def test_detects_tempo_change() -> None:
    document = read_als(fixture("live13/02-midi.als"))
    converted = copy.deepcopy(document.tree)
    tempo = converted.getroot().find(
        "LiveSet/MainTrack/DeviceChain/Mixer/Tempo/Manual"
    )
    assert tempo is not None
    tempo.set("Value", "121")

    verification = verify_content(document.tree, converted)
    assert not verification.ok
    assert any(difference.key == "tempo" for difference in verification.differences)


def test_detects_clip_position_change() -> None:
    document = read_als(fixture("live13/02-midi.als"))
    converted = copy.deepcopy(document.tree)
    clip = next(converted.getroot().iter("MidiClip"))
    current_end = clip.find("CurrentEnd")
    assert current_end is not None
    current_end.set("Value", "8")

    verification = verify_content(document.tree, converted)
    assert not verification.ok
    assert any(
        difference.category == "clips" and "current_end" in difference.message
        for difference in verification.differences
    )


def test_missing_clip_is_reported() -> None:
    document = read_als(fixture("live13/02-midi.als"))
    converted = copy.deepcopy(document.tree)
    slot_value = converted.getroot().find(
        ".//Tracks/MidiTrack/DeviceChain/MainSequencer/ClipSlotList/"
        "ClipSlot/ClipSlot/Value"
    )
    assert slot_value is not None
    slot_value.clear()

    verification = verify_content(document.tree, converted)
    assert not verification.ok
    assert any(
        difference.key == "MidiTrack:12/scene[0]"
        for difference in verification.differences
    )


def test_snapshot_counts_arrangement_and_take_lane_clips() -> None:
    snapshot = snapshot_document(
        read_als(fixture("live13/07-arrangement.als")).tree
    )
    # Three session audio clips, three arrangement audio clips and one
    # take-lane audio clip.  Arrangement clips live in the track's
    # ArrangerAutomation container, not in a populated
    # ArrangementClipsListWrapper.
    assert snapshot.audio_clip_count == 7
    assert snapshot.midi_clip_count == 4
    assert snapshot.midi_note_count == 32
    assert len(snapshot.session_clips) == 5
    assert len(snapshot.arrangement_clips) == 6
    assert sorted(clip["kind"] for clip in snapshot.arrangement_clips) == [
        "arrangement",
        "arrangement",
        "arrangement",
        "arrangement",
        "arrangement",
        "take_lane",
    ]


def test_detects_removed_arrangement_clip() -> None:
    document = read_als(fixture("live13/07-arrangement.als"))
    converted = copy.deepcopy(document.tree)

    track = next(
        track
        for track in converted.getroot().iter("AudioTrack")
        if track.find("Name/EffectiveName") is not None
        and track.find("Name/EffectiveName").attrib.get("Value")
        == "Audio - stereo warp"
    )
    events = track.find(
        "DeviceChain/MainSequencer/Sample/ArrangerAutomation/Events"
    )
    assert events is not None
    clip = next(
        child
        for child in events
        if child.find("Name") is not None
        and child.find("Name").attrib.get("Value") == "texture-6s-stereo"
    )
    events.remove(clip)

    verification = verify_content(document.tree, converted)
    assert not verification.ok
    assert any(
        "arrangement_clips count changed from 6 to 5" in difference.message
        for difference in verification.differences
    )


def test_formatting_is_human_readable() -> None:
    document = read_als(fixture("live13/02-midi.als"))
    verification = verify_content(document.tree, document.tree)
    text = format_content_verification(verification)
    assert "Result: **PASS**" in text
    assert "MIDI notes | 4 | 4" in text


def test_verify_cli(capsys) -> None:
    code = main(
        [
            "verify",
            str(fixture("live13/02-midi.als")),
            str(fixture("live12/02-midi.als")),
        ]
    )
    assert code == 0
    output = capsys.readouterr().out
    assert "# LiveBridge content verification" in output
    assert "Result: **PASS**" in output

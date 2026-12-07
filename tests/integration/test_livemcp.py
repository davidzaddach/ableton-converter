"""Optional end-to-end checks against Ableton Live 12 through LiveMCP."""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

import pytest

from livebridge.als_reader import read_als, sha256_file
from livebridge.converter import ConversionOptions, convert_file

from ..conftest import FIXTURES, fixture
from .capabilities import probe_capabilities
from .compare import compare_snapshots
from .live_app import (
    LiveAppError,
    LiveUnavailable,
    app_installed,
    open_project,
    quit_live,
)
from .mcp_client import LiveMCPClient, LiveMCPError, LiveMCPUnavailable
from .reporting import write_capabilities_report, write_project_report
from .snapshot import build_snapshot

pytestmark = pytest.mark.mcp_integration

PROJECTS = (
    "01-empty",
    "02-midi",
    "03-audio",
    "04-devices",
    "05-plugins",
    "06-automation",
    "07-arrangement",
)

MANUAL_CHECKS: dict[str, list[str]] = {
    "01-empty": [
        "Confirm the re-saved set still opens without repair or upgrade prompts.",
        "Save a copy under a new name, reopen it and compare it visually.",
    ],
    "02-midi": [
        "Listen to the MIDI clip in both session and arrangement view.",
        "Inspect the automation lanes visually.",
        "Save a copy under a new name, reopen it and compare it visually.",
    ],
    "03-audio": [
        "Listen to all audio clips and confirm sample relinking.",
        "Inspect warp markers, warp mode, clip gain and fades visually.",
        "Save a copy under a new name, reopen it and compare it visually.",
    ],
    "04-devices": [
        "Inspect Drum/Instrument racks, macros 1–16, chain selection and sidechain.",
        "Listen to all MIDI clips.",
        "Save a copy under a new name, reopen it and compare it visually.",
    ],
    "05-plugins": [
        "Confirm Massive X, UADx Brigade Chorus and Little AlterBoy load with the expected preset state.",
        "Inspect the `SamplesToAutoWarp` parameters and the Max device state.",
        "Listen to all clips.",
        "Save a copy under a new name, reopen it and compare it visually.",
    ],
    "06-automation": [
        "Inspect all seven automation envelopes and their target parameters.",
        "Confirm the Little AlterBoy preset state.",
        "Listen to all clips.",
        "Save a copy under a new name, reopen it and compare it visually.",
    ],
    "07-arrangement": [
        "Listen to session and arrangement playback, including the take-lane comp result.",
        "Inspect locators, group fan-out, automation and routing visually.",
        "Confirm warp markers on both audio tracks.",
        "Save a copy under a new name, reopen it and compare it visually.",
    ],
}


def _project_track_names(path: Path) -> list[str]:
    root = read_als(path).tree.getroot()
    tracks = next(root.iter("Tracks"))
    names: list[str] = []
    for track in tracks:
        if track.tag == "ReturnTrack":
            continue
        name = track.find("Name/EffectiveName")
        if name is not None:
            names.append(str(name.get("Value", "")))
    return names


def _prepare_workdir(tmp_path: Path, project: str) -> tuple[Path, Path, Any]:
    source = fixture(f"live13/{project}.als")
    template = fixture(f"live12/{project}.als")
    before = sha256_file(source)

    work = tmp_path / "work"
    live_dir = work / "live"
    live_dir.mkdir(parents=True)
    if (FIXTURES / "Samples").exists():
        (work / "Samples").symlink_to(FIXTURES / "Samples", target_is_directory=True)

    reference = live_dir / f"{project}-reference.als"
    shutil.copy2(template, reference)
    converted = live_dir / f"{project}-converted.als"
    result = convert_file(
        source,
        ConversionOptions(target_template=template, output=converted),
    )
    assert result.ok, result.validation.as_dict()
    assert result.content.ok, result.content.as_dict()
    assert converted.exists()
    assert sha256_file(source) == before
    return reference, converted, result


def _probe_playback(client: LiveMCPClient) -> tuple[bool, str]:
    try:
        mixer = client.call("get_master_mixer_state")
        original_volume = mixer.get("volume")
        if original_volume is not None:
            client.call("set_master_volume", volume=0.0)
        client.call("start_playback")
        time.sleep(0.4)
        playing = bool(client.call("get_session_info").get("is_playing"))
        client.call("stop_playback")
        time.sleep(0.2)
        stopped = not bool(client.call("get_session_info").get("is_playing"))
        if original_volume is not None:
            client.call("set_master_volume", volume=original_volume)
        return (
            playing and stopped,
            "LiveMCP observed transport start and stop; master output was muted "
            "during the probe, so audio content is not verified.",
        )
    except LiveMCPError as exc:
        return False, f"transport probe failed: {exc}"


@pytest.mark.skipif(not app_installed(), reason="Ableton Live 12 Suite is not installed")
def test_livemcp_capabilities(tmp_path: Path) -> None:
    reference = fixture("live12/07-arrangement.als")
    work = tmp_path / "capabilities"
    work.mkdir()
    copied = work / "07-reference.als"
    shutil.copy2(reference, copied)
    client: LiveMCPClient | None = None
    try:
        client = open_project(
            copied,
            expected_track_names=_project_track_names(reference),
        )
        rows, version, notes = probe_capabilities(client)
    except LiveAppError as exc:
        pytest.skip(str(exc))
    finally:
        quit_live()

    assert any(row["feature"] == "Tracks and track types" for row in rows)
    write_capabilities_report(rows, version=version, notes=notes)
    by_feature = {row["feature"]: row["status"] for row in rows}
    assert by_feature["Tracks and track types"] == "SUPPORTED"
    assert by_feature["Arrangement clips"] == "SUPPORTED"
    assert by_feature["Take lanes"] == "SUPPORTED"
    assert by_feature["Save project / Save As"] in {"SUPPORTED", "NOT SUPPORTED"}
    assert by_feature["Audio export (WAV)"] in {"SUPPORTED", "NOT SUPPORTED"}


@pytest.mark.skipif(not app_installed(), reason="Ableton Live 12 Suite is not installed")
@pytest.mark.parametrize("project", PROJECTS)
def test_converted_project_matches_reference_in_live(
    project: str, tmp_path: Path
) -> None:
    reference, converted, conversion = _prepare_workdir(tmp_path, project)
    expected_names = _project_track_names(reference)

    reference_snapshot: dict[str, Any] | None = None
    converted_snapshot: dict[str, Any] | None = None
    playback_ok = False
    playback_detail = "not attempted"
    client: LiveMCPClient | None = None
    try:
        try:
            client = open_project(reference, expected_track_names=expected_names)
        except LiveUnavailable as exc:
            pytest.skip(str(exc))
        try:
            reference_snapshot = build_snapshot(client)
        except LiveMCPUnavailable as exc:
            pytest.skip(str(exc))
        quit_live()

        try:
            client = open_project(converted, expected_track_names=expected_names)
        except LiveUnavailable as exc:
            pytest.skip(str(exc))
        try:
            converted_snapshot = build_snapshot(client)
        except LiveMCPUnavailable as exc:
            pytest.skip(str(exc))
        playback_ok, playback_detail = _probe_playback(client)
    finally:
        quit_live()

    assert reference_snapshot is not None
    assert converted_snapshot is not None

    differences = compare_snapshots(reference_snapshot, converted_snapshot)
    structural = [item for item in differences if item.category == "structural"]
    parameter = [item for item in differences if item.category == "parameter"]

    manual = list(MANUAL_CHECKS[project])
    if parameter:
        manual.append(
            f"Review the {len(parameter)} device/plugin parameter difference(s); "
            "they exceed the 1e-4 tolerance but do not prove conversion data loss."
        )

    record = {
        "project": project,
        "xml_validated": bool(conversion.validation.ok and conversion.content.ok),
        "semantic_validation_passed": bool(conversion.content.ok),
        "ableton_loaded": True,
        "mcp_verified": not structural,
        "playback_verified": playback_ok,
        "save_reopen_verified": False,
        "save_reopen_detail": (
            "The installed LiveMCP has no save or Save As handler. macOS UI "
            "automation is not permitted in this environment, so save/reopen "
            "remains a manual check."
        ),
        "audio_export_detail": (
            "The installed LiveMCP has no WAV export handler, so an automated "
            "audio null test is not possible."
        ),
        "playback_detail": playback_detail,
        "structural_difference_count": len(structural),
        "parameter_difference_count": len(parameter),
        "differences": [
            {
                "path": item.path,
                "reference": item.reference,
                "converted": item.converted,
                "category": item.category,
            }
            for item in differences[:500]
        ],
        "coverage": converted_snapshot["coverage"],
        "manual_required": manual,
    }
    write_project_report(record, reference_snapshot, converted_snapshot)

    assert not structural, [item.message for item in structural[:20]]

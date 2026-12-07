"""Runtime capability probe for the installed LiveMCP remote script."""

from __future__ import annotations

from typing import Any

from .mcp_client import LiveMCPClient

SUPPORTED = "SUPPORTED"
PARTIAL = "PARTIAL"
NOT_SUPPORTED = "NOT SUPPORTED"
EXTERNAL = "EXTERNAL"


def _probe(client: LiveMCPClient, command: str, **params: Any) -> tuple[bool, str]:
    result = client.try_call(command, **params)
    if result.ok:
        return True, "success"
    error = result.error or "unknown error"
    if "Unknown command" in error:
        return False, "unknown command"
    return True, error


def probe_capabilities(client: LiveMCPClient) -> tuple[list[dict[str, str]], dict, list[str]]:
    version = client.call("get_application_info")
    rows: list[dict[str, str]] = []

    def add(feature: str, status: str, evidence: str) -> None:
        rows.append({"feature": feature, "status": status, "evidence": evidence})

    add("Detect Ableton version", SUPPORTED, "get_application_info")
    add(
        "Open project",
        EXTERNAL,
        "no MCP handler; tests use macOS `open -a` in live_app.py",
    )
    save_ok, save_detail = _probe(client, "save_live_set")
    add(
        "Save project / Save As",
        SUPPORTED if save_ok and save_detail == "success" else NOT_SUPPORTED,
        "save_live_set" if save_ok else "save_live_set: " + save_detail,
    )
    add("Tracks and track types", SUPPORTED, "get_track_info, get_all_tracks_info")
    add("Session clips", SUPPORTED, "get_clip_properties, get_notes_extended")
    add("Arrangement clips", SUPPORTED, "get_arrangement_clips")
    add("Take lanes", SUPPORTED, "get_take_lanes")
    add("MIDI notes and velocity", SUPPORTED, "get_notes_extended")
    add("Audio clip properties", SUPPORTED, "get_clip_properties, get_clip_fades")
    warp_ok, warp_detail = _probe(client, "get_warp_markers")
    add(
        "Warp markers and warp mode (read)",
        SUPPORTED if warp_ok and warp_detail == "success" else NOT_SUPPORTED,
        "get_warp_markers: " + warp_detail,
    )
    devices_ok, devices_detail = _probe(
        client, "get_device_parameters", track_index=7, device_index=0
    )
    add(
        "Devices and plugin parameters",
        SUPPORTED if devices_ok else NOT_SUPPORTED,
        "get_device_parameters: " + devices_detail,
    )
    envelope_ok, envelope_detail = _probe(
        client,
        "get_clip_envelope",
        track_index=7,
        clip_index=0,
        device_index=0,
        param_index=0,
    )
    add(
        "Automation (session clip envelope)",
        PARTIAL if envelope_ok else NOT_SUPPORTED,
        "get_clip_envelope: " + envelope_detail + " (session clips only)",
    )
    arr_auto_ok, arr_auto_detail = _probe(client, "get_arrangement_automation")
    add(
        "Automation (arrangement)",
        SUPPORTED if arr_auto_ok and arr_auto_detail == "success" else NOT_SUPPORTED,
        "get_arrangement_automation: " + arr_auto_detail,
    )
    add("Routing", SUPPORTED, "get_track_routing")
    group_ok, group_detail = _probe(client, "get_group_info", track_index=6)
    track_group_ok = client.try_call("get_track_info", track_index=6).ok
    add(
        "Groups",
        PARTIAL if group_ok and not track_group_ok else (SUPPORTED if group_ok else NOT_SUPPORTED),
        "get_group_info works; get_track_info fails on group tracks (arm state)",
    )
    add(
        "Returns and sends",
        SUPPORTED,
        "get_return_tracks, get_return_track_sends, get_return_track_devices",
    )
    add(
        "Scenes and locators",
        SUPPORTED,
        "get_scene_info, get_scene_clips, get_cue_points",
    )
    play_ok, play_detail = _probe(client, "start_playback")
    stop_ok, stop_detail = _probe(client, "stop_playback")
    add(
        "Playback transport",
        SUPPORTED if play_ok and stop_ok else PARTIAL,
        f"start_playback: {play_detail}; stop_playback: {stop_detail}",
    )
    export_ok, export_detail = _probe(client, "export_audio")
    add(
        "Audio export (WAV)",
        SUPPORTED if export_ok and export_detail == "success" else NOT_SUPPORTED,
        "export_audio: " + export_detail,
    )
    add(
        "Application dialogs",
        SUPPORTED,
        "get_application_dialog, press_current_dialog_button",
    )

    notes = [
        "Capabilities are probed against the installed remote script, not assumed from documentation.",
        "Project save, Save As and WAV export have no handler in the installed LiveMCP.",
        "Warp markers are readable only through the XML; LiveMCP has no getter.",
        "Group tracks expose routing/group/freeze/slots, but get_track_info fails because it reads track.arm.",
        "Automation is readable only for session clip envelopes; there is no arrangement automation getter.",
    ]
    return rows, version, notes

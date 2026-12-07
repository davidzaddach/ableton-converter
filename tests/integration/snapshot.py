"""Build a semantic snapshot of the Live set that is currently loaded.

Only information that LiveMCP can actually read is included.  Fields that the
remote script cannot expose (for example warp markers, arrangement automation
or arrangement MIDI notes) are listed as limitations instead of being guessed.
"""

from __future__ import annotations

from typing import Any

from .mcp_client import LiveMCPClient, LiveMCPCommandError, LiveMCPUnavailable

SCENES_MAX = 128

CLIP_PROPERTY_KEYS = (
    "name",
    "length",
    "start_marker",
    "end_marker",
    "looping",
    "loop_start",
    "loop_end",
    "launch_mode",
    "muted",
    "is_audio_clip",
    "is_midi_clip",
    "gain",
    "ram_mode",
    "file_path",
)

ARRANGEMENT_CLIP_KEYS = (
    "index",
    "name",
    "start_time",
    "end_time",
    "length",
    "is_audio_clip",
    "is_midi_clip",
    "muted",
    "looping",
)


class SnapshotError(RuntimeError):
    """A required LiveMCP query failed."""


class SnapshotBuilder:
    def __init__(self, client: LiveMCPClient) -> None:
        self.client = client
        self.errors: list[dict[str, Any]] = []
        self.partial_tracks: list[dict[str, Any]] = []

    def _optional(self, command: str, **params: Any) -> Any:
        try:
            return self.client.call(command, **params)
        except LiveMCPUnavailable:
            raise
        except LiveMCPCommandError as exc:
            self.errors.append(
                {"command": command, "params": params, "error": str(exc)}
            )
            return None

    def _required(self, command: str, **params: Any) -> Any:
        try:
            return self.client.call(command, **params)
        except LiveMCPCommandError as exc:
            raise SnapshotError(f"{command} failed: {exc}") from exc

    def build(self) -> dict[str, Any]:
        application = self._required("get_application_info")
        session = self._required("get_session_info")
        scenes = self._scenes()
        cue_points = self._optional("get_cue_points") or {"cue_points": []}
        track_count = int(session.get("track_count", 0))
        tracks = [
            self._track(index, scene_count=len(scenes))
            for index in range(track_count)
        ]
        returns = self._returns()
        master = self._master()
        return {
            "application": application,
            "session": session,
            "scenes": scenes,
            "cue_points": cue_points.get("cue_points", []),
            "tracks": tracks,
            "returns": returns,
            "master": master,
            "coverage": {
                "track_count": track_count,
                "fully_snapshotted_tracks": track_count - len(self.partial_tracks),
                "partial_tracks": self.partial_tracks,
                "errors": self.errors,
                "limitations": [
                    "warp markers are not exposed by LiveMCP",
                    "arrangement automation is not exposed by LiveMCP",
                    "MIDI notes and sample paths of arrangement clips are not exposed by LiveMCP",
                    "device state of group tracks is not exposed when get_track_info fails",
                ],
            },
        }

    # -- session ---------------------------------------------------------

    def _scenes(self) -> list[dict[str, Any]]:
        scenes: list[dict[str, Any]] = []
        for index in range(SCENES_MAX):
            result = self.client.try_call("get_scene_info", scene_index=index)
            if not result.ok:
                break
            scene = result.value
            entry = {
                "index": index,
                "name": scene.get("name"),
                "is_empty": scene.get("is_empty"),
            }
            for key in ("tempo", "time_signature_numerator", "time_signature_denominator"):
                if key in scene:
                    entry[key] = scene[key]
            scenes.append(entry)
        return scenes

    def _returns(self) -> list[dict[str, Any]]:
        result = self._optional("get_return_tracks") or {"return_tracks": []}
        returns: list[dict[str, Any]] = []
        for track in result.get("return_tracks", []):
            index = int(track["index"])
            sends = self._optional("get_return_track_sends", return_index=index)
            devices = self._optional("get_return_track_devices", return_index=index)
            returns.append(
                {
                    "index": index,
                    "name": track.get("name"),
                    "mute": track.get("mute"),
                    "solo": track.get("solo"),
                    "volume": track.get("volume"),
                    "pan": track.get("pan"),
                    "sends": [
                        {"name": send.get("name"), "value": send.get("value")}
                        for send in (sends or {}).get("sends", [])
                    ],
                    "devices": [
                        self._device(
                            "return",
                            device,
                            return_index=index,
                        )
                        for device in (devices or {}).get("devices", [])
                    ],
                }
            )
        return returns

    def _master(self) -> dict[str, Any]:
        mixer = self._optional("get_master_mixer_state") or {}
        devices = self._optional("get_master_track_devices") or {"devices": []}
        return {
            "volume": mixer.get("volume"),
            "pan": mixer.get("pan"),
            "crossfader": mixer.get("crossfader"),
            "devices": [
                self._device("master", device)
                for device in devices.get("devices", [])
            ],
        }

    # -- tracks ----------------------------------------------------------

    def _track(self, index: int, *, scene_count: int) -> dict[str, Any]:
        info = self._optional("get_track_info", track_index=index)
        routing = self._optional("get_track_routing", track_index=index)
        group = self._optional("get_group_info", track_index=index)
        take_lanes = self._optional("get_take_lanes", track_index=index)
        arrangement = self._arrangement_clips(index)

        if info is not None:
            devices = [
                self._device("track", device, track_index=index)
                for device in info.get("devices", [])
            ]
            session_clips = [
                self._session_clip(index, slot)
                for slot in info.get("clip_slots", [])
            ]
            entry: dict[str, Any] = {
                "index": index,
                "name": info.get("name"),
                "type": info.get("type"),
                "mute": info.get("mute"),
                "solo": info.get("solo"),
                "arm": info.get("arm"),
                "volume": info.get("volume"),
                "pan": info.get("pan"),
                "is_frozen": info.get("is_frozen"),
                "devices": devices,
                "session_clips": session_clips,
                "partial": False,
            }
        else:
            # get_track_info reads track.arm and therefore fails on group
            # tracks.  Reconstruct as much as possible from other handlers.
            freeze = self._optional("get_track_freeze_status", track_index=index) or {}
            slots = []
            for scene_index in range(scene_count):
                status = self._optional(
                    "get_clip_slot_status",
                    track_index=index,
                    clip_index=scene_index,
                )
                if status is None:
                    continue
                slots.append(status)
            session_clips = [self._session_clip(index, slot) for slot in slots]
            entry = {
                "index": index,
                "name": freeze.get("name"),
                "type": "group" if (group or {}).get("is_foldable") else "unknown",
                "mute": None,
                "solo": None,
                "arm": None,
                "volume": None,
                "pan": None,
                "is_frozen": freeze.get("is_frozen"),
                "devices": None,
                "session_clips": session_clips,
                "partial": True,
            }
            self.partial_tracks.append(
                {
                    "index": index,
                    "name": freeze.get("name"),
                    "reason": "get_track_info unavailable (group track arm state)",
                }
            )

        entry["group"] = group
        entry["routing"] = _routing(routing)
        entry["arrangement_clips"] = arrangement
        entry["take_lanes"] = [
            {
                "index": lane.get("index"),
                "name": lane.get("name"),
                "clips": [
                    _clip_summary(clip) for clip in lane.get("clips", [])
                ],
            }
            for lane in (take_lanes or {}).get("take_lanes", [])
        ]
        return entry

    def _arrangement_clips(self, track_index: int) -> list[dict[str, Any]]:
        result = self._optional("get_arrangement_clips", track_index=track_index)
        if result is None:
            # Group tracks deliberately reject this handler; treat the absence
            # as an empty clip list instead of a snapshot failure.
            if any(
                error.get("command") == "get_arrangement_clips"
                and error.get("params", {}).get("track_index") == track_index
                and "no arrangement clips" in error.get("error", "")
                for error in self.errors
            ):
                return []
            return []
        return [_clip_summary(clip) for clip in result.get("clips", [])]

    def _session_clip(self, track_index: int, slot: dict[str, Any]) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "scene": slot.get("index"),
            "has_clip": bool(slot.get("has_clip")),
        }
        if not entry["has_clip"]:
            return entry

        properties = self._optional(
            "get_clip_properties",
            track_index=track_index,
            clip_index=slot.get("index"),
        )
        if properties is None:
            entry["clip_name"] = slot.get("clip_name") or (
                (slot.get("clip") or {}).get("name")
            )
            entry["clip_length"] = slot.get("clip_length") or (
                (slot.get("clip") or {}).get("length")
            )
            entry["partial"] = True
            return entry

        for key in CLIP_PROPERTY_KEYS:
            if key in properties:
                entry[key] = properties[key]
        if properties.get("is_midi_clip"):
            notes = self._optional(
                "get_notes_extended",
                track_index=track_index,
                clip_index=slot.get("index"),
            )
            entry["notes"] = sorted(
                (
                    {
                        key: note.get(key)
                        for key in (
                            "pitch",
                            "start_time",
                            "duration",
                            "velocity",
                            "mute",
                            "probability",
                            "velocity_deviation",
                            "release_velocity",
                        )
                    }
                    for note in (notes or {}).get("notes", [])
                ),
                key=lambda note: (
                    float(note.get("start_time") or 0.0),
                    int(note.get("pitch") or 0),
                ),
            )
        if properties.get("is_audio_clip"):
            fades = self._optional(
                "get_clip_fades",
                track_index=track_index,
                clip_index=slot.get("index"),
            )
            if fades is not None:
                entry["fade_in_length"] = fades.get("fade_in_length")
                entry["fade_out_length"] = fades.get("fade_out_length")
        return entry

    def _device(
        self,
        scope: str,
        device: dict[str, Any],
        *,
        track_index: int | None = None,
        return_index: int | None = None,
    ) -> dict[str, Any]:
        index = int(device["index"])
        entry: dict[str, Any] = {
            "index": index,
            "name": device.get("name"),
            "class_name": device.get("class_name"),
            "type": device.get("type"),
            "is_active": device.get("is_active"),
            "parameters": None,
        }
        if scope == "track":
            parameters = self._optional(
                "get_device_parameters",
                track_index=track_index,
                device_index=index,
            )
        elif scope == "return":
            parameters = self._optional(
                "get_return_device_parameters",
                return_index=return_index,
                device_index=index,
            )
        else:
            parameters = self._optional(
                "get_master_device_parameters", device_index=index
            )
        if parameters is not None:
            entry["parameters"] = [
                {"name": parameter.get("name"), "value": parameter.get("value")}
                for parameter in parameters.get("parameters", [])
            ]
        return entry


def build_snapshot(client: LiveMCPClient) -> dict[str, Any]:
    return SnapshotBuilder(client).build()


def _clip_summary(clip: dict[str, Any]) -> dict[str, Any]:
    return {key: clip.get(key) for key in ARRANGEMENT_CLIP_KEYS}


def _routing(routing: dict[str, Any] | None) -> dict[str, Any] | None:
    if routing is None:
        return None
    keys = (
        "input_routing_type",
        "input_routing_channel",
        "output_routing_type",
        "output_routing_channel",
    )
    return {key: routing.get(key) for key in keys}

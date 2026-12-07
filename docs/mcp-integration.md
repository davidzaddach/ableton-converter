# LiveMCP integration tests

Date: `2026-12-07`

These tests add a second validation layer: instead of inspecting only the XML,
they open the converted project and the Live 12 reference in Ableton Live 12
and compare snapshots read through the installed LiveMCP remote script.

The conversion engine does not import or depend on LiveMCP. The integration
tests live in `tests/integration/` and are skipped unless explicitly enabled.

## Running

```bash
# normal unit tests; the integration tests are reported as skipped
uv run pytest -q

# optional Ableton integration run (Live 12 must be installed)
LIVEBRIDGE_MCP_TESTS=1 uv run pytest -o addopts="" tests/integration -q
```

The tests start and quit Ableton themselves. Every project opened in Live is a
copy inside the pytest temporary directory; repository fixtures are never
opened for writing and never overwritten. If Live asks to save on quit, the
runner presses only **Don't Save** (button index 0, verified on a disposable
copy). Tests are reported as `SKIPPED` when the flag is unset, Ableton is not
installed, or LiveMCP does not become reachable.

If Live shows a crash-recovery dialog or another startup dialog, LiveMCP is not
reachable yet and the test fails with a timeout. Dismiss the dialog manually
and rerun; the tests do not click arbitrary dialog buttons.

Reports are written to the git-ignored directory `reports/livemcp/`:

- `capabilities.md` / `capabilities.json`
- `<project>.md` / `<project>.json`, one per project
- `snapshots/<project>-{reference,converted}.json`
- `summary.md` / `summary.json`

## Installed LiveMCP capabilities

Probed against Ableton Live `12.4.16`. The remote script exposes no project
lifecycle or rendering commands.

| Feature | Status | Evidence |
| --- | --- | --- |
| Detect Ableton version | SUPPORTED | `get_application_info` |
| Open project | EXTERNAL | no MCP handler; tests use macOS `open -a` |
| Save / Save As | NOT SUPPORTED | `save_live_set` is an unknown command |
| Tracks and track types | SUPPORTED | `get_track_info`, `get_all_tracks_info` |
| Session clips | SUPPORTED | `get_clip_properties`, `get_notes_extended` |
| Arrangement clips | SUPPORTED | `get_arrangement_clips` |
| Take lanes | SUPPORTED | `get_take_lanes` |
| MIDI notes and velocity | SUPPORTED | `get_notes_extended` |
| Audio clip properties | SUPPORTED | `get_clip_properties`, `get_clip_fades` |
| Warp markers / warp mode (read) | NOT SUPPORTED | `get_warp_markers` is unknown; only the XML has this data |
| Devices and plugin parameters | SUPPORTED | `get_device_parameters`, return/master variants |
| Automation (session clip envelope) | PARTIAL | `get_clip_envelope` works for session clips only |
| Automation (arrangement) | NOT SUPPORTED | `get_arrangement_automation` is unknown |
| Routing | SUPPORTED | `get_track_routing` |
| Groups | PARTIAL | `get_group_info` works; `get_track_info` fails on group tracks because it reads `track.arm` |
| Returns and sends | SUPPORTED | `get_return_tracks`, `get_return_track_sends`, `get_return_track_devices` |
| Scenes and locators | SUPPORTED | `get_scene_info`, `get_scene_clips`, `get_cue_points` |
| Playback transport | SUPPORTED | `start_playback`, `stop_playback` (no audio-content verification) |
| Audio export (WAV) | NOT SUPPORTED | `export_audio` is an unknown command |
| Application dialogs | SUPPORTED | `get_application_dialog`, `press_current_dialog_button` |

Consequences for this test suite:

- Playback is verified only as transport start/stop. The master output is muted
  during the probe, so audible audio and rendering remain manual checks.
- Warp markers, clip warp modes and arrangement automation are compared through
  the existing XML validator, not through LiveMCP.
- MIDI notes and sample paths of arrangement clips cannot be read; only
  session clip notes and audio properties are compared through LiveMCP.
- Group tracks are snapshotted partially (name, type, group state, routing,
  freeze status, clip slots, take lanes). Device and mixer state of a group
  track is not available because `get_track_info` rejects it.
- Save/Reopen and WAV null tests cannot be automated with the installed remote
  script. macOS UI automation was tested and is not permitted for keyboard
  events in this environment.

## Semantic snapshot

`tests/integration/snapshot.py` records:

- application version;
- tempo, time signature, loop state, track and return counts;
- scene names and locator names/times;
- track order, names, types, mute/solo/arm, volume/pan, group state, routing;
- session clip slots with clip properties, loop markers, gain, RAM mode,
  sample path, fades and MIDI notes (`get_notes_extended`);
- arrangement clips with position, length, type, mute and loop state;
- take lanes and their clips;
- device order, names, classes, active state and parameter name/value pairs;
- return tracks with sends and devices;
- master mixer and devices.

`tests/integration/compare.py` compares the snapshots with a `1e-4` float
tolerance and ignores volatile fields such as colors, play/record state,
current song position, CPU load and selected UI state.

Differences are split into two classes:

- **structural**: track/clip/note/routing/device order differences. These fail
  the test.
- **parameter**: device parameter values outside the tolerance. These are
  reported as warnings because plugin initialization and opaque payloads can
  differ without proving project-data loss.

## A/B flow

For each project `01`..`07`:

1. Convert the Live 13 source into a temporary directory using the real Live 12
   fixture as target template. Audio samples are exposed through a temporary
   `Samples` symlink so relative references resolve.
2. Open the copied Live 12 reference, build a snapshot and quit Live.
3. Open the converted project, build a snapshot, probe transport start/stop and
   quit Live.
4. Compare the snapshots and write the reports.

## Results

Run on `2026-12-07` with Ableton Live `12.4.16`:

| Project | Structural differences | Parameter warnings | Fully snapshotted tracks |
| --- | ---: | ---: | ---: |
| `01-empty` | 0 | 0 | 1 / 1 |
| `02-midi` | 0 | 0 | 1 / 1 |
| `03-audio` | 0 | 0 | 6 / 6 |
| `04-devices` | 0 | 0 | 5 / 5 |
| `05-plugins` | 0 | 0 | 4 / 4 |
| `06-automation` | 0 | 0 | 4 / 4 |
| `07-arrangement` | 0 | 0 | 9 / 10 |

The one partial track in `07-arrangement` is the group track; its name, group
state, routing, freeze state, clip slots and take lanes are compared, but
devices and mixer values are unavailable through `get_track_info`.

Verified in the MCP snapshots:

- track count, order, names, types, grouping, mute/solo/arm, volume/pan;
- session clips including loop markers, gain, RAM mode, sample paths and MIDI
  notes with velocity, probability, deviation and release velocity;
- arrangement clips including start, end, length, type and loop state;
- take-lane clips and the comp result layout;
- device order, names, classes and parameter values;
- return tracks, sends, return devices and master devices;
- tempo, time signature, scenes, locators and routing.

## Known limitations

- A passing MCP comparison is not proof that Live 12 preserves every audible or
  visual detail. It is an additional automated layer, not a replacement for the
  manual checks in `docs/manual-test-matrix.md`.
- The plugin payloads in `05`/`06` remain opaque. LiveMCP exposes parameter
  values but not the complete plugin state.
- No fixture contains a comped take result with multiple active takes; take
  lane coverage is limited to the single lane in `07`.
- Arrangement clip sample paths and MIDI notes are not exposed by LiveMCP; the
  XML validator covers them.

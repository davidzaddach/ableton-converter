# Compatibility matrix

This matrix describes what LiveBridge currently *does* and how strongly it is
evidenced. It does not assert Ableton compatibility. Both the empty and the
MIDI converted project have been opened, saved and reopened in Live 12. The
automation lanes of the MIDI project have not been checked visually.

Legend: **SAFE** = structural change backed by fixture evidence; **WARNING** =
behaviour depends on undocumented fields or a template; **LOSSY** = data can
be removed only with explicit opt-in.

## Version and metadata

| Feature | Live 13 source | Live 12 target | Rule | Risk | Status |
| --- | --- | --- | --- | --- | --- |
| Root `MinorVersion` | `13.0_13014` | `12.0_12402` | `LB001` | SAFE | Structural match |
| Root `SchemaChangeCount` | `1` | `5` | `LB001` | SAFE | Structural match |
| Root `Creator` | `Ableton Live 13.0b28` | `Ableton Live 12.4.16` | `LB001` | SAFE | Structural match |
| Root `Revision` | `b0f7...` | `e332...` | `LB001` | SAFE | Structural match |
| `OverwriteProtectionNumber` | `3328` | `3076` | `LB002` | WARNING | Undocumented semantics |
| Application resource paths | `.../Live 13 Beta.app/...` | `.../Live 12 Suite.app/...` | `LB015` | WARNING | Prefix rewrite |

## Structure

| Feature | Live 13 source | Live 12 target | Rule | Risk | Status |
| --- | --- | --- | --- | --- | --- |
| `MacroMappingMode` | Present (default 0) | Absent | `LB005` | SAFE (default) / WARNING (non-default) | Preserved if non-default |
| Direct track `Pointee` | Present, unreferenced | Absent | `LB006` | SAFE | Removed when unreferenced |
| `SavedPlaying*` on return/main/pre-hear | Present | Absent | `LB007` | SAFE | Removed |
| `EffectiveFreeze=false` on returns | Present | Absent | `LB008` | SAFE | Removed; `true` preserved |
| Return-track `MainSequencer` | Present, empty | Absent | `LB009` | SAFE (empty) / LOSSY (content) | Removed when empty |
| Return-track freeze slots | 8 empty per return | Absent | `LB010` | SAFE (empty) / LOSSY (filled) | Removed when empty |
| Empty `AraArchives` | Present | Absent | `LB011` | SAFE (empty) / LOSSY (non-empty) | Removed when empty |
| GroovePool clip features | `StepSequencer`, `MxSequencerSlot`, `MidiClipType` | Absent | `LB012` | SAFE (inactive) / LOSSY (active) | Removed when inactive |
| Project clip features | Same feature nodes | Absent | `LB013` | SAFE (inactive) / LOSSY (active) | Removed when inactive |
| `TakeId` on project clip | `0` | `-1` | `LB014` | WARNING | Mapped |
| `ViewStateFxSlotCount` | Absent | `4` | `LB004` | SAFE | Added |
| Seven Live 13 view-state fields | Present | Absent | `LB003` | SAFE | Removed |
| `ClientSize` | Present, different geometry | Present | — | Volatile | Preserved |
| `NextPointeeId` | Generated value | Generated value | — | Volatile | Preserved |

## Parameters and devices

| Feature | Live 13 source | Live 12 target | Rule | Risk | Status |
| --- | --- | --- | --- | --- | --- |
| `MidiControllerRange` / `MidiCCOnOffThresholds` | Absent | Present | `LB016` | WARNING | Restored from matching template |
| Native Drift/Reverb/Delay parameters | Present | Present | — | SAFE | Device state hash preserved |
| Device state (opaque) | Present | Present | — | WARNING | SHA-256 state comparison; no plugin fixture |
| Track routing (audio/MIDI in/out, sends, group) | Present | Present | — | SAFE | Compared structurally; no external routing fixture |
| Third-party plugin devices | Preserved | Preserved | — | UNVERIFIED | Opaque state untouched |
| Max for Live devices | Preserved | Preserved | — | UNVERIFIED | Opaque state untouched |

## Project content

| Feature | Status |
| --- | --- |
| MIDI notes, velocities and durations | Verified for `02-midi`: 4 notes, pitches 60/64/67/72, velocities 100/90/110/100 |
| MIDI clip position and loop | Verified for `02-midi`: scene 0, `0..4`, loop on |
| Automation envelopes | Automatically verified for `02-midi`: 2 envelopes; manual visual check pending |
| Tempo / time signature | Verified for both pairs: 120 BPM, 4/4 |
| Track names, colors, grouping | Verified for both pairs |
| Device presence and state | Verified for `02-midi`: 3 native devices, state hashes equal |
| Routing and mixer state | Verified for `02-midi`: input/output routing, sends, volume, pan, group ids |
| Arrangement clips / take lanes / locators | Not present in current fixtures; unverified |
| Audio clips | No audio fixture; unverified |
| Sample references | No sample fixture; unverified |
| Warp markers / warp modes | No audio fixture; unverified |
| Unknown XML elements | Preserved unless a documented rule changes them |
| Element order and ids | Preserved except documented id/view-state changes |
| Volatile classification | Audited: 0 unclassified for `01-empty`, 4 for `02-midi` |

## Verification status

| Check | Status |
| --- | --- |
| Unit tests | Pass: 60 passed (`uv run pytest -q`) |
| Secure reader tests | Pass |
| Writer safety tests | Pass |
| Comparator tests | Pass |
| Content verification tests | Pass |
| Device/routing verification tests | Pass |
| Volatility audit tests | Pass |
| Fixture integration tests | Pass with real fixtures present |
| Structural match for `01-empty` | Pass (zero non-volatile differences with template) |
| Structural match for `02-midi` | Pass (zero non-volatile differences with template) |
| Content match for `01-empty` and `02-midi` | Pass (zero semantic differences) |
| Open `01-empty` in Live 12 | Passed manually (user report) |
| Save/reload `01-empty` in Live 12 | Passed manually; re-save has zero non-volatile differences |
| Open `02-midi` in Live 12 | Passed manually (user report) |
| MIDI notes and playback `02-midi` | Passed manually (user report) |
| Automation lanes `02-midi` | **Not yet checked visually** |
| Save/reload `02-midi` in Live 12 | Passed manually; re-save has 4 unclassified attribute changes |
| **Audio/sample/warp projects** | **No fixture available** |
| **Arrangement/take-lane projects** | **No fixture available** |
| **Plugin/ARA projects** | **Not yet tested** |

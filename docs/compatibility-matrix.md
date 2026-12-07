# Compatibility matrix

This matrix describes what LiveBridge currently *does* and how strongly it is
evidenced. It does not assert Ableton compatibility. The empty and MIDI
converted projects have been opened, saved and reopened in Live 12. The audio,
device, plugin, automation and arrangement projects (`03`..`07`) are converted
and verified automatically; they also pass an optional LiveMCP A/B comparison
in Live 12. Their audible playback, warp markers, arrangement automation,
plugin presets and save/reopen cycle are still manual. The automation lanes of
the MIDI project have not been checked visually. See
`docs/mcp-integration.md` for the optional Ableton A/B layer.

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
| `SavedPlaying*` on return/main/pre-hear/group tracks | Present | Absent | `LB007` | SAFE | Removed |
| `EffectiveFreeze=false` on returns | Present | Absent | `LB008` | SAFE | Removed; `true` preserved |
| Return-track `MainSequencer` | Present, empty | Absent | `LB009` | SAFE (empty) / LOSSY (content) | Removed when empty |
| Return-track freeze slots | 8 empty per return | Absent | `LB010` | SAFE (empty) / LOSSY (filled) | Removed when empty |
| Empty `AraArchives` | Present | Absent | `LB011` | SAFE (empty) / LOSSY (non-empty) | Removed when empty |
| GroovePool clip features | `StepSequencer`, `MxSequencerSlot`, `MidiClipType` | Absent | `LB012` | SAFE (inactive) / LOSSY (active) | Removed when inactive |
| Project clip features | Same feature nodes | Absent | `LB013` | SAFE (inactive) / LOSSY (active) | Removed when inactive |
| Empty per-clip ARA nodes | `AraPluginId=""`, `AraPluginName=""`, empty `AraArchive` | Absent | `LB017` | SAFE (empty) / LOSSY (non-empty) | Removed when empty |
| Per-clip `AraCloneSrcPersistentId` | `-2147483648` sentinel | Absent | `LB019` | SAFE (sentinel) / LOSSY (other) | Removed when sentinel |
| `SampleRef/DefaultChannelCount` | Present (`2`) | Absent | `LB018` | WARNING | Removed; sample identity untouched |
| `TakeId` on project clip | `0` or `-1`, not deterministic | Template value | `LB024` | WARNING | Restored only when the whole clip layout corresponds; preserved otherwise |
| Rack macro layout | 32 wrapped macros, extra metadata | 16 flat macros | `LB020` | SAFE (default extras) / LOSSY (non-default) | Restructured |
| `PowerMacroMappingCurve` | Present (default curve) | `PowerMacroMappingRange` | `LB021` | WARNING | Converted; non-default curve blocks strict |
| `ChainSelector/Timeable` + `RelativePosition` | Nested/moved | Flat + `ChainSelectorRelativePosition` | `LB022` | WARNING | Restructured |
| `NoteDispatchSettings` | Present, default | Absent | `LB023` | WARNING | Removed when default; blocks otherwise |
| `ViewStateFxSlotCount` | Absent | `4` | `LB004` | SAFE | Added |
| Seven Live 13 view-state fields | Present | Absent | `LB003` | SAFE | Removed |
| `ClientSize` | Present, different geometry | Present | — | Volatile | Preserved |
| `NextPointeeId` | Generated value | Generated value | — | Volatile | Preserved |

## Parameters and devices

| Feature | Live 13 source | Live 12 target | Rule | Risk | Status |
| --- | --- | --- | --- | --- | --- |
| `MidiControllerRange` / `MidiCCOnOffThresholds` | Absent | Present | `LB016` | WARNING | Restored from a template parameter with matching device/plugin identity |
| Native devices (`03`..`07`) | Present | Present | `LB016`, `LB020`..`LB023` | WARNING | Device state hash preserved |
| Device state (opaque) | Present | Present | — | WARNING | SHA-256 state comparison |
| Track routing (audio/MIDI in/out, sends, group) | Present | Present | — | SAFE | Compared structurally |
| Third-party plugin devices | Preserved | Preserved | — | UNVERIFIED | Opaque state untouched; `Buffer` classified as plugin state change |
| Max for Live devices | Preserved | Preserved | — | UNVERIFIED | Opaque state untouched; `Blob` is semantically equal JSON |
| Plugin float parameters | Present | Present | — | WARNING | Two `Manual` deltas below `1e-4`, classified as rounding; impact unverified |

## Project content

| Feature | Status |
| --- | --- |
| MIDI notes, velocities and durations | Verified `02-midi`..`07-arrangement`; e.g. `04-devices` 48 notes, `06-automation` 16 notes |
| MIDI clip position and loop | Verified for `02-midi`: scene 0, `0..4`, loop on |
| Automation envelopes | Automatically verified `03`..`07` (2/2/2/7/2 envelopes); manual visual check pending |
| Tempo / time signature | Verified: 120 BPM except `06-automation` 114 BPM; 4/4 |
| Track names, colors, grouping | Verified for all seven pairs |
| Device presence and state | Verified: `04-devices` 10 native devices, `05`/`06` 3 plugins + 1 Max device |
| Routing and mixer state | Verified: 6..12 routing entries per project |
| Arrangement clips / take lanes / locators | Verified: `03-audio` 4 and `07-arrangement` 6 arrangement/take-lane clips, 11 locators each |
| Audio clips | Verified for `03`..`07` (7/2/4/4/7 audio clips incl. arrangement and take lanes, sample refs present) |
| Sample references | Verified for `03`..`07`; no missing samples |
| Warp markers / warp modes | Verified: 21/6/12/12/21 markers preserved |
| Unknown XML elements | Preserved unless a documented rule changes them |
| Element order and ids | Preserved except documented id/view-state changes |
| Volatile classification | Audited: 0 unclassified for `01-empty`, 4 for `02-midi` |

## Verification status

| Check | Status |
| --- | --- |
| Unit tests | Pass: 115 passed, 11 skipped (`uv run pytest -q`; app and MCP tests are opt-in) |
| LiveMCP A/B integration `01`..`07` | Pass: 8 passed with `LIVEBRIDGE_MCP_TESTS=1`; zero structural and parameter differences |
| MCP capability probe | Pass against Live 12.4.16; save, warp getter and WAV export are not supported by the installed remote script |
| App engine contract | Pass: 3 tests (`tests/test_app_contract.py`); dry-run JSON, unique `<name>_Live12.als` names, sources unchanged, no Live 12 template required |
| macOS alpha app bundle | Pass with `LIVEBRIDGE_APP_TESTS=1`: bundle layout, `--self-test`, and `--engine-smoke` (dry run + strict conversion through the UI worker) |
| Alpha app on a real production project | **Not yet tested**; workflow prepared in `docs/real-world-testing.md` |
| Distributable/notarized app | **No**; local ad-hoc alpha only |
| Secure reader tests | Pass |
| Writer safety tests | Pass |
| Comparator tests | Pass |
| Content verification tests | Pass |
| Device/routing verification tests | Pass |
| Volatility audit tests | Pass |
| Fixture integration tests | Pass with real fixtures present |
| Structural match for `01-empty`, `02-midi`, `03-audio`, `04-devices`, `07-arrangement` | Pass (zero non-volatile differences with template) |
| Structural match for `05-plugins` | Pass except 5 plugin payload/float residuals |
| Structural match for `06-automation` | Pass except 1 AU preset payload residual |
| Content match for `01`..`07` | Pass (zero semantic differences) |
| Dry-run reports for `01`..`07` | Pass; report written next to source, no `.als` output |
| Open `01-empty` in Live 12 | Passed manually (user report) |
| Save/reload `01-empty` in Live 12 | Passed manually; re-save has zero non-volatile differences |
| Open `02-midi` in Live 12 | Passed manually (user report) |
| MIDI notes and playback `02-midi` | Passed manually (user report) |
| Automation lanes `02-midi` | **Not yet checked visually** |
| Save/reload `02-midi` in Live 12 | Passed manually; re-save has 4 unclassified attribute changes |
| Open `07-arrangement` and compare clips in Live 12 | Passed manually; LiveMCP reports the same session, arrangement and take-lane clips as the reference |
| `03-audio`..`06-automation` in Live 12 | **Opened automatically through MCP; manual playback/warp/device/save checks pending** |

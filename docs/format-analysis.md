# Format analysis

This document records what was observed in the supplied real Ableton fixtures.
It is descriptive, not a specification. Counts were produced with
`livebridge compare` and direct XML inspection.

## Fixture metadata

| Fixture | Product | MinorVersion | SchemaChangeCount | Revision |
| --- | --- | --- | --- | --- |
| `live12/01-empty.als` | Ableton Live 12.4.16 | `12.0_12402` | `5` | `e33287a1c79501580a1e0f9f907e320757d3be44` |
| `live12/02-midi.als` | Ableton Live 12.4.16 | `12.0_12402` | `5` | `e33287a1c79501580a1e0f9f907e320757d3be44` |
| `live13/01-empty.als` | Ableton Live 13.0b28 | `13.0_13014` | `1` | `b0f7ec5e1f387c3a00f7498d3b38c1f03b682c01` |
| `live13/02-midi.als` | Ableton Live 13.0b28 | `13.0_13014` | `1` | `b0f7ec5e1f387c3a00f7498d3b38c1f03b682c01` |

All four files are gzip-compressed XML with root `<Ableton>` and
`MajorVersion="5"`.

## Project content

### `01-empty`

- 3 tracks: 1 `MidiTrack` (`1-MIDI`), 2 `ReturnTrack` (`A-Reverb`, `B-Delay`).
- 0 project clips, 8 scenes, no sample references.
- Devices: Drift, Reverb, Delay (all native).

### `02-midi`

- 3 tracks: 1 `MidiTrack` (`1-Drift`), 2 `ReturnTrack` (`A-Reverb`, `B-Delay`).
- 1 session MIDI clip with 4 notes, 2 automation envelopes.
- Devices: Drift, Reverb, Delay (all native).
- No audio clips, no plugin devices, no sample references.

## Raw structural difference

`livebridge compare <live12> <live13>` (Live 12 as left/reference, Live 13 as
right/source) reports:

| Pair | Added elements | Removed elements | Attribute changes | Nesting changes | Schema changes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `01-empty` | 383 | 343 | 95 | 213 | 696 |
| `02-midi` | 664 | 541 | 100 | 307 | 1180 |

These raw counts include descendants of added/removed containers and are
deliberately noisy. The comparator separates likely volatile differences
(ids, view state, generated counters) from potential schema changes.

## Live 13-only additions observed

| Area | Observed change |
| --- | --- |
| Parameters | `MacroMappingMode` on automatable parameters (116 in `01-empty`, 182 in `02-midi`), all `Value="0"` in the fixtures. |
| Clips | `StepSequencer`, `MxSequencerSlot`, `MidiClipType` on project and GroovePool clips; all inactive/empty/zero in the fixtures. `TakeId` exists in both versions, but project-clip values differ (`0` in Live 13, `-1` in Live 12). |
| Tracks | Direct-child `Pointee` on MIDI, return, main and pre-hear tracks; `SavedPlayingSlot`/`SavedPlayingOffset` on return/main/pre-hear tracks; `EffectiveFreeze=false` on return tracks. |
| Return tracks | `DeviceChain/MainSequencer` with empty clip slots; `FreezeSequencer/ClipSlotList` with eight empty slots per return track. |
| LiveSet | `PushData`, `ShowSendsAsSliders`, `IsMacroMappingCurveEditorVisible`, `ViewStateSessionMixerDeviceSlotsSectionHeight`, `ViewStateArrangerMixerDeviceSlotsSectionHeight`, `ViewStates/SessionDeviceSlots`, `ViewStates/ArrangerMixerDeviceSlots`, empty `AraArchives`. |
| Clip slots | 64 additional `ClipSlot` elements in `01-empty`, 64 in `02-midi`, mostly the nested wrappers of return-track sequencer slots. |

## Live 12-only / removed nodes

| Area | Observed change |
| --- | --- |
| Parameters | `MidiControllerRange` (82 in `01-empty`, 137 in `02-midi`) with `Min`/`Max`, and `MidiCCOnOffThresholds` (32 / 43). Live 13 no longer writes them. |
| LiveSet | `ViewStateFxSlotCount` (`Value="4"`) is present in Live 12 and absent in Live 13. |
| View state | `SequencerNavigator/ClientSize` exists in both versions but with different `X`/`Y` values. |
| Resource paths | Device preset references point into the Live 13 Beta application bundle in the source and into the Live 12 bundle in the target. |

## MIDI content in `02-midi`

The source and target fixtures contain the same musical content:

| Field | Value |
| --- | --- |
| Tempo | `120` BPM (`MainTrack/DeviceChain/Mixer/Tempo/Manual`) |
| Time signature | `4/4` (`RemoteableTimeSignature` in the clip, global id `201`) |
| Session clip | Track `MidiTrack` Id `12`, scene `0` |
| Clip range | `CurrentStart=0`, `CurrentEnd=4`, loop `0..4`, loop on |
| Notes | 4 notes, duration `0.75` each |
| Note pitches | `60`, `64`, `67`, `72` (C4, E4, G4, C5) |
| Note times | `0`, `1`, `2`, `3` |
| Note velocities | `100`, `90`, `110`, `100` |
| Off-velocities | `0` for all notes |
| Note ids | `1`..`4` |
| Automation | 2 envelopes: tempo target id `8` (120), time-signature target id `10` (201) |

Both fixtures have no arrangement clips, no take lanes, no locators, no audio
clips, no sample references and no warp markers. These areas cannot be
validated with the current fixtures.

## Conversion result with a matching target template

Using the corresponding Live 12 fixture as `--target-template`:

| Pair | Added | Removed | Nesting | Non-volatile schema changes |
| --- | ---: | ---: | ---: | ---: |
| `01-empty` | 0 | 0 | 0 | 0 |
| `02-midi` | 0 | 0 | 0 | 0 |

Semantic content verification (tempo, tracks, scenes, MIDI clips and notes,
velocities, automation, arrangement, sample references, warp state) also
reports zero differences for both pairs.

The remaining structural differences are classified as volatile: generated
`NamedRemoteableKeyMidi` ids, `NextPointeeId`, `ClientSize` geometry, and
`PreferredContentViewMode`. They do not change project content.

A manual Live 12 re-save of the converted empty project showed zero
non-volatile differences against the converted file; only 83
`NamedRemoteableKeyMidi` ids and `ClientSize` geometry changed.

Without a template, the missing `MidiControllerRange` /
`MidiCCOnOffThresholds` nodes cannot be reconstructed. LiveBridge reports this
as a warning; it does not invent parameter ranges.

## Device, routing and volatility evidence

The content verifier now compares a canonical SHA-256 hash of every device
subtree and the routing/mixer state of every track. For `02-midi` all three
native devices (Drift, Reverb, Delay) and all routing entries are identical
after conversion.

A Live 12 re-save of the converted MIDI project changes 115 attributes. 111 are
classified as generated/view state; four remain unclassified:

- `TakeId` `-1 → 0`,
- `PatternLength` `8 → 7`,
- `Pattern` `14 → 7.82352924`,
- `Selection` `false → true`.

`Pattern` and `PatternLength` are note-generator values. Their rewrite may be
a real Live 12 representational limit and is not treated as harmless. See
[volatile-attribute-audit.md](volatile-attribute-audit.md).

## Rule mapping

| Rule | Evidence | Effect |
| --- | --- | --- |
| `LB001` | Root metadata differs between pairs. | Set target root attributes. |
| `LB002` | `OverwriteProtectionNumber` is 3328 in Live 13, 3076 in Live 12. | Map to target value (warning: undocumented semantics). |
| `LB003` | Seven view-state paths exist only in Live 13. | Remove them. |
| `LB004` | `ViewStateFxSlotCount` exists only in Live 12. | Add it with the target value. |
| `LB005` | `MacroMappingMode` exists only in Live 13; fixture values are 0. | Remove default nodes; preserve non-default values. |
| `LB006` | Direct track `Pointee` exists only in Live 13 and is unreferenced in the fixtures. | Remove unreferenced nodes. |
| `LB007` | `SavedPlaying*` exists on all tracks in Live 13, only on MIDI tracks in Live 12. | Remove from return/main/pre-hear tracks. |
| `LB008` | `EffectiveFreeze=false` exists only on Live 13 return tracks. | Remove false markers; preserve true. |
| `LB009` | Live 13 return tracks have an empty `MainSequencer`; Live 12 does not. | Remove empty sequencers; preserve content. |
| `LB010` | Live 13 return tracks have eight empty freeze slots; Live 12 does not. | Remove empty slots; preserve filled slots. |
| `LB011` | Empty `AraArchives` exists only in Live 13. | Remove empty container; preserve non-empty. |
| `LB012` | GroovePool clips gain `StepSequencer`, `MxSequencerSlot`, `MidiClipType`. | Remove inactive/empty nodes; preserve active data. |
| `LB013` | Project clips gain the same feature nodes. | Remove inactive/empty nodes; preserve active data. |
| `LB014` | Project-clip `TakeId` is `-1` in Live 12, `0` in Live 13. | Map `0` to `-1` (warning). |
| `LB015` | Application-resource paths point to different bundles. | Rewrite the bundle prefix only. |
| `LB016` | Live 12 writes parameter range metadata that Live 13 omits. | Copy matching nodes from a Live 12 template (warning). |

## Caveats

- A structural or semantic match is not proof that Live 12 will open or
  preserve the file.
- Third-party plugins, Max for Live devices, ARA data and active
  step-sequencer data are not covered by the current fixtures.
- Audio clips, sample references, warp markers, arrangement clips, take lanes
  and locators are not covered by the current fixtures.
- The target template must contain the same device/parameter layout for
  `LB016` to restore ranges.

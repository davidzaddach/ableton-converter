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
| Clips | `StepSequencer`, `MxSequencerSlot`, `MidiClipType` on project and GroovePool clips; all inactive/empty/zero in the fixtures. `TakeId` exists in both versions; its value is per-clip state (`0` or `-1`), not a version constant. Live 13 audio clips also carry `AraPluginId=""`, `AraPluginName=""`, empty `AraArchive` and `AraCloneSrcPersistentId="-2147483648"`. |
| Sample references | Live 13 `SampleRef` contains `DefaultChannelCount`; Live 12 omits it. |
| Tracks | Direct-child `Pointee` on MIDI, return, main and pre-hear tracks; `SavedPlayingSlot`/`SavedPlayingOffset` on return/main/pre-hear/group tracks; `EffectiveFreeze=false` on return tracks. |
| Racks | Live 13 wraps `MacroControls.0..31` in a container with 32 entries of macro metadata and adds `MacroIndicesInVisibleOrder`, `MacroValueDisplayFormat`, `MacroAppearance`; Live 12 writes 16 flat macros and `ForceDisplayGenericValue.0..15`. |
| Instruments | Live 13 group devices wrap `ChainSelector` parameters in `Timeable` and keep `RelativePosition` inside; Live 12 flattens them, adds `MidiControllerRange` and `ChainSelectorRelativePosition`. Live 13 instrument racks add `NoteDispatchSettings`. |
| Plugins | Live 13 plugin presets store `PowerMacroMappingCurve` (curve plus `InMin`/`InMax`); Live 12 stores `PowerMacroMappingRange` with `Min`/`Max`. |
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
| `LB007` | `SavedPlaying*` exists on all tracks in Live 13, only on MIDI/audio tracks in Live 12. | Remove from return/main/pre-hear/group tracks. |
| `LB008` | `EffectiveFreeze=false` exists only on Live 13 return tracks. | Remove false markers; preserve true. |
| `LB009` | Live 13 return tracks have an empty `MainSequencer`; Live 12 does not. | Remove empty sequencers; preserve content. |
| `LB010` | Live 13 return tracks have eight empty freeze slots; Live 12 does not. | Remove empty slots; preserve filled slots. |
| `LB011` | Empty `AraArchives` exists only in Live 13. | Remove empty container; preserve non-empty. |
| `LB012` | GroovePool clips gain `StepSequencer`, `MxSequencerSlot`, `MidiClipType`. | Remove inactive/empty nodes; preserve active data. |
| `LB013` | Project clips gain the same feature nodes. | Remove inactive/empty nodes; preserve active data. |
| `LB014` | **Removed.** New fixtures show `TakeId` is not a version constant. | Superseded by `LB024`. |
| `LB015` | Application-resource paths point to different bundles. | Rewrite the bundle prefix only. |
| `LB016` | Live 12 writes parameter range metadata that Live 13 omits. | Copy matching nodes from a Live 12 template (warning). |
| `LB017` | All 22 audio clips in `03`..`07` carry empty per-clip ARA metadata; Live 12 has none. | Remove empty nodes; block on non-empty ARA data. |
| `LB018` | Every Live 13 `SampleRef` has `DefaultChannelCount`; Live 12 omits it. | Remove the node; sample files and paths untouched. |
| `LB019` | Live 13 audio clips carry the sentinel `AraCloneSrcPersistentId=-2147483648`. | Remove the sentinel; block on other values. |
| `LB020` | Live 13 racks use 32 macros with extra metadata; Live 12 uses 16 flat macros plus `ForceDisplayGenericValue`. | Restructure; block on non-default macros 16..31. |
| `LB021` | Plugin presets use `PowerMacroMappingCurve` in Live 13 and `PowerMacroMappingRange` in Live 12. | Convert default curves; block on non-default curves. |
| `LB022` | Group-device `ChainSelector` is wrapped in `Timeable` and stores `RelativePosition`. | Flatten, add default MIDI range, move relative position; block on unknown children. |
| `LB023` | Live 13 instrument racks add default `NoteDispatchSettings`; Live 12 has none. | Remove default settings; block on non-default round-robin. |
| `LB024` | `TakeId` is per-clip state, not a version constant. | Restore from a matching template clip; preserve without a template. |

## Caveats

- A structural or semantic match is not proof that Live 12 will open or
  preserve the file.
- Third-party plugins and Max for Live devices are preserved byte-for-byte in
  their opaque payloads; the `05-plugins` AU preset buffer, the Max `Blob` and
  two plugin float parameters still differ in the last digits from the Live 12
  re-save. These are not rewritten without evidence.
- `SamplesToAutoWarp` differs between the `05` and `06` fixture pairs for
  otherwise identical clips; it is warp behaviour, so conversion preserves the
  Live 13 value instead of copying the template.
- The target template must contain the same device/parameter layout for
  `LB016` and the same clip layout for `LB024`; mismatches are skipped. Do not
  pass an unrelated Live 12 project as template.

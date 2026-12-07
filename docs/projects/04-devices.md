# Compatibility report — `04-devices`

Date: `2026-12-07`

Status: `automated + MCP A/B; manual pending`

This report records evidence for one real project pair. A structural or
semantic match is not a compatibility proof. Manual Ableton verification is
listed separately.

## Fixtures

| File | Product | MinorVersion | SchemaChangeCount | SHA-256 (compressed) |
| --- | --- | --- | --- | --- |
| `fixtures/live13/04-devices.als` | Ableton Live 13.0b28 | `13.0_13014` | `1` | `e9ded93421dee93e0782b2bceae5ad857d1034c2a0e7c63385ae4de35d2e312d` |
| `fixtures/live12/04-devices.als` | Ableton Live 12.4.16 | `12.0_12402` | `5` | `88dffff2d1bd288a103d6c88c7ad53ad89dd2f5f8c1a61467a99e8a04db5db7f` |

Referenced audio files: two references via `../Samples/...`; none missing.

## Features present

- 7 tracks, 8 scenes, 6 MIDI clips with 48 notes, 2 audio clips, 6 warp markers,
  4 arrangement clips.
- 10 native devices: Eq8, Compressor2, Saturator, Reverb ×2, Delay ×2,
  DrumGroupDevice, OriginalSimpler, InstrumentGroupDevice.
- 2 automation envelopes, 7 routing entries, 2 sample references.

## Conversion

```bash
uv run livebridge convert fixtures/live13/04-devices.als \
  -o fixtures/live13/04-devices_Live12.als --overwrite \
  --target-template fixtures/live12/04-devices.als \
  --report reports/04-devices-conversion
```

Output:

- `fixtures/live13/04-devices_Live12.als`
- SHA-256: `8f5faf3dcfc33958aab3831ae64e3e37dfdcce9d0481435e5aeab150dd00079f`
- Size: 40584 bytes
- Source hash unchanged: yes

## Applied rules

| Rule | Changes | Purpose | Risk |
| --- | ---: | --- | --- |
| `LB001` | 4 | Root version metadata | SAFE |
| `LB002` | 12 | Overwrite protection value | WARNING |
| `LB003` | 7 | Remove Live 13 view state | SAFE |
| `LB004` | 1 | Add target view state count | SAFE |
| `LB005` | 533 | Remove default `MacroMappingMode` | SAFE |
| `LB006` | 9 | Remove unreferenced track `Pointee` | SAFE |
| `LB007` | 8 | Remove `SavedPlaying*` from non-project tracks | SAFE |
| `LB008` | 2 | Remove `EffectiveFreeze=false` | SAFE |
| `LB009` | 2 | Remove empty return `MainSequencer` | SAFE |
| `LB010` | 16 | Remove empty return freeze slots | SAFE |
| `LB011` | 1 | Remove empty `AraArchives` | SAFE |
| `LB012` | 3 | Remove inactive GroovePool clip features | SAFE |
| `LB013` | 18 | Remove inactive project clip features | SAFE |
| `LB015` | 24 | Rewrite Ableton resource-path prefix | WARNING |
| `LB017` | 6 | Remove empty per-clip ARA metadata | SAFE |
| `LB018` | 2 | Remove `SampleRef/DefaultChannelCount` | WARNING |
| `LB019` | 2 | Remove sentinel `AraCloneSrcPersistentId` | SAFE |
| `LB020` | 418 | Convert 32-macro racks to 16 flat macros | SAFE |
| `LB022` | 6 | Flatten `ChainSelector`, move relative position | WARNING |
| `LB023` | 1 | Remove default `NoteDispatchSettings` | WARNING |
| `LB024` | 4 | Restore `TakeId` from template | WARNING |
| `LB016` | 493 | Restore parameter range metadata | WARNING |

New rules evidenced by this project: `LB020`, `LB022`, `LB023`.

## Structural verification

Comparison of converted file against the Live 12 target:

| Metric | Result |
| --- | ---: |
| Added elements | 0 |
| Removed elements | 0 |
| Nesting changes | 0 |
| Non-volatile schema changes | 0 |
| Volatile attribute changes | 100 |

Unclassified attribute changes: none.

## Semantic verification

```bash
uv run livebridge verify fixtures/live13/04-devices.als \
  fixtures/live13/04-devices_Live12.als
```

Result: **PASS**

| Metric | Source | Converted |
| --- | ---: | ---: |
| Tracks | 7 | 7 |
| Scenes | 8 | 8 |
| MIDI clips / notes | 6 / 48 | 6 / 48 |
| Audio clips | 2 | 2 |
| Warp markers | 6 | 6 |
| Arrangement clips | 4 | 4 |
| Locators | 0 | 0 |
| Automation envelopes | 2 | 2 |
| Devices / plugin devices | 10 / 0 | 10 / 0 |
| Routing entries | 7 | 7 |
| Sample references | 2 | 2 |
| Tempo / time signature | 120 / id 201 | 120 / id 201 |

The device state hash comparison passes after normalising the documented rack
and chain-selector changes.

## Manual Live 12 verification

| Check | Result |
| --- | --- |
| Opens without error or repair prompt | NOT CHECKED |
| Tracks and clips present | NOT CHECKED |
| Audio playback | NOT CHECKED |
| Warp markers and warp mode | NOT CHECKED |
| Device parameters | NOT CHECKED |
| Plugin loads and state | NOT APPLICABLE (native devices only) |
| Automation | NOT CHECKED |
| Routing | NOT CHECKED |
| Save and reopen | NOT CHECKED |

Notes: macros 16..31 were at default values in this fixture. Verify that all
16 visible macros, rack chain selection and drum note dispatch behave as before.

## Live 12 re-save comparison

Saved copy: NOT CHECKED

## Open issues

- Manual verification of rack macros, chain selection and note dispatch is
  pending.
- `LB023` drops default note-dispatch state; confirm that instrument rack
  playback is unchanged.

## Missing evidence

- Manual Live 12 verification.
- A fixture with non-default macros 16..31 or non-default `NoteDispatchSettings`
  to verify the strict-mode block paths.

## LiveMCP A/B check (2026-12-07)

The converted file and the Live 12 reference were opened in Ableton Live
12.4.16 through LiveMCP. Semantic snapshots of tracks, session/arrangement
clips, take lanes, MIDI notes, devices/parameters, routing, groups, returns,
tempo, scenes and locators match with zero structural and zero parameter
differences. Audible playback, warp markers, automation envelopes, plugin
presets, save/reopen and audio export remain manual checks. See
`docs/mcp-integration.md`.

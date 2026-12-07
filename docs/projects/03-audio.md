# Compatibility report — `03-audio`

Date: `2026-12-07`

Status: `automated + MCP A/B; manual pending`

This report records evidence for one real project pair. A structural or
semantic match is not a compatibility proof. Manual Ableton verification is
listed separately.

## Fixtures

| File | Product | MinorVersion | SchemaChangeCount | SHA-256 (compressed) |
| --- | --- | --- | --- | --- |
| `fixtures/live13/03-audio.als` | Ableton Live 13.0b28 | `13.0_13014` | `1` | `fba6fd5433c0750bf739e7830a5fe17384478f039692c4f4ab85d7e2dba8ea33` |
| `fixtures/live12/03-audio.als` | Ableton Live 12.4.16 | `12.0_12402` | `5` | `4040b6fbdc6ccbf1037de4ef140a45d345e6d850732ee6e43b1be572ed9f6864` |

Referenced audio files: seven references under
`fixtures/Samples/ConverterTest-20261203/` via relative paths `../Samples/...`;
none missing. Source hashes were unchanged after conversion.

## Features present

- 8 tracks, 8 scenes, 7 audio clips (3 session, 3 arrangement, 1 take lane),
  21 warp markers.
- 4 arrangement/take-lane clips, 11 locators, 2 automation envelopes.
- 2 native devices, 7 sample references, 8 routing entries.

## Conversion

Command:

```bash
uv run livebridge convert fixtures/live13/03-audio.als \
  -o fixtures/live13/03-audio_Live12.als --overwrite \
  --target-template fixtures/live12/03-audio.als \
  --report reports/03-audio-conversion
```

Output:

- `fixtures/live13/03-audio_Live12.als`
- SHA-256: `89bcff1bcacfa251eb9fa419cf43501b9833586d117c9ccfad81b82c31749811`
- Size: 18644 bytes
- Source hash unchanged: yes

## Applied rules

| Rule | Changes | Purpose | Risk |
| --- | ---: | --- | --- |
| `LB001` | 4 | Root version metadata | SAFE |
| `LB002` | 3 | Overwrite protection value | WARNING |
| `LB003` | 7 | Remove Live 13 view state | SAFE |
| `LB004` | 1 | Add target view state count | SAFE |
| `LB005` | 171 | Remove default `MacroMappingMode` | SAFE |
| `LB006` | 10 | Remove unreferenced track `Pointee` | SAFE |
| `LB007` | 8 | Remove `SavedPlaying*` from non-project tracks | SAFE |
| `LB008` | 2 | Remove `EffectiveFreeze=false` | SAFE |
| `LB009` | 2 | Remove empty return `MainSequencer` | SAFE |
| `LB010` | 16 | Remove empty return freeze slots | SAFE |
| `LB011` | 1 | Remove empty `AraArchives` | SAFE |
| `LB012` | 3 | Remove inactive GroovePool clip features | SAFE |
| `LB017` | 21 | Remove empty per-clip ARA metadata | SAFE |
| `LB018` | 7 | Remove `SampleRef/DefaultChannelCount` | WARNING |
| `LB019` | 7 | Remove sentinel `AraCloneSrcPersistentId` | SAFE |
| `LB016` | 169 | Restore parameter range metadata | WARNING |

New rules evidenced by this project: `LB017`, `LB018`, `LB019`.

## Structural verification

Comparison of converted file against the Live 12 target:

| Metric | Result |
| --- | ---: |
| Added elements | 0 |
| Removed elements | 0 |
| Nesting changes | 0 |
| Non-volatile schema changes | 0 |
| Volatile attribute changes | 89 |

Unclassified attribute changes: none.

## Semantic verification

Command:

```bash
uv run livebridge verify fixtures/live13/03-audio.als \
  fixtures/live13/03-audio_Live12.als
```

Result: **PASS**

| Metric | Source | Converted |
| --- | ---: | ---: |
| Tracks | 8 | 8 |
| Scenes | 8 | 8 |
| MIDI clips / notes | 0 / 0 | 0 / 0 |
| Audio clips | 7 | 7 |
| Warp markers | 21 | 21 |
| Arrangement clips | 4 | 4 |
| Locators | 11 | 11 |
| Automation envelopes | 2 | 2 |
| Devices / plugin devices | 2 / 0 | 2 / 0 |
| Routing entries | 8 | 8 |
| Sample references | 7 | 7 |
| Tempo / time signature | 120 / id 201 | 120 / id 201 |

## Manual Live 12 verification

| Check | Result |
| --- | --- |
| Opens without error or repair prompt | NOT CHECKED |
| Tracks and clips present | NOT CHECKED |
| Audio playback | NOT CHECKED |
| Warp markers and warp mode | NOT CHECKED |
| Device parameters | NOT CHECKED |
| Plugin loads and state | NOT APPLICABLE (no plugins) |
| Automation | NOT CHECKED |
| Routing | NOT CHECKED |
| Save and reopen | NOT CHECKED |

Notes: sample paths are relative; the converted file stays next to the source
so the relative references still resolve in this repository layout.

## Live 12 re-save comparison

Saved copy: NOT CHECKED

## Open issues

- Manual Live 12 open/save/reopen and audio playback verification is pending.
- `LB018` removes sample metadata; confirm that Live 12 relinks and warps
  correctly.

## Missing evidence

- Manual Live 12 verification with the real samples.

## LiveMCP A/B check (2026-12-07)

The converted file and the Live 12 reference were opened in Ableton Live
12.4.16 through LiveMCP. Semantic snapshots of tracks, session/arrangement
clips, take lanes, MIDI notes, devices/parameters, routing, groups, returns,
tempo, scenes and locators match with zero structural and zero parameter
differences. Audible playback, warp markers, automation envelopes, plugin
presets, save/reopen and audio export remain manual checks. See
`docs/mcp-integration.md`.

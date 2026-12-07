# Compatibility report — `06-automation`

Date: `2026-12-07`

Status: `automated + MCP A/B; manual pending`

This report records evidence for one real project pair. A structural or
semantic match is not a compatibility proof. Manual Ableton verification is
listed separately.

## Fixtures

| File | Product | MinorVersion | SchemaChangeCount | SHA-256 (compressed) |
| --- | --- | --- | --- | --- |
| `fixtures/live13/06-automation.als` | Ableton Live 13.0b28 | `13.0_13014` | `1` | `ad9648218426b816d8c863e505c8a61f9cff528f0848c2ef09529d31cc7bb459` |
| `fixtures/live12/06-automation.als` | Ableton Live 12.4.16 | `12.0_12402` | `5` | `3923764e55b1e7d69126bbc54fd03283c927c1cc294740a632b279f9d4d4b6e8` |

Referenced audio files: four references via `../Samples/...`; none missing.

## Features present

- 6 tracks, 8 scenes, 2 MIDI clips with 16 notes, 4 audio clips, 12 warp
  markers, 3 arrangement clips.
- 7 automation envelopes (device, mixer, plugin and tempo-related).
- AU Little AlterBoy, VST3 Massive X, VST3 UADx Brigade Chorus and one Max for
  Live `MxDeviceAudioEffect`.
- Tempo 114 BPM, 4/4, 6 routing entries, 4 sample references.

## Conversion

```bash
uv run livebridge convert fixtures/live13/06-automation.als \
  -o fixtures/live13/06-automation_Live12.als --overwrite \
  --target-template fixtures/live12/06-automation.als \
  --report reports/06-automation-conversion
```

Output:

- `fixtures/live13/06-automation_Live12.als`
- SHA-256: `01363f609c8d1f919fc9d1b9ed24ada7287a5c03190c10acd4788a7c8a6159c3`
- Size: 77973 bytes
- Source hash unchanged: yes

## Applied rules

| Rule | Changes | Purpose | Risk |
| --- | ---: | --- | --- |
| `LB001` | 4 | Root version metadata | SAFE |
| `LB002` | 7 | Overwrite protection value | WARNING |
| `LB003` | 7 | Remove Live 13 view state | SAFE |
| `LB004` | 1 | Add target view state count | SAFE |
| `LB005` | 683 | Remove default `MacroMappingMode` | SAFE |
| `LB006` | 8 | Remove unreferenced track `Pointee` | SAFE |
| `LB007` | 8 | Remove `SavedPlaying*` from non-project tracks | SAFE |
| `LB008` | 2 | Remove `EffectiveFreeze=false` | SAFE |
| `LB009` | 2 | Remove empty return `MainSequencer` | SAFE |
| `LB010` | 16 | Remove empty return freeze slots | SAFE |
| `LB011` | 1 | Remove empty `AraArchives` | SAFE |
| `LB012` | 3 | Remove inactive GroovePool clip features | SAFE |
| `LB013` | 6 | Remove inactive project clip features | SAFE |
| `LB017` | 12 | Remove empty per-clip ARA metadata | SAFE |
| `LB018` | 4 | Remove `SampleRef/DefaultChannelCount` | WARNING |
| `LB019` | 4 | Remove sentinel `AraCloneSrcPersistentId` | SAFE |
| `LB021` | 3 | Convert `PowerMacroMappingCurve` to range | WARNING |
| `LB016` | 549 | Restore parameter range metadata | WARNING |

New rules evidenced by this project: `LB021` (shared with `05-plugins`).

## Structural verification

Comparison of converted file against the Live 12 target:

| Metric | Result |
| --- | ---: |
| Added elements | 0 |
| Removed elements | 0 |
| Nesting changes | 0 |
| Non-volatile schema changes | 1 |
| Volatile attribute changes | 92 |

Remaining schema-level residual and its classification:

- `Buffer` ×1 → **plugin state change** (medium confidence). The decoded AU
  preset plist differs in its opaque `data` payload (3 of 68 bytes). LiveBridge
  preserves the Live 13 payload and does not interpret or rewrite it.

## Semantic verification

```bash
uv run livebridge verify fixtures/live13/06-automation.als \
  fixtures/live13/06-automation_Live12.als
```

Result: **PASS**

| Metric | Source | Converted |
| --- | ---: | ---: |
| Tracks | 6 | 6 |
| Scenes | 8 | 8 |
| MIDI clips / notes | 2 / 16 | 2 / 16 |
| Audio clips | 4 | 4 |
| Warp markers | 12 | 12 |
| Arrangement clips | 3 | 3 |
| Locators | 0 | 0 |
| Automation envelopes | 7 | 7 |
| Devices / plugin devices | 6 / 3 | 6 / 3 |
| Routing entries | 6 | 6 |
| Sample references | 4 | 4 |
| Tempo / time signature | 114 / id 201 | 114 / id 201 |

## Manual Live 12 verification

| Check | Result |
| --- | --- |
| Opens without error or repair prompt | NOT CHECKED |
| Tracks and clips present | NOT CHECKED |
| Audio playback | NOT CHECKED |
| Warp markers and warp mode | NOT CHECKED |
| Device parameters | NOT CHECKED |
| Plugin loads and state | NOT CHECKED |
| Automation (7 envelopes) | NOT CHECKED |
| Routing | NOT CHECKED |
| Save and reopen | NOT CHECKED |

Notes: all seven automation envelopes must be checked visually, especially
plugin-parameter and tempo automation.

## Live 12 re-save comparison

Saved copy: NOT CHECKED

## Open issues

- The AU preset payload is not rewritten; confirm that Little AlterBoy restores
  its preset.
- Automation lanes are only verified structurally, not visually.

## Missing evidence

- Manual Live 12 verification including a visual automation-lane check.
- A fixture for automation of Live 13-only parameters with no Live 12 mapping.

## LiveMCP A/B check (2026-12-07)

The converted file and the Live 12 reference were opened in Ableton Live
12.4.16 through LiveMCP. Semantic snapshots of tracks, session/arrangement
clips, take lanes, MIDI notes, devices/parameters, routing, groups, returns,
tempo, scenes and locators match with zero structural and zero parameter
differences. The AU preset `Buffer` residual from the XML comparison is not
exposed by LiveMCP and remains manual. Audible playback, warp markers,
automation envelopes, plugin presets, save/reopen and audio export remain
manual checks. See `docs/mcp-integration.md`.

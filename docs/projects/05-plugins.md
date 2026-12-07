# Compatibility report — `05-plugins`

Date: `2026-12-07`

Status: `automated + MCP A/B; manual pending`

This report records evidence for one real project pair. A structural or
semantic match is not a compatibility proof. Manual Ableton verification is
listed separately.

## Fixtures

| File | Product | MinorVersion | SchemaChangeCount | SHA-256 (compressed) |
| --- | --- | --- | --- | --- |
| `fixtures/live13/05-plugins.als` | Ableton Live 13.0b28 | `13.0_13014` | `1` | `99373e8b7ad89da1b0d2aaf127a377880f5b11f5681b843eec7394b4f3002991` |
| `fixtures/live12/05-plugins.als` | Ableton Live 12.4.16 | `12.0_12402` | `5` | `2c25e79a192059219d487e5667e5e214a808cc0cf34b845b8550bd96f5bb297c` |

Referenced audio files: four references via `../Samples/...`; none missing.

## Features present

- 6 tracks, 8 scenes, 2 MIDI clips with 16 notes, 4 audio clips, 12 warp
  markers, 3 arrangement clips.
- AU Little AlterBoy, VST3 Massive X, VST3 UADx Brigade Chorus and one Max for
  Live `MxDeviceAudioEffect`; 3 input plugin slots.
- 2 automation envelopes, 6 routing entries, 4 sample references.
- Tempo 120 BPM, 4/4.

## Conversion

```bash
uv run livebridge convert fixtures/live13/05-plugins.als \
  -o fixtures/live13/05-plugins_Live12.als --overwrite \
  --target-template fixtures/live12/05-plugins.als \
  --report reports/05-plugins-conversion
```

Output:

- `fixtures/live13/05-plugins_Live12.als`
- SHA-256: `3e02dba6ebb95a651208f279191bb924efec73d10a1dd87d42d615e711d0f22e`
- Size: 76154 bytes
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
| `LB024` | 3 | Restore `TakeId` from template | WARNING |
| `LB016` | 549 | Restore parameter range metadata | WARNING |

New rules evidenced by this project: `LB021`.

## Structural verification

Comparison of converted file against the Live 12 target:

| Metric | Result |
| --- | ---: |
| Added elements | 0 |
| Removed elements | 0 |
| Nesting changes | 0 |
| Non-volatile schema changes | 5 |
| Volatile attribute changes | 97 |

Remaining schema-level residuals and their classification:

- `SamplesToAutoWarp` ×2 → **real parameter change**. The Live 12 target has
  `1`, the Live 13 source has `0`. This changes clip warp behaviour, so the
  source value is preserved.
- `Manual` ×2 on `PluginFloatParameter` → **rounding** (medium confidence).
  The differences are `0.299987793` vs `0.3000000119` (1.22e-5) and
  `0.6999816895` vs `0.6999999881` (1.83e-5), both below the documented
  `1e-4` tolerance. The musical impact is unverified and the values are not
  rewritten.
- `Blob` ×1 → **harmless serialization** (high confidence). The decoded Max
  for Live JSON payloads are semantically equal; only the number formatting
  `1` vs `1.0` differs.

None of these are rewritten without evidence. The dry-run report classifies
them automatically; see `docs/milestone-4-plan.md`.

## Semantic verification

```bash
uv run livebridge verify fixtures/live13/05-plugins.als \
  fixtures/live13/05-plugins_Live12.als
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
| Automation envelopes | 2 | 2 |
| Devices / plugin devices | 6 / 3 | 6 / 3 |
| Routing entries | 6 | 6 |
| Sample references | 4 | 4 |
| Tempo / time signature | 120 / id 201 | 120 / id 201 |

## Manual Live 12 verification

| Check | Result |
| --- | --- |
| Opens without error or repair prompt | NOT CHECKED |
| Tracks and clips present | NOT CHECKED |
| Audio playback | NOT CHECKED |
| Warp markers and warp mode | NOT CHECKED |
| Device parameters | NOT CHECKED |
| Plugin loads and state | NOT CHECKED |
| Automation | NOT CHECKED |
| Routing | NOT CHECKED |
| Save and reopen | NOT CHECKED |

Notes: the three third-party plugins and the Max for Live device must be
installed in Live 12. Plugin state is opaque and may be version-dependent.

## Live 12 re-save comparison

Saved copy: NOT CHECKED

## Open issues

- Plugin preset payloads (`Blob`, AU/VST state, float precision) are not
  rewritten; verify that each plugin restores its preset.
- The two `Manual` float deltas are classified as rounding below `1e-4`, but
  their musical impact is unverified.
- `SamplesToAutoWarp` differs from the target fixture for two clips; confirm
  warp behaviour after opening.

## Missing evidence

- Manual Live 12 verification with all plugins installed.
- Evidence for a safe `SamplesToAutoWarp` mapping; none exists yet.
- A non-default macro mapping curve to verify the `LB021` strict-mode block.

## LiveMCP A/B check (2026-12-07)

The converted file and the Live 12 reference were opened in Ableton Live
12.4.16 through LiveMCP. Semantic snapshots of tracks, session/arrangement
clips, take lanes, MIDI notes, devices/parameters, routing, groups, returns,
tempo, scenes and locators match with zero structural and zero parameter
differences. The opaque `Buffer`/`Blob` payload residuals from the XML
comparison are not exposed by LiveMCP and remain manual. Audible playback,
warp markers, automation envelopes, plugin presets, save/reopen and audio
export remain manual checks. See `docs/mcp-integration.md`.

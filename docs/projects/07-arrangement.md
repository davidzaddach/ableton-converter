# Compatibility report — `07-arrangement`

Date: `2026-12-05`

Status: `automated only`

This report records evidence for one real project pair. A structural or
semantic match is not a compatibility proof. Manual Ableton verification is
listed separately.

## Fixtures

| File | Product | MinorVersion | SchemaChangeCount | SHA-256 (compressed) |
| --- | --- | --- | --- | --- |
| `fixtures/live13/07-arrangement.als` | Ableton Live 13.0b28 | `13.0_13014` | `1` | `ae84617fcecb55e778561b79e3fbbb5b4cbcd6cb1599760437596b6c07920a8f` |
| `fixtures/live12/07-arrangement.als` | Ableton Live 12.4.16 | `12.0_12402` | `5` | `b62540b48c221f5bed1d90e192b2920ae459da34fa816a44fda6f45ac50bace8` |

Referenced audio files: seven references via `../Samples/...`; none missing.

## Features present

- 12 tracks, 8 scenes, 2 MIDI clips with 16 notes, 4 audio clips.
- 1 arrangement clip, 11 locators, 12 warp markers.
- 4 native devices, 2 automation envelopes, 12 routing entries, 7 sample
  references.

## Conversion

```bash
uv run livebridge convert fixtures/live13/07-arrangement.als \
  -o fixtures/live13/07-arrangement_Live12.als --overwrite \
  --target-template fixtures/live12/07-arrangement.als \
  --report reports/07-arrangement-conversion
```

Output:

- `fixtures/live13/07-arrangement_Live12.als`
- SHA-256: `4fe4b4d88eebb7f44062dc9e199f3bd06b638ce37a969f3be6ccadafda665d5f`
- Size: 32704 bytes
- Source hash unchanged: yes

## Applied rules

| Rule | Changes | Purpose | Risk |
| --- | ---: | --- | --- |
| `LB001` | 4 | Root version metadata | SAFE |
| `LB002` | 5 | Overwrite protection value | WARNING |
| `LB003` | 7 | Remove Live 13 view state | SAFE |
| `LB004` | 1 | Add target view state count | SAFE |
| `LB005` | 346 | Remove default `MacroMappingMode` | SAFE |
| `LB006` | 14 | Remove unreferenced track `Pointee` | SAFE |
| `LB007` | 10 | Remove `SavedPlaying*` including `GroupTrack` | SAFE |
| `LB008` | 2 | Remove `EffectiveFreeze=false` | SAFE |
| `LB009` | 2 | Remove empty return `MainSequencer` | SAFE |
| `LB010` | 16 | Remove empty return freeze slots | SAFE |
| `LB011` | 1 | Remove empty `AraArchives` | SAFE |
| `LB012` | 3 | Remove inactive GroovePool clip features | SAFE |
| `LB013` | 12 | Remove inactive project clip features | SAFE |
| `LB015` | 6 | Rewrite Ableton resource-path prefix | WARNING |
| `LB017` | 21 | Remove empty per-clip ARA metadata | SAFE |
| `LB018` | 7 | Remove `SampleRef/DefaultChannelCount` | WARNING |
| `LB019` | 7 | Remove sentinel `AraCloneSrcPersistentId` | SAFE |
| `LB024` | 2 | Restore `TakeId` from template | WARNING |
| `LB016` | 344 | Restore parameter range metadata | WARNING |

Extended evidence: `LB007` now also covers `GroupTrack`, observed here.

## Structural verification

Comparison of converted file against the Live 12 target:

| Metric | Result |
| --- | ---: |
| Added elements | 0 |
| Removed elements | 0 |
| Nesting changes | 0 |
| Non-volatile schema changes | 0 |
| Volatile attribute changes | 101 |

`HighlightedTrackIndex` (7 vs 6) is classified as volatile UI state and is
listed under volatile changes, not as a schema difference. Unclassified
attribute changes: none.

## Semantic verification

```bash
uv run livebridge verify fixtures/live13/07-arrangement.als \
  fixtures/live13/07-arrangement_Live12.als
```

Result: **PASS**

| Metric | Source | Converted |
| --- | ---: | ---: |
| Tracks | 12 | 12 |
| Scenes | 8 | 8 |
| MIDI clips / notes | 2 / 16 | 2 / 16 |
| Audio clips | 4 | 4 |
| Warp markers | 12 | 12 |
| Arrangement clips | 1 | 1 |
| Locators | 11 | 11 |
| Automation envelopes | 2 | 2 |
| Devices / plugin devices | 4 / 0 | 4 / 0 |
| Routing entries | 12 | 12 |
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

Notes: check that the arrangement clip sits at the same timeline position,
that all 11 locators are present and that the group track still groups its
children.

## Live 12 re-save comparison

Saved copy: NOT CHECKED

## Open issues

- Manual verification of arrangement position, locators and group-track
  fan-out is pending.

## Missing evidence

- Manual Live 12 verification.
- A fixture with take lanes that are actually populated, to validate `TakeId`
  and take-lane handling beyond the current empty lanes.

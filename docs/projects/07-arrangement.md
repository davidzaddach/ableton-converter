# Compatibility report — `07-arrangement`

Date: `2026-12-07` (MCP A/B check); fixtures captured `2026-12-03`.

Status: `automated + MCP A/B; partial manual`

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

- 12 tracks, 8 scenes, 4 MIDI clips with 32 notes, 7 audio clips
  (3 session, 3 arrangement, 1 take lane), 21 warp markers.
- 6 arrangement/take-lane clips, 11 locators.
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
| MIDI clips / notes | 4 / 32 | 4 / 32 |
| Audio clips | 7 | 7 |
| Warp markers | 21 | 21 |
| Arrangement clips | 6 | 6 |
| Locators | 11 | 11 |
| Automation envelopes | 2 | 2 |
| Devices / plugin devices | 4 / 0 | 4 / 0 |
| Routing entries | 12 | 12 |
| Sample references | 7 | 7 |
| Tempo / time signature | 120 / id 201 | 120 / id 201 |

## Manual Live 12 verification

| Check | Result |
| --- | --- |
| Opens without error or repair prompt | PASS |
| Tracks and clips present | PASS |
| Audio playback | NOT CHECKED |
| Warp markers and warp mode | NOT CHECKED |
| Device parameters | NOT CHECKED |
| Plugin loads and state | NOT APPLICABLE (no plugins) |
| Automation | NOT CHECKED |
| Routing | NOT CHECKED |
| Save and reopen | NOT CHECKED |

Notes: the converted file and `fixtures/live12/07-arrangement.als` were opened
side by side in Live 12.4.16 and show the same clips. LiveMCP confirmed the
loaded converted file reports 3 session audio clips, 3 arrangement audio clips
and 1 take-lane audio clip (`tone-2s-mono`, 4–8). `pulse-4s-stereo` sits at
0–8, `texture-6s-stereo` at 12–17 and the arrangement `tone-2s-mono` clip at
4–7. An initial report of "fewer audio clips" was traced to different
viewport/scroll positions, not to missing project data.

## Content snapshot coverage fix (2026-12-06)

`content._clip_kind` only classified clips inside `ArrangementClipsListWrapper`
as arrangement clips. All observed Live 12/13 files keep arrangement clips in
`MainSequencer/Sample/ArrangerAutomation/Events` (audio) and
`MainSequencer/ClipTimeable/ArrangerAutomation/Events` (MIDI); the wrapper is
present but empty. Those clips were classified as session clips without a
`ClipSlot` index and silently dropped, so `verify` counted 4 instead of 7 audio
clips for `07-arrangement` and could not detect a lost arrangement clip.

Fix: classify clips by the `ArrangerAutomation` ancestor as well, keep take
lanes and GroovePool precedence, and skip non-project containers in
`_arrangement_clips`. Regression tests:
`tests/test_content.py::test_snapshot_counts_arrangement_and_take_lane_clips`,
`::test_detects_removed_arrangement_clip`, plus the `07-arrangement` pair in the
source/target equality and conversion preservation tests.

## Live 12 re-save comparison

Saved copy: NOT CHECKED

## Open issues

- Manual verification of playback, warp markers, device parameters,
  automation, routing, arrangement position, locators and group-track fan-out
  is pending.
- The re-saved file comparison remains unchecked.
- Snapshot counts in older reports were corrected on 2026-12-06; the numbers
  in this report now include arrangement and take-lane clips.

## Missing evidence

- Manual verification of playback, warp/device/automation/routing state and a
  Live 12 save/reopen cycle.
- A fixture with several populated take lanes and edited comps, to validate
  `TakeId` handling beyond the single take lane in this project.

## LiveMCP A/B check (2026-12-07)

The converted file and the Live 12 reference were opened in Ableton Live
12.4.16 through LiveMCP. Semantic snapshots match with zero structural and zero
parameter differences: 5 session clips, 5 arrangement clips, 1 take-lane clip,
16 session MIDI notes, 11 locators, 2 return tracks and all native devices.
Nine of ten regular tracks are fully snapshotted; the group track is partial
because `get_track_info` reads `track.arm`, which group tracks do not expose.
Audible playback, warp markers, arrangement automation, group fan-out,
save/reopen and audio export remain manual checks. See
`docs/mcp-integration.md`.

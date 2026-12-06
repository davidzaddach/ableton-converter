# Manual Live 12 verification matrix

Date: `2026-12-06`

Status: automated checks pass for all seven fixture pairs. Manual Live 12
verification is complete only for `01-empty` and `02-midi`; `07-arrangement`
is partially verified (clip presence only). Everything else is still **open**.
This matrix separates automated evidence from actual Ableton compatibility. A
passing test or a structural match is not proof that Live 12 opens or preserves
a project.

## How to reproduce the automated part

```bash
uv run pytest -q
uv run python -m livebridge dry-run fixtures/live13/<project>.als \
  --target-template fixtures/live12/<project>.als
uv run python -m livebridge convert fixtures/live13/<project>.als \
  --target-template fixtures/live12/<project>.als
uv run python -m livebridge verify fixtures/live13/<project>.als \
  fixtures/live13/<project>_Live12.als
```

The dry run writes `<project>.livebridge-report.{json,md}` next to the source
and never creates an `.als` file. `convert` writes `<project>_Live12.als` next
to the source, which keeps relative `../Samples/...` references intact.

## Matrix

Legend: **PASS** = checked manually in Live 12, **OPEN** = not checked,
**N/A** = feature is not present or not applicable.

| Project | Key features | Automated | Open | Playback | Audio/MIDI content | Devices/plugins | Automation | Routing | Save/reopen | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01-empty` | Empty project | PASS | PASS | N/A | N/A | N/A | N/A | N/A | PASS | Re-save has zero non-volatile differences. |
| `02-midi` | MIDI clip, 8 notes, instrument | PASS | PASS | PASS | PASS | PASS | OPEN | N/A | PASS | Notes and playback verified. Automation lanes not visually checked. |
| `03-audio` | 7 audio clips, 21 warp markers, 7 samples, 4 arrangement clips, 11 locators | PASS | OPEN | OPEN | OPEN | OPEN (2 native) | OPEN (2) | OPEN (8) | OPEN | Check warp markers, clip gain/fades and relative samples. |
| `04-devices` | 6 MIDI clips/48 notes, 10 native devices, racks, ChainSelector, sidechain | PASS | OPEN | OPEN | OPEN | OPEN (10 native) | OPEN (2) | OPEN (7) | OPEN | Check Drum/Instrument racks, macros 1–16, chain selection and sidechain. |
| `05-plugins` | VST3 Massive X, VST3 UADx, AU Little AlterBoy, Max device | PASS | OPEN | OPEN | OPEN | OPEN (3 plugins + 1 Max) | OPEN (2) | OPEN (6) | OPEN | Plugins must be installed. Verify preset state and the `SamplesToAutoWarp` clips. |
| `06-automation` | 7 automation envelopes, AU/VST3/Max devices | PASS | OPEN | OPEN | OPEN | OPEN (3 plugins + 1 Max) | OPEN (7) | OPEN (6) | OPEN | Visually compare all seven envelopes; check Little AlterBoy preset. |
| `07-arrangement` | 4 MIDI/7 audio clips, take lane, 6 arrangement clips, 11 locators, 21 warp markers | PASS | PASS | OPEN | PASS | OPEN (4 native) | OPEN (2) | OPEN (12) | OPEN | Converted file and Live 12 reference show identical clips; LiveMCP confirms 3 session + 3 arrangement + 1 take-lane audio clip. Playback/warp/automation/routing pending. |

## Manual checklist per project

Record one line per project in `docs/verification-log.md` when checked.

1. Open the converted `_Live12.als` without a repair or upgrade prompt.
2. Confirm track count, names, colors and grouping.
3. Play every session and arrangement clip; confirm audio and MIDI output.
4. Confirm MIDI notes, velocities, clip loop/start/end and warp markers.
5. Open every native device, plugin and Max device; confirm preset/state.
6. Inspect automation envelopes, breakpoints and target parameters.
7. Confirm audio/MIDI input/output routing, sends, group routing and sidechain.
8. Save a copy under a new name, close and reopen it.
9. Compare the re-save with the converted file; record any new differences.
10. Note missing plugins, samples or content explicitly.

## Known limitations

- `03`..`07` are automated-only; their manual checks are mandatory before any
  compatibility claim.
- `05`/`06` contain opaque plugin payload residuals. They are preserved from
  Live 13 and cannot be validated without the actual plugins.
- The `02-midi` automation lanes are still not visually confirmed.
- The `Pattern`/`PatternLength` changes after a Live 12 re-save remain
  unexplained.
- `03`–`07` fixtures do not contain a real Melodyne/ARA edit, a comped take
  result with multiple active takes, or active Live 13 step-sequencer data.
  Those paths are covered by strict-mode tests using injected feature states,
  not by a real production project.

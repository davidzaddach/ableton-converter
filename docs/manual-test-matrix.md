# Manual Live 12 verification matrix

Date: `2026-12-07`

Status: automated checks pass for all seven fixture pairs. Manual Live 12
verification is complete only for `01-empty` and `02-midi`; `07-arrangement`
is partially verified (clip presence only). Everything else is still **open**.
An additional MCP layer now opens every reference and converted project in
Live 12 and compares semantic snapshots; this does not replace listening,
visual inspection, warp checks or a save/reopen cycle.

## How to reproduce the automated part

```bash
uv run pytest -q
uv run python -m livebridge dry-run fixtures/live13/<project>.als \
  --target-template fixtures/live12/<project>.als
uv run python -m livebridge convert fixtures/live13/<project>.als \
  --target-template fixtures/live12/<project>.als
uv run python -m livebridge verify fixtures/live13/<project>.als \
  fixtures/live13/<project>_Live12.als

# optional, requires Ableton Live 12 and the LiveMCP remote script
LIVEBRIDGE_MCP_TESTS=1 uv run pytest -o addopts="" tests/integration -q
```

The dry run writes `<project>.livebridge-report.{json,md}` next to the source
and never creates an `.als` file. `convert` writes `<project>_Live12.als` next
to the source, which keeps relative `../Samples/...` references intact. The MCP
run opens only temporary copies and writes its reports to the git-ignored
`reports/livemcp/` directory.

## MCP integration matrix

`MCP verified` means the LiveMCP snapshots of the copied Live 12 reference and
the converted project have zero structural differences after ignoring volatile
fields and applying a `1e-4` float tolerance. `Playback` is transport-only:
LiveMCP observed start and stop, but no audio content was recorded. `Save/Reopen`
cannot be automated because the installed LiveMCP has no save handler.

| Project | XML validated | Semantic validation passed | Ableton loaded successfully | MCP verified | Playback verified | Save/Reopen verified | Manual verification required |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `01-empty` | PASS | PASS | PASS | PASS | TRANSPORT ONLY | NOT POSSIBLE | YES |
| `02-midi` | PASS | PASS | PASS | PASS | TRANSPORT ONLY | NOT POSSIBLE | YES |
| `03-audio` | PASS | PASS | PASS | PASS | TRANSPORT ONLY | NOT POSSIBLE | YES |
| `04-devices` | PASS | PASS | PASS | PASS | TRANSPORT ONLY | NOT POSSIBLE | YES |
| `05-plugins` | PASS | PASS | PASS | PASS | TRANSPORT ONLY | NOT POSSIBLE | YES |
| `06-automation` | PASS | PASS | PASS | PASS | TRANSPORT ONLY | NOT POSSIBLE | YES |
| `07-arrangement` | PASS | PASS | PASS | PASS | TRANSPORT ONLY | NOT POSSIBLE | YES |

Notes:

- All seven comparisons had `0` structural and `0` parameter differences.
- `07-arrangement` snapshots 9 of 10 regular tracks completely. The group track
  is partial because `get_track_info` reads `track.arm`, which group tracks do
  not expose; group name, group state, routing, freeze state, slots and take
  lanes are still compared.
- The installed LiveMCP cannot read warp markers, arrangement automation,
  arrangement MIDI notes or arrangement sample paths; these remain
  XML-validated only.
- The installed LiveMCP cannot export WAV, so no automated audio null test was
  performed. Audio playback must still be checked by ear.

See `docs/mcp-integration.md` for the capability probe, architecture and report
format.

## macOS alpha app

`scripts/build_app.sh` builds `dist/LiveBridge.app`, a local alpha shell around
the same Python engine. It adds drag & drop, batch dry runs, reports and an
"Open in Live 12" action, but it does **not** automate any of the manual checks
in this document. The app is ad-hoc signed, not notarized and marked ALPHA.
See `docs/macos-alpha.md`.

The app contract is covered by automated tests:

- `tests/test_app_contract.py` uses real fixtures to verify dry-run JSON,
  unique output names and untouched source files without a Live 12 template.
- `tests/test_macos_app.py` (opt-in, `LIVEBRIDGE_APP_TESTS=1`) builds the
  bundle, runs the headless engine self-test and performs a dry run plus strict
  conversion through the same worker the UI uses, on a disposable copy.


## Manual matrix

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

- `03`..`07` pass automated XML and LiveMCP A/B checks, but audible playback,
  warp markers, arrangement automation, plugin presets and save/reopen still
  require manual checks before any compatibility claim.
- `05`/`06` contain opaque plugin payload residuals. They are preserved from
  Live 13 and cannot be validated without the actual plugins.
- The `02-midi` automation lanes are still not visually confirmed.
- The `Pattern`/`PatternLength` changes after a Live 12 re-save remain
  unexplained.
- `03`–`07` fixtures do not contain a real Melodyne/ARA edit, a comped take
  result with multiple active takes, or active Live 13 step-sequencer data.
  Those paths are covered by strict-mode tests using injected feature states,
  not by a real production project.

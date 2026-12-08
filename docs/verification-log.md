# Verification log

Automated results are recorded here separately from manual Ableton
verification. A structural match is not a compatibility proof.

## 2026-12-03 — automated conversion of `01-empty`

Commands:

```bash
uv sync
uv run pytest -q
uv run livebridge convert fixtures/live13/01-empty.als \
  --target-template fixtures/live12/01-empty.als \
  --report reports/01-empty-conversion
uv run livebridge compare fixtures/live12/01-empty.als \
  fixtures/live13/01-empty_Live12.als --json
```

Results:

- Test suite: 40 passed.
- Source SHA-256 (compressed, unchanged):
  `b86d0c76ec88678b6a9eb9a8977b56d904b66d2fc2100b5485e6a2679f11bfe6`
- Output SHA-256 (compressed):
  `e369b249f6c35ca0db45128ad6a3d77c15ff861a8cfa3a444e240d4f1609dce0`
- Output root: `Ableton Live 12.4.16`, `12.0_12402`, schema `5`.
- Structural comparison against `fixtures/live12/01-empty.als`:
  - added: 0
  - removed: 0
  - nesting changes: 0
  - non-volatile schema changes: 0
  - volatile attribute changes: 88
- Validation: all checks passed.

The output file is generated locally and is not committed.

## 2026-12-03 — manual verification of `01-empty`

The user reported that `fixtures/live13/01-empty_Live12.als` opened, saved and
reopened in Ableton Live 12 without errors.

The saved copy
`fixtures/live13/01-empty_Live12neu Project/01-empty_Live12neu.als` was compared
with the converted file:

- added elements: 0
- removed elements: 0
- nesting changes: 0
- non-volatile schema changes: 0
- volatile attribute changes: 85 (83 `NamedRemoteableKeyMidi` ids and
  `ClientSize` geometry)

This is a positive manual result for one empty project. It is not a general
compatibility proof.

## 2026-12-03 — automated check of `02-midi`

Commands:

```bash
uv run pytest -q
uv run livebridge convert fixtures/live13/02-midi.als \
  --target-template fixtures/live12/02-midi.als \
  --report reports/02-midi-conversion
uv run livebridge verify fixtures/live13/02-midi.als \
  fixtures/live13/02-midi_Live12.als
uv run livebridge compare fixtures/live12/02-midi.als \
  fixtures/live13/02-midi_Live12.als --json
```

Results:

- Test suite: 53 passed.
- Source SHA-256 unchanged:
  `87c95e3ded39eb4cefc0006feed32a25ad8d06c19ab6ad44d63399f3e55a3930`
- Output SHA-256 (compressed):
  `d1686c092c947411ae21899f388f6ea154896f94f1fdc59912ace9863a522ebb`
- Content verification: PASS, zero differences.
  - 3 tracks, 8 scenes, 1 MIDI clip, 4 MIDI notes
  - pitches 60/64/67/72, velocities 100/90/110/100, durations 0.75
  - tempo 120, time signature 4/4
  - 2 automation envelopes
  - 0 audio clips, 0 sample references, 0 warp markers
- Structural comparison against the target fixture:
  - added: 0
  - removed: 0
  - nesting changes: 0
  - non-volatile schema changes: 0
  - volatile attribute changes: 88
- Validation: all checks passed, including `content_preservation`.

## 2026-12-03 — manual verification of `02-midi`

The user opened `fixtures/live13/02-midi_Live12.als` in Ableton Live 12 and
reported:

| Check | Result |
| --- | --- |
| Project opens without an error message | PASS |
| All MIDI notes are present | PASS |
| Instrument and MIDI playback work | PASS |
| Automation is present | **NOT VERIFIED** (not checked) |
| Project can be saved | PASS |
| Saved project can be reopened | PASS |

Automation was verified automatically (2 envelopes: tempo target 8, time
signature target 10), but not visually confirmed in Live 12. The automation
lanes may be collapsed in the clip view. This remains an open manual check.

The Live 12 re-save
`fixtures/live13/02-midi_Live12neu Project/02-midi_Live12neu.als`
(SHA-256 `243a8c08...`) was compared with the converted file:

- added elements: 0
- removed elements: 0
- nesting changes: 0
- attribute changes: 115
- classified volatile: 111
- unclassified: 4 (`TakeId`, `PatternLength`, `Selection`, `Pattern`)
- semantic content check against the source: PASS, zero differences
- element count identical: 3918 / 3918

The four unclassified changes are reviewed in
[volatile-attribute-audit.md](volatile-attribute-audit.md). In particular,
Live 12 rewrites `PatternLength` `8 → 7` and `Pattern` `14 → 7.82352924` on
save. This may indicate that some Live 13 note-generator values are not fully
representable in Live 12 and needs separate investigation before those
attributes can be called volatile.

## Automated verification — `03-audio` .. `07-arrangement` (2026-12-05)

Each pair was converted with its matching Live 12 fixture as
`--target-template`, then checked with `livebridge verify` and
`livebridge compare`.

| Project | Convert | Verify | Schema residuals | Volatile changes |
| --- | --- | --- | ---: | ---: |
| `03-audio` | PASS | PASS | 0 | 89 |
| `04-devices` | PASS | PASS | 0 | 100 |
| `05-plugins` | PASS | PASS | 5 | 97 |
| `06-automation` | PASS | PASS | 1 | 92 |
| `07-arrangement` | PASS | PASS | 0 | 101 |

Residuals are limited to opaque plugin payloads, two plugin float values and
`SamplesToAutoWarp`; no structural or semantic content difference remains.
Reports: [03-audio](projects/03-audio.md), [04-devices](projects/04-devices.md),
[05-plugins](projects/05-plugins.md),
[06-automation](projects/06-automation.md),
[07-arrangement](projects/07-arrangement.md).

Rule changes in this round: added `LB017`–`LB024`, extended `LB007` to
`GroupTrack`, removed the unsound universal `LB014` `TakeId` mapping, and
classified `HighlightedTrackIndex` as volatile UI state.

Tests: `uv run pytest -q` → **108 passed** (77 previous + 31 Milestone 4).

## 2026-12-06 — Milestone 4 dry-run and residual audit

Commands:

```bash
uv run pytest -q
uv run python -m livebridge dry-run fixtures/live13/<project>.als \
  --target-template fixtures/live12/<project>.als
```

Results:

- All seven fixture pairs report `STRICT READY`.
- Dry-run reports are written next to each source as
  `<project>.livebridge-report.{json,md}`; no `.als` output is created.
- Source hashes are unchanged.
- Residuals in `05-plugins`:
  - `SamplesToAutoWarp` ×2: real parameter change (preserved);
  - `Manual` ×2: float deltas `1.22e-5` and `1.83e-5`, classified rounding
    below `1e-4` with unverified musical impact;
  - `Blob` ×1: decoded JSON equal, harmless serialization.
- Residual in `06-automation`:
  - `Buffer` ×1: decoded AU preset payload differs, classified plugin state
    change and preserved.
- Template independence: `LB024` copies no `TakeId` unless the whole track and
  clip layout corresponds; `LB016` requires matching device/plugin identity.
- Strict mode now blocks on every analyzer error.

## Pending — manual verification of `03`..`07`

1. Open each converted `_Live12.als` in Live 12.
2. Check tracks, clips, audio playback, warp markers, devices, plugin presets,
   automation, routing, arrangement and locators.
3. Save a copy under a new name, reopen it and record the result.
4. Add the result to the matching `docs/projects/*.md` report.

## Pending — automation check for `02-midi`

1. Open `fixtures/live13/02-midi_Live12.als` in Live 12.
2. Unfold the tempo and time-signature automation lanes.
3. Confirm both envelopes and their breakpoints.
4. Record the result here.


## 2026-12-06 — `07-arrangement` clip-loss report and snapshot coverage

Reported symptom: the converted `07-arrangement_Live12.als` appeared to show
fewer audio clips in Live 12 than the source project.

Investigation:

- XML: source, converted output and the Live 12 reference fixture all contain
  the same 7 `AudioClip` elements (3 session, 3 arrangement, 1 take lane),
  4 project `MidiClip` elements and one take lane.
- Live 12.4.16 (LiveMCP): both the converted file and
  `fixtures/live12/07-arrangement.als` report the same clips:
  `pulse-4s-stereo` 0–8 and `texture-6s-stereo` 12–17, `tone-2s-mono` 4–7
  plus the take-lane clip at 4–8. Session slots match as well.
- The user confirmed that both files look identical in Live 12; the original
  impression came from different viewport/scroll positions.
- No conversion defect was found, so no `_Live12_v2.als` file was produced.

Real defect found while investigating: `content._clip_kind` treated clips
inside `ArrangerAutomation` as session clips. Because those clips have no
`ClipSlot` index, they were dropped from the content snapshot. `verify`
therefore reported only 4 of 7 audio clips and could not detect a lost
arrangement clip.

Fix and tests:

- `_clip_kind` now classifies clips below `ArrangerAutomation` as arrangement
  clips while keeping take-lane and GroovePool precedence.
- `_arrangement_clips` skips clips in `FreezeSequencer`/`GroovePool`
  containers, matching the session snapshot.
- New regression tests cover the snapshot counts and the removal of an
  arrangement clip; `07-arrangement` was added to the source/target equality
  and conversion preservation pairs.

Command and result:

```bash
uv run pytest -o addopts="" -q
```

`112 passed in 11.26s`

Correction: the snapshot now reports 7 audio clips, 4 MIDI clips/32 notes,
21 warp markers and 6 arrangement/take-lane clips for `07-arrangement`. The
per-project reports and the compatibility matrix were updated accordingly.

## 2026-12-07 — automated Ableton A/B validation through LiveMCP

The installed LiveMCP remote script was probed at runtime against Ableton Live
12.4.16. Results are in `reports/livemcp/capabilities.{json,md}` (git-ignored):

- Supported: version, tracks, session clips, arrangement clips, take lanes,
  MIDI notes, clip properties/fades, devices and parameters, routing, scenes,
  locators, returns/sends, playback transport and dialog handling.
- Partial: group tracks (`get_group_info` works, `get_track_info` fails on
  `track.arm`); automation is readable only for session clip envelopes.
- Not supported: opening and saving projects, reading warp markers, reading
  arrangement automation, exporting WAV.

Architecture:

- `tests/integration/` is opt-in. The normal suite skips it
  (`LIVEBRIDGE_MCP_TESTS` not set).
- The conversion engine has no MCP import or runtime dependency.
- Every A/B run converts into a temporary directory, opens copies of the Live
  12 reference and the converted file, builds semantic snapshots, compares
  them with a `1e-4` float tolerance and quits Live.
- Save prompts on quit are answered only with "Don't Save" (button index 0,
  verified on a disposable copy). No fixture is ever written.

Commands:

```bash
uv run pytest -q
LIVEBRIDGE_MCP_TESTS=1 uv run pytest -o addopts="" tests/integration -q
```

Result of the normal suite: `112 passed, 8 skipped`.

Result of the MCP suite: `8 passed` (capability probe plus projects `01`..`07`).

Per-project results (`0` structural and `0` parameter differences for all
seven projects):

| Project | Structural | Parameter | Fully snapshotted tracks |
| --- | ---: | ---: | ---: |
| `01-empty` | 0 | 0 | 1 / 1 |
| `02-midi` | 0 | 0 | 1 / 1 |
| `03-audio` | 0 | 0 | 6 / 6 |
| `04-devices` | 0 | 0 | 5 / 5 |
| `05-plugins` | 0 | 0 | 4 / 4 |
| `06-automation` | 0 | 0 | 4 / 4 |
| `07-arrangement` | 0 | 0 | 9 / 10 |

The partial track in `07-arrangement` is the group track; devices and mixer
values are not exposed because `get_track_info` rejects group tracks.

Not covered by the MCP run: audible playback, warp markers, arrangement
automation, arrangement MIDI notes, plugin preset fidelity, save/reopen and a
WAV null test. These remain manual checks in `docs/manual-test-matrix.md`.

## 2026-12-07 — macOS alpha app

Added a local Swift/AppKit + SwiftUI shell (`apps/LiveBridgeMac/`) around the
unchanged Python engine. It supports drag & drop for arbitrary `.als` files and
folders (no matching Live 12 reference), strict-mode dry runs, batch
conversions, JSON/Markdown reports, an "Open in Live 12" action and an
always-visible alpha limitations section. The app never writes project files
itself and rejects any report whose output path equals the source.

Build and run:

```bash
scripts/build_app.sh
open dist/LiveBridge.app
```

Verification:

- `swift build` succeeds without warnings for the app target.
- `LiveBridgeMac --self-test` run from `/` discovers
  `<repo>/.venv/bin/livebridge`, reports `livebridge 0.1.0` and finds
  `/Applications/Ableton Live 12 Suite.app`.
- `--engine-smoke` on a temporary `03-audio` copy runs the same
  `EngineWorker` as the UI (dry run + strict convert) and leaves the source
  hash unchanged.
- The window was launched and visually checked; the engine log shows the
  discovered engine and version.
- A file opened through LaunchServices (`open -a LiveBridge.app <project>`)
  is buffered until the model exists and appears in the queue; this was
  verified visually after fixing the launch ordering.
- The complete LiveMCP suite was re-run after the app work: `8 passed`.

Commands and results:

```bash
uv run pytest -o addopts="" -q
# 115 passed, 11 skipped (8 LiveMCP + 3 macOS app tests are opt-in)

LIVEBRIDGE_APP_TESTS=1 uv run pytest -o addopts="" \
  tests/test_macos_app.py tests/test_app_contract.py -q
# 6 passed (3 bundle tests, 3 engine-contract tests)
```

Not verified: any real production project, ARA compatibility, plugin preset
fidelity, save/reopen, audio export, notarization or a bundled engine.

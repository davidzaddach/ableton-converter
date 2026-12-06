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


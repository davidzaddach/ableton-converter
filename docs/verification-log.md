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

## Pending — manual verification of `02-midi`

1. Open `fixtures/live13/02-midi_Live12.als` in Live 12.
2. Confirm there is no repair/upgrade prompt.
3. Check the clip, notes, velocities, tempo 120, 4/4, devices and automation.
4. Save a copy, reopen it and compare it with the converted file.
5. Record the result here, including the Live build and any warnings.

## Pending — audio fixture

No audio fixture pair is available. See
[milestone-2-compatibility-report.md](milestone-2-compatibility-report.md) for
the exact files required. Audio clips, sample references, warp markers,
arrangement clips, take lanes and locators remain unverified.

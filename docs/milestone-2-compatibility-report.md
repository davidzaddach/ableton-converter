# Milestone 2 compatibility report

Date: 2026-12-03

This report records automated evidence and the manual Live 12 verification
separately. A structural or semantic match is not a compatibility proof.

## Scope

Milestone 2 covers:

- analysis and conversion of the MIDI fixture pair,
- content verification for MIDI notes, velocities, clip positions, tempo,
  automation, arrangement, sample references and warp markers,
- regression tests for all existing rules and safety invariants,
- preparation of the converted MIDI file for manual Live 12 verification,
- manual Live 12 verification of the MIDI project.

No GUI work was performed.

## Fixtures

| Fixture | Product | MinorVersion | SchemaChangeCount | SHA-256 (compressed) |
| --- | --- | --- | --- | --- |
| `live12/01-empty.als` | Live 12.4.16 | `12.0_12402` | `5` | `06ab961b...` |
| `live13/01-empty.als` | Live 13.0b28 | `13.0_13014` | `1` | `b86d0c76...` |
| `live12/02-midi.als` | Live 12.4.16 | `12.0_12402` | `5` | `9c95b9a3...` |
| `live13/02-midi.als` | Live 13.0b28 | `13.0_13014` | `1` | `87c95e3d...` |

No audio fixture pair is present in `fixtures/`.

## MIDI content under test

`live13/02-midi.als` contains:

- 3 tracks: one `MidiTrack` (`1-Drift`, Id 12), two `ReturnTrack`
  (`A-Reverb`, `B-Delay`),
- 8 scenes, 1 session MIDI clip in scene 0,
- 4 MIDI notes with duration `0.75`:

| Note | Time | Pitch | Velocity | Off-velocity | NoteId |
| --- | ---: | ---: | ---: | ---: | ---: |
| C4 | 0 | 60 | 100 | 0 | 1 |
| E4 | 1 | 64 | 90 | 0 | 2 |
| G4 | 2 | 67 | 110 | 0 | 3 |
| C5 | 3 | 72 | 100 | 0 | 4 |

- clip range `CurrentStart=0`, `CurrentEnd=4`, loop `0..4`, loop enabled,
- tempo `120` BPM, time signature `4/4`,
- 2 automation envelopes: tempo (target id 8, value 120) and time signature
  (target id 10, value 201),
- native devices Drift, Reverb and Delay,
- no audio clips, no sample references, no warp markers, no arrangement
  clips, no take lanes and no locators.

The Live 12 target fixture contains the same musical content.

## Conversion result

Command:

```bash
uv run livebridge convert fixtures/live13/02-midi.als \
  --target-template fixtures/live12/02-midi.als \
  --report reports/02-midi-conversion
```

Output:

- `fixtures/live13/02-midi_Live12.als`
- SHA-256 (compressed):
  `d1686c092c947411ae21899f388f6ea154896f94f1fdc59912ace9863a522ebb`
- Size: 16,118 bytes
- Source SHA-256 unchanged:
  `87c95e3ded39eb4cefc0006feed32a25ad8d06c19ab6ad44d63399f3e55a3930`

Applied rules (changes):

| Rule | Changes | Purpose |
| --- | ---: | --- |
| `LB001` | 4 | Target root metadata |
| `LB002` | 4 | `OverwriteProtectionNumber` |
| `LB003` | 7 | Remove Live 13 view state |
| `LB004` | 1 | Add `ViewStateFxSlotCount` |
| `LB005` | 182 | Remove default `MacroMappingMode` |
| `LB006` | 5 | Remove unreferenced track `Pointee` |
| `LB007` | 8 | Remove `SavedPlaying*` |
| `LB008` | 2 | Remove `EffectiveFreeze=false` |
| `LB009` | 2 | Remove empty return-track `MainSequencer` |
| `LB010` | 16 | Remove empty return-track freeze slots |
| `LB011` | 1 | Remove empty `AraArchives` |
| `LB012` | 3 | Remove GroovePool clip features |
| `LB013` | 3 | Remove project-clip features |
| `LB014` | 1 | Map project-clip `TakeId` 0 to -1 |

> Superseded: the Milestone 3 fixture set showed that `TakeId` is per-clip
> state, not a version constant. `LB014` was removed and `LB024` restores the
> value from a matching template. This table documents the Milestone 2 build.
| `LB015` | 3 | Rewrite Live 13 app-resource paths |
| `LB016` | 180 | Restore parameter ranges from the Live 12 template |

No new conversion rule was added. The existing evidence-backed rules already
produce a structural and semantic match for the MIDI fixture; adding audio or
warp rules without a real audio fixture would violate the evidence policy.

## Structural verification

Comparison of the converted file against the Live 12 target fixture:

| Metric | Result |
| --- | ---: |
| Added elements | 0 |
| Removed elements | 0 |
| Nesting changes | 0 |
| Non-volatile schema changes | 0 |
| Volatile attribute changes | 88 |

The volatile changes are generated `NamedRemoteableKeyMidi` ids,
`NextPointeeId`, `ClientSize` geometry and `PreferredContentViewMode` values.

## Semantic content verification

Command:

```bash
uv run livebridge verify fixtures/live13/02-midi.als \
  fixtures/live13/02-midi_Live12.als
```

Result: **PASS**, zero differences.

| Metric | Source | Converted |
| --- | ---: | ---: |
| Tracks | 3 | 3 |
| Scenes | 8 | 8 |
| MIDI clips | 1 | 1 |
| MIDI notes | 4 | 4 |
| Audio clips | 0 | 0 |
| Warp markers | 0 | 0 |
| Arrangement clips | 0 | 0 |
| Locators | 0 | 0 |
| Automation envelopes | 2 | 2 |
| Sample references | 0 | 0 |
| Tempo | 120 | 120 |
| Time signature id | 201 | 201 |

The verification compares note pitch, time, duration, velocity, off-velocity
and note id, clip start/end/loop state, clip-local time signatures, scenes,
track identity, automation events, arrangement clips, locators, sample
references and warp state. It does not compare volatile ids or values that the
documented rules are allowed to change.

## Manual Live 12 verification of the empty project

The user reported that `fixtures/live13/01-empty_Live12.als` opened, saved and
reopened in Ableton Live 12 without errors. The saved copy
`fixtures/live13/01-empty_Live12neu Project/01-empty_Live12neu.als` was compared
with the converted file:

| Metric | Result |
| --- | ---: |
| Added elements | 0 |
| Removed elements | 0 |
| Nesting changes | 0 |
| Non-volatile schema changes | 0 |
| Volatile attribute changes | 85 |

The volatile changes are 83 `NamedRemoteableKeyMidi` ids and `ClientSize`
geometry. This supports the conversion approach for the empty project, but it
is still only one project and one Live build.

## Audio, arrangement and warp status

The current fixtures contain no audio data. Therefore the following areas are
**not verified** and no rules were derived for them:

- audio clip structure and clip gain/fades,
- sample references and relative/absolute paths,
- missing-sample handling,
- warp modes, warp markers and loop state,
- arrangement clips and take lanes/comping,
- locators and arrangement-level tempo changes.

## Required fixtures for the audio milestone

To extend LiveBridge evidence-based, the following real files are needed:

1. `fixtures/live13/03-audio.als` — saved by Live 13.0b28 (or the same beta
   build), containing at least:
   - one audio track with a session clip and an arrangement clip from the same
     sample,
   - a warped clip with at least three warp markers and a non-default warp
     mode,
   - loop on/off, clip gain, fades and transpose changes,
   - a sample reference stored inside the project folder (or a copy) so the
     file exists,
   - optionally a second audio track with a different sample rate/bit depth.
2. `fixtures/live12/03-audio.als` — the same content opened and saved by
   Ableton Live 12.4.16, used as the target reference.
3. The referenced audio files (WAV/AIFF/etc.) for local verification. They must
   not be committed.
4. Ideally the same pair also contains arrangement clips, take lanes/comping,
   locators and tempo automation, so arrangement behaviour can be verified
   without a separate fixture.

Without a matching Live 12 reference, no target structure can be derived.
Without the audio files, sample and warp verification is impossible. LiveBridge
will not create synthetic ALS files as substitutes.

## Test result

Command:

```bash
uv run pytest -q
```

Result: **60 passed** (the suite grew after the initial Milestone 2 run).

The suite covers secure reading, writer safety, structural comparison,
conversion rules, content verification, CLI behaviour and real-fixture
integration tests. Fixture tests skip cleanly when private fixtures are absent.

## Manual Live 12 verification of the MIDI project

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

The saved copy
`fixtures/live13/02-midi_Live12neu Project/02-midi_Live12neu.als`
(SHA-256 `243a8c08...`) has the same element count as the converted file
(3918). Comparison against the converted file:

| Metric | Result |
| --- | ---: |
| Added elements | 0 |
| Removed elements | 0 |
| Nesting changes | 0 |
| Attribute changes | 115 |
| Classified volatile | 111 |
| Unclassified | 4 |
| Semantic content vs source | PASS |

The four unclassified attributes are `TakeId`, `PatternLength`, `Selection`
and `Pattern`. Live 12 rewrites `PatternLength` `8 → 7` and `Pattern`
`14 → 7.82352924`; this may be a real representational limit and is documented
in [volatile-attribute-audit.md](volatile-attribute-audit.md).

## Remaining manual check

1. Open `fixtures/live13/02-midi_Live12.als` in Live 12.
2. Unfold the tempo and time-signature automation lanes.
3. Confirm both envelopes and their breakpoints.
4. Record the result in `docs/verification-log.md`.

The MIDI project is otherwise manually verified.

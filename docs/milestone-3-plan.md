# Milestone 3 plan — audio, native devices and external plugins

Date: 2026-12-03

Status: **preparation complete, waiting for real fixture pairs.**

Milestone 3 extends LiveBridge to audio content, native Ableton devices and
external plugins. It follows the same evidence policy as Milestones 1 and 2:
no rule is derived from assumptions, synthetic `.als` files or undocumented
schema guesses. No GUI work is part of this milestone.

## Goals

1. Preserve audio clip structure and all sample references.
2. Preserve warp markers, warp modes and loop/warp state.
3. Preserve native device state and parameter values.
4. Preserve external plugin and Max for Live state without interpreting it.
5. Preserve automation envelopes, breakpoints and routing.
6. Determine which attributes currently classified as volatile actually carry
   function.
7. Produce one compatibility report per real test project.
8. Re-run the full regression suite after every rule change.

## Required fixtures

Every new fixture must be a **real** project saved by the actual applications.
LiveBridge will not create substitute ALS files for rule derivation.

### Per project pair

- `fixtures/live13/<project>.als` — saved by Live 13.0b28 (or a documented
  later 13 beta build).
- `fixtures/live12/<project>.als` — the same content opened and saved by
  Ableton Live 12.4.16, used as the target reference.
- All referenced audio files, or a self-contained project folder. These stay
  untracked and must never be committed.
- A short description of what was intentionally placed in the project.

### Project A — audio and warp

- One audio track with a session clip and an arrangement clip from the same
  sample.
- At least one warped clip with three or more warp markers.
- A non-default warp mode (for example Complex Pro or Texture).
- Changed clip gain, fades, transpose and loop state.
- A relative sample reference inside the project folder.
- Ideally a second clip with a missing sample, clearly marked as such.
- Ideally a second audio track with a different sample rate and bit depth.

### Project B — native devices and automation

- Several native Live devices (for example Operator, Wavetable, Sampler,
  Drum Rack, EQ Eight, Compressor).
- Device presets and edited parameters.
- Envelope automation on device parameters and mixer parameters.
- Sends, group tracks, audio/MIDI routing and monitoring state.
- Arrangement clips, locators and tempo automation if possible.

### Project C — external plugins and Max for Live

- At least one VST2/VST3/AU instrument and one effect with edited state.
- At least one Max for Live device with edited state.
- Plugin preset references, if the plugin writes them.
- The same project saved by Live 12 as the target reference.
- A note listing exact plugin names, versions and whether the plugins are
  installed locally.

### Project D — arrangement, comping and take lanes

- Arrangement clips across multiple tracks.
- Take lanes with at least two takes and a comped result.
- Locators, time-signature changes and arrangement tempo automation.
- Optionally an ARA-enabled clip if an ARA plugin is available.

Projects can be combined if one real project covers several areas, but each
report must still state which features were actually present.

## Workflow per fixture pair

1. Record file hashes and metadata for both files.
2. Run `livebridge inspect`, `livebridge analyze` and `livebridge compare`.
3. Run `livebridge audit-volatile` to separate generated/view state from
   potential schema changes.
4. Inspect the structural diff and group every change by feature.
5. Classify each difference:
   - documented and evidence-backed → new rule or extension,
   - template-dependent → `WARNING`,
   - real data loss → `LOSSY`, never applied silently,
   - display/generated state → volatile, but still preserved.
6. Implement only the proven rules. Keep rule ids stable (`LB017`, `LB018`,
   ...).
7. Add regression tests using the real fixture pair. Tests must skip cleanly
   when the fixture is absent.
8. Convert with the matching target template.
9. Run `livebridge verify` for semantic preservation and `livebridge compare`
   against the target.
10. Manually open, save and reopen the converted project in Live 12.
11. Compare the Live 12 re-save with the converted file and record the result.
12. Write a compatibility report for the project (see template).

## What will be verified

| Area | Evidence |
| --- | --- |
| Audio clip presence and position | Session and arrangement clip snapshots |
| Sample references | Reference list with paths, relative paths and missing state |
| Warp markers | Marker positions, beat times and warp mode |
| Warp/loop/gain/fades | Clip-level attributes and values |
| Native device state | Canonical subtree hash per device |
| Plugin state | Opaque state hash; presence, kind and identifiers |
| Automation | Envelope targets, breakpoints and values |
| Routing | Input/output routing, sends, group ids, monitoring |
| Mixer state | Volume, pan, crossfade, solo state |
| Arrangement | Clips, locators, time signatures, tempo changes |
| Volatile attributes | Open/save audit, not assumptions |

## Rule policy

- A new rule requires a real Live 13/Live 12 pair showing the difference.
- Rules that only work with a matching target template stay `WARNING`.
- Rules that can drop or rewrite user data stay `LOSSY` and require explicit
  opt-in.
- Unknown elements, attributes, ordering and ids are preserved by default.
- No plugin binary, license data or Ableton content is read, copied or
  modified.
- No project data leaves the machine.

## Report per project

Each converted project gets a report at
`docs/projects/<project>-compatibility.md`, based on
[compatibility-report-template.md](compatibility-report-template.md). Reports
must contain:

- fixture identity and hashes,
- features actually present,
- applied rules and their evidence,
- structural comparison result,
- semantic verification result,
- manual Live 12 result,
- re-save comparison,
- open issues and missing fixtures.

Generated JSON/Markdown conversion reports stay in `reports/` and are not
committed.

## Acceptance criteria

- Full test suite passes (`uv run pytest -q`).
- Every new rule has a fixture-backed regression test and a compatibility
  matrix entry.
- Converted files preserve all audio references, warp markers, plugin state,
  automation and routing unless a documented `LOSSY` rule is explicitly
  selected.
- Manual Live 12 verification is recorded separately from automated tests.
- No claim of compatibility beyond the tested projects.

## Current blockers

- The `Pattern` / `PatternLength` changes after a Live 12 re-save are not
  understood and must not be reclassified as harmless.
- Manual visual confirmation of the `02-midi` automation lanes is still open.
- Manual Live 12 verification of `03`..`07` is still open. Plugin/Max payload
  and `SamplesToAutoWarp` residuals are documented but not resolved.

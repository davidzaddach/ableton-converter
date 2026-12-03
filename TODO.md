# TODO

## Milestone 1 — research and empty-project conversion

- [x] Inspect repository and real fixture pairs.
- [x] Initialize `uv` Python 3.12 project.
- [x] Implement secure gzip/XML reader with limits and XXE rejection.
- [x] Implement deterministic, atomic, no-overwrite writer.
- [x] Implement `inspect` summary.
- [x] Implement structural comparator with volatile/schema separation.
- [x] Implement evidence-based rule engine (`LB001`–`LB016`).
- [x] Implement analyzer, converter, validator, reporting and CLI.
- [x] Add unit and fixture integration tests.
- [x] Generate `docs/architecture.md`, `docs/format-analysis.md`,
      `docs/compatibility-matrix.md`.
- [x] Convert the empty Live 13 fixture with a Live 12 target template and
      verify zero non-volatile structural differences.
- [x] **Manual verification of the empty project:** opened, saved and reopened
      in Live 12; re-save has zero non-volatile structural differences.
- [x] Add semantic content verification for tempo, tracks, scenes, MIDI notes,
      velocities, clip positions, automation, arrangement, samples and warp
      state.
- [x] Convert the MIDI fixture and verify zero structural and semantic
      differences.
- [x] Add content-preservation regression tests.
- [x] **Manual verification of the MIDI project:** opens, all notes present,
      instrument and playback work, saves and reopens in Live 12.
- [ ] Visual check of the `02-midi` automation lanes in Live 12.

## Milestone 3 — audio, native devices and external plugins

- [x] Add device-state and routing preservation checks.
- [x] Add `audit-volatile` command and regression tests.
- [x] Audit attributes classified as volatile for `01-empty` and `02-midi`.
- [x] Document the Milestone 3 plan and required fixtures.
- [x] Add a per-project compatibility report template.
- [ ] Obtain the audio/warp fixture pair (`03-audio`).
- [ ] Obtain the native-device/automation fixture pair.
- [ ] Obtain the external-plugin/Max for Live fixture pair.
- [ ] Obtain the arrangement/take-lane fixture pair.
- [ ] Analyze each pair and derive rules only from proven differences.
- [ ] Investigate `Pattern` / `PatternLength` after Live 12 re-save.
- [ ] Convert and verify each project; write one report per project.
- [ ] Manually open, save and reopen each converted project in Live 12.

## Next steps after manual verification

- [ ] Test a project with audio clips, sample references and warp markers.
- [ ] Test a project with arrangement clips, take lanes, comping and locators.
- [ ] Test a project with third-party plugins and Max for Live devices.
- [ ] Test projects with active Live 13 step-sequencer data.
- [ ] Test projects with ARA archives.
- [ ] Decide whether a reusable parameter-range catalog is safe and useful,
      instead of requiring a matching target template.
- [ ] Add a second real fixture pair with a different track/device layout.
- [ ] Consider a GUI only after the engine and CLI are stable.

## Known limitations

- Parameter range restoration depends on a structurally matching Live 12
  template.
- Plugin and Max for Live compatibility cannot be verified structurally.
- No audio, sample-reference, warp-marker or arrangement fixture exists yet.
- The empty and MIDI projects have been manually opened and re-saved in
  Live 12; the MIDI automation lanes were not checked visually.
- The MIDI re-save rewrites `Pattern` and `PatternLength`; the functional
  impact is unknown.
- `best-effort` and `lossy` modes are implemented but unverified in Live.

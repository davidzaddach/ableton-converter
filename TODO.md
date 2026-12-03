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
- [ ] **Manual verification:** open `02-midi_Live12.als` in Live 12, save a
      copy, compare, and record the result.

## Next steps after manual verification

- [ ] Obtain a real Live 13/Live 12 audio fixture pair (see
      `docs/milestone-2-compatibility-report.md`).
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
- Only the converted empty project has been manually verified in Live 12.
- The converted MIDI project is structurally and semantically verified but
  still requires manual Live 12 verification.
- `best-effort` and `lossy` modes are implemented but unverified in Live.

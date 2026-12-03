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
- [ ] **Manual verification:** open the converted empty project in Live 12,
      save a copy, compare, and record the result.
- [ ] Manual verification of the `02-midi` conversion in Live 12.

## Next steps after manual verification

- [ ] Record exact Live 12 load/save behaviour in the compatibility matrix.
- [ ] Compare the Live 12 re-save with the converted file to detect silent
      normalisation or data loss.
- [ ] Test a project with audio clips and real sample references.
- [ ] Test a project with third-party plugins and Max for Live devices.
- [ ] Test projects with active Live 13 step-sequencer data.
- [ ] Test projects with ARA archives.
- [ ] Test projects with take lanes, comping and arrangement automation.
- [ ] Decide whether a reusable parameter-range catalog is safe and useful,
      instead of requiring a matching target template.
- [ ] Add a second real fixture pair with a different track/device layout.
- [ ] Consider a GUI only after the engine and CLI are stable.

## Known limitations

- Parameter range restoration depends on a structurally matching Live 12
  template.
- Plugin and Max for Live compatibility cannot be verified structurally.
- No audio or sample-reference fixture exists yet.
- No converted file has been opened in Live 12 yet.
- `best-effort` and `lossy` modes are implemented but unverified in Live.

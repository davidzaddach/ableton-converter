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
- [x] Obtain the audio/warp fixture pair (`03-audio`).
- [x] Obtain the native-device/automation fixture pair (`04-devices`,
      `06-automation`).
- [x] Obtain the external-plugin/Max for Live fixture pair (`05-plugins`).
- [x] Obtain the arrangement/take-lane fixture pair (`07-arrangement`).
- [x] Analyze each pair and derive rules only from proven differences
      (`LB017`–`LB024`; `LB014` removed as unsound).
- [x] Convert and verify each project; write one report per project under
      `docs/projects/`.
- [ ] Investigate `Pattern` / `PatternLength` after Live 12 re-save.
- [ ] Manually open, save and reopen each converted project in Live 12.

## Milestone 4 — production readiness

- [x] Classify the five `05-plugins` and one `06-automation` residuals
      (serializer, rounding, real parameter change, plugin state change).
- [x] Decode opaque `Blob`/`Buffer` payloads read-only; never rewrite them.
- [x] Make `LB024` require a corresponding whole-project clip layout so a
      generic Live 12 template cannot donate per-clip `TakeId` state.
- [x] Key `LB016` parameter ranges by device/plugin identity.
- [x] Block strict conversion on every analyzer error.
- [x] Add `livebridge dry-run` with JSON/Markdown report next to the source.
- [x] Add regression tests for ARA, Melodyne-like ARA, macros 17–32, macro
      mappings, ChainSelector, take lanes/comping, sidechain, VST3/AU state,
      external and relative samples, automation and warp markers.
- [x] Add `docs/manual-test-matrix.md` for all fixtures.
- [ ] Manually verify `03`..`07` in Live 12 and record the result.
- [ ] Visually check the `02-midi` automation lanes.

## Milestone 5 — Ableton integration tests through LiveMCP

- [x] Probe the installed LiveMCP handlers instead of assuming capabilities.
- [x] Add an opt-in test package that starts/quits Live 12 and opens temporary
      copies only.
- [x] Snapshot tracks, session/arrangement clips, take lanes, MIDI notes,
      clip properties, devices/parameters, routing, groups, returns, sends,
      tempo, scenes and locators.
- [x] Compare reference and converted snapshots with a float tolerance and
      separate structural failures from parameter warnings.
- [x] Write per-project and summary reports under `reports/livemcp/`.
- [x] Extend the manual test matrix with XML, semantic, Ableton-load, MCP,
      playback, save/reopen and manual-required columns.
- [ ] Add a save/reopen automation once LiveMCP or a permitted UI automation
      path provides Save As.
- [ ] Add WAV export comparison once LiveMCP exposes rendering.

## Milestone 6 — real-world testing and macOS alpha

Continues the evidence base from Milestone 5. The alpha app is a local shell
around the unchanged Python engine.

- [x] Build a locally runnable `LiveBridge.app` from Swift sources and the
      existing `.venv` engine (`scripts/build_app.sh`).
- [x] Drag & drop arbitrary `.als` files and project folders, with folder
      recursion and `Backup/` exclusion; no matching Live 12 reference needed.
- [x] Keep strict mode as the default; expose best-effort and confirmed lossy.
- [x] Integrate dry run, per-project/batch conversion and JSON+Markdown
      compatibility reports.
- [x] Open converted projects directly in Ableton Live 12.
- [x] Show ARA, plugin-state, warp/automation, save/reopen and template
      limitations in the app and in `docs/macos-alpha.md`.
- [x] Guarantee that originals are never overwritten (engine plus an app-side
      output==source check).
- [x] Add app-contract tests for reports, unique output names and untouched
      sources; add an opt-in bundle/self-test/engine-smoke test.
- [x] Document the production-project workflow in
      `docs/real-world-testing.md`.
- [ ] Convert the first real production project and record dry-run,
      conversion and manual verification evidence.
- [ ] Run the alpha on a machine without the repository checkout (bundled
      engine) once a reproducible packaging path exists.
- [ ] Notarize/codesign a distributable build (out of scope for the alpha).

## Next steps after manual verification

- [ ] Test a project with audio clips, sample references and warp markers.
- [ ] Test a project with arrangement clips, take lanes, comping and locators.
- [ ] Test a project with third-party plugins and Max for Live devices.
- [ ] Test projects with active Live 13 step-sequencer data.
- [ ] Test projects with ARA archives.
- [ ] Decide whether a reusable parameter-range catalog is safe and useful,
      instead of requiring a matching target template.
- [ ] Add a second real fixture pair with a different track/device layout.
- [x] Add a local macOS alpha app around the stable engine/CLI (Milestone 6).

## Known limitations

- Parameter range restoration depends on a structurally matching Live 12
  template; take-id restoration (`LB024`) depends on a matching clip layout.
- Plugin and Max for Live compatibility cannot be verified structurally.
  Opaque payloads (`Buffer`, `Blob`, plugin float precision) and
  `SamplesToAutoWarp` still differ from the Live 12 re-save in `05`/`06`.
- The empty and MIDI projects have been manually opened and re-saved in
  Live 12; the MIDI automation lanes were not checked visually.
- The audio, device, plugin, automation and arrangement projects (`03`..`07`)
  pass XML validation and the LiveMCP A/B comparison, but audible playback,
  warp markers, arrangement automation, plugin preset fidelity and save/reopen
  are still manual checks.
- The MIDI re-save rewrites `Pattern` and `PatternLength`; the functional
  impact is unknown.
- `best-effort` and `lossy` modes are implemented but unverified in Live.
- The macOS alpha is ad-hoc signed, not notarized and only tested on this
  machine with the repository checkout present. A bundled engine, crash
  reporting, sandboxing and an update path do not exist yet.
- No real production project has been converted with the alpha; ARA archives,
  third-party plugin presets and save/reopen still need manual evidence.

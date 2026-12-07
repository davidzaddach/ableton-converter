# LiveBridge macOS alpha

Date: `2026-12-07`
Status: **local alpha** — not distributed, not notarized, not a compatibility
guarantee.

## What the app is

`LiveBridge.app` is a thin native macOS shell (Swift/AppKit + SwiftUI) around
the existing Python conversion engine in `src/livebridge/`. It adds:

- drag & drop for any `.als` file or project folder, without requiring a
  matching Live 12 reference project;
- a queue with per-project and batch dry runs;
- strict-mode conversion into a **new** `<name>_Live12.als` next to the source;
- compatibility reports written to
  `~/Library/Application Support/LiveBridge/Alpha/reports/`;
- a button to open the converted project directly in Ableton Live 12;
- an always-visible list of known alpha limitations.

The app does **not** reimplement conversion logic. Every rule, validation and
report comes from the Python engine.

## Build and run

Requirements: macOS 13+, Xcode command line tools (`swift`), Python 3.12 with
the repository's `.venv`.

```bash
# build the local bundle into ./dist/LiveBridge.app
scripts/build_app.sh

# open it
open dist/LiveBridge.app
```

`scripts/build_app.sh` builds the Swift package, assembles the `.app`, ad-hoc
signs it for local use and runs a headless engine self-test.

Engine discovery order:

1. `LIVEBRIDGE_ENGINE` environment variable (path to a `livebridge`
   executable);
2. `Contents/Resources/engine/livebridge` inside the bundle;
3. the repository checkout that contains the app bundle
   (`<repo>/.venv/bin/livebridge`);
4. `livebridge` on `PATH`;
5. `uv run --project <repo> livebridge`.

Reports can be redirected with `LIVEBRIDGE_REPORTS_DIR`.

## Drag & drop behaviour

- `.als` files are added directly.
- Dropped folders are scanned recursively for `.als` files; Ableton `Backup`
  directories are skipped so old backups are not converted by accident.
- Duplicate paths are ignored.
- Dropping a project never opens, moves or modifies it.

## Conversion flow

1. **Dry Run All** calls `livebridge dry-run … --report <dir>` and shows the
   verdict, strict readiness, feature counts, blockers and warnings.
2. **Convert All** calls `livebridge convert … --report <dir>` in the selected
   mode. Strict is the default; lossy requires a destructive confirmation.
3. The engine writes a report, refuses to overwrite existing output and never
   touches the source. The app additionally rejects any report whose output
   path equals the source path.
4. **Open in Live 12** asks `NSWorkspace` to open the converted file with
   `/Applications/Ableton Live 12 *.app`. The app never writes into the
   Ableton installation.

If no template is selected, the generic Live 12 profile is used. This is
sufficient for strict conversion of the current fixtures, but it cannot
restore target-only parameter metadata. Selecting any Live 12 project as a
template restores more metadata; it does not need to match the source layout.

## Alpha limitations

- **ARA / Melodyne** archives are preserved byte-for-byte but not converted.
  They may not load in Live 12 and always require a manual check.
- **Third-party plugin state** (VST3, AU, Max for Live) is opaque. The engine
  preserves payloads; neither LiveMCP nor the XML validator can prove preset
  fidelity.
- **Warp markers and arrangement automation** are compared by the XML
  validator only; LiveMCP has no getters for them.
- **Save/reopen and audio export** are not automated. The app opens the file;
  listening, saving a copy and reopening remain manual.
- **Best-effort and lossy modes** are implemented but not verified in Live 12.
- The app is **ad-hoc signed** and not notarized. Gatekeeper may require
  `xattr -dr com.apple.quarantine dist/LiveBridge.app` when the bundle was
  moved between machines.
- The app is an alpha and has no crash reporting, update mechanism or
  sandboxing.

## Automated checks

```bash
# normal suite; app and MCP tests are reported as skipped
uv run pytest -q

# app bundle build + engine self-test + UI-worker smoke test
LIVEBRIDGE_APP_TESTS=1 uv run pytest -o addopts="" tests/test_macos_app.py -q

# engine/report contract used by the app (always runs with fixtures present)
uv run pytest -o addopts="" tests/test_app_contract.py -q
```

`tests/test_macos_app.py` builds the bundle, validates `Info.plist`, runs
`LiveBridgeMac --self-test` from `/` and executes `--engine-smoke` on a
temporary copy of `03-audio`: the exact `EngineWorker` path used by the UI
performs a dry run and a strict conversion and must leave the source hash
unchanged. No synthetic ALS files are produced.

Results on `2026-12-07`:

```text
uv run pytest -o addopts="" -q
115 passed, 11 skipped

LIVEBRIDGE_APP_TESTS=1 uv run pytest -o addopts="" \
  tests/test_macos_app.py tests/test_app_contract.py -q
6 passed
```

`--self-test` from `/` resolved `<repo>/.venv/bin/livebridge`,
`livebridge 0.1.0` and `/Applications/Ableton Live 12 Suite.app`.
`--engine-smoke` on a temporary `03-audio` copy reported `dry_run=ready`,
`convert=converted`, created `03-audio_Live12.als` and left the source hash
unchanged.

## Remaining blockers

- No signed/notarized distribution; the alpha is local-only.
- No save/reopen automation and no audio null test (LiveMCP has neither a save
  nor a render handler).
- No automated proof of plugin preset fidelity or ARA compatibility.
- Parameter metadata without a matching Live 12 template is incomplete.
- The manual checks in `docs/manual-test-matrix.md` are still required before
  any compatibility claim.

# LiveBridge

LiveBridge is a local-first command line tool that converts Ableton Live 13
Beta projects (`.als`) into files targeting Ableton Live 12. It preserves
unknown XML elements, ordering, identifiers and references by default, and it
refuses to make silent data-loss decisions.

> **Status: partially verified — macOS alpha.** The converted `01-empty` and
> `02-midi` projects were opened, saved and reopened manually in Ableton Live
> 12. All seven fixture pairs (`01`..`07`) convert and pass semantic
> verification. Audio, native devices, external plugins, automation and
> arrangement are covered by automated XML checks and by an optional LiveMCP
> A/B comparison in Ableton Live 12; audible playback, warp markers,
> automation, plugin presets and save/reopen are still manual checks. A local
> alpha app (`scripts/build_app.sh`) adds drag & drop, batch dry runs and
> reports, but no real production project has been verified yet. LiveBridge
> cannot prove Ableton compatibility. Only a manual open/save/compare cycle in
> the target Live version can do that.

## Safety guarantees

- The original `.als` file is never modified.
- Output is written atomically and never overwrites an existing file by
  default.
- The source file is hashed before and after conversion; a change aborts the
  run.
- Strict mode is the default and aborts when a rule would lose data.
- `best-effort` and `lossy` must be selected explicitly; `lossy` additionally
  requires `--allow-lossy`.
- No project data is uploaded, no embedded code is executed, and no Ableton
  installation is modified.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

Runtime dependencies: none beyond the Python standard library. `pytest` is a
development dependency used for the test suite.

```bash
uv sync
```

## Quick start

Inspect a project without changing it:

```bash
uv run livebridge inspect fixtures/live13/01-empty.als
```

Compare a Live 13 project with a Live 12 reference:

```bash
uv run livebridge compare fixtures/live12/01-empty.als fixtures/live13/01-empty.als
```

Analyze conversion risks:

```bash
uv run livebridge analyze fixtures/live13/02-midi.als \
  --target-template fixtures/live12/02-midi.als
```

Verify that musical content survived a conversion:

```bash
uv run livebridge verify fixtures/live13/02-midi.als \
  fixtures/live13/02-midi_Live12.als
```

Review which attributes a pure Live 12 open/save rewrites:

```bash
uv run livebridge audit-volatile \
  fixtures/live13/02-midi_Live12.als \
  "fixtures/live13/02-midi_Live12neu Project/02-midi_Live12neu.als"
```

Dry-run an arbitrary project and write an incompatibility report next to the
source (no `.als` file is created):

```bash
uv run livebridge dry-run fixtures/live13/05-plugins.als \
  --target-template fixtures/live12/05-plugins.als
```

This writes `fixtures/live13/05-plugins.livebridge-report.json` and `.md`.
Use `--report BASE` for another location and `--no-report` to print only.

Dry-run a conversion with the full conversion report:

```bash
uv run livebridge convert fixtures/live13/01-empty.als \
  --target-template fixtures/live12/01-empty.als \
  --dry-run
```

Convert and write JSON/Markdown reports:

```bash
uv run livebridge convert fixtures/live13/01-empty.als \
  --target-template fixtures/live12/01-empty.als \
  --report reports/01-empty
```

By default the output is written next to the source as
`<name>_Live12.als`. Keeping it in the same directory preserves relative sample
references. Use `-o/--output` to choose another path.

## Why a target template?

Live 13 removed the per-parameter `MidiControllerRange` and
`MidiCCOnOffThresholds` metadata that Live 12 writes for every automatable
parameter. Without a Live 12 project containing the same devices, LiveBridge
cannot reconstruct those nodes. `--target-template` supplies a local Live 12
reference project; matching parameter metadata is copied structurally. The
source project's content is never copied from the template.

The template does not have to be a Live 12 save of the same project. Parameter
metadata is matched by device type, device/plugin identity and parameter
position. Per-clip `TakeId` restoration (`LB024`) is stricter: it requires the
whole track and clip layout to correspond, so a generic template cannot donate
project-specific take state. A template with a different layout restores fewer
nodes and reports that; it never invents values.

## Modes

| Mode | Behaviour |
| --- | --- |
| `strict` (default) | Abort if a rule reports a blocking lossy feature. |
| `best-effort` | Convert, preserve unsupported data, report it as unverified. |
| `lossy` | Remove unsupported data, but only with `--allow-lossy`. |

## Commands

```text
livebridge inspect FILE [--json] [--output PATH]
livebridge compare LEFT RIGHT [--json] [--output PATH] [--xml-diff PATH]
livebridge analyze FILE [--target-template FILE] [--json] [--output PATH]
livebridge dry-run FILE [--target-template FILE] [--mode MODE]
                        [--report BASE] [--no-report] [--json]
livebridge verify SOURCE CONVERTED [--json] [--output PATH]
livebridge audit-volatile LEFT RIGHT [--json] [--output PATH]
livebridge rules [--json]
livebridge convert FILE [-o PATH] [--mode MODE] [--allow-lossy]
                       [--target-template FILE] [--dry-run] [--overwrite]
                       [--no-template-compare] [--report BASE] [--json]
```

Exit codes: `0` success, `1` input/conversion error, `2` blocked or lossy
without opt-in, `3` validation failure.

## Evidence and limitations

The implemented rules are based only on these real fixture pairs:

- `fixtures/live13/01-empty.als` / `fixtures/live12/01-empty.als`
- `fixtures/live13/02-midi.als` / `fixtures/live12/02-midi.als`
- `fixtures/live13/03-audio.als` / `fixtures/live12/03-audio.als`
- `fixtures/live13/04-devices.als` / `fixtures/live12/04-devices.als`
- `fixtures/live13/05-plugins.als` / `fixtures/live12/05-plugins.als`
- `fixtures/live13/06-automation.als` / `fixtures/live12/06-automation.als`
- `fixtures/live13/07-arrangement.als` / `fixtures/live12/07-arrangement.als`

Live 12 fixtures were written by Ableton Live 12.4.16
(`MinorVersion=12.0_12402`, `SchemaChangeCount=5`); Live 13 fixtures by
Ableton Live 13.0b28 (`MinorVersion=13.0_13014`, `SchemaChangeCount=1`).

With the corresponding target template, all seven conversions pass semantic
content verification (tempo, tracks, scenes, MIDI notes, automation,
arrangement, sample references, warp state, device and routing state). `01`,
`02`, `03`, `04` and `07` also have zero non-volatile structural differences
against their target.

`05-plugins` leaves five classified residuals: two real `SamplesToAutoWarp`
differences, two `Manual` float deltas below `1e-4` (rounding, impact
unverified) and one semantically equal Max for Live `Blob` payload.
`06-automation` leaves one opaque AU preset `Buffer` payload classified as a
plugin state change. Opaque plugin data is preserved, never rewritten.

That is a data-preservation result, not a compatibility proof. Manual Live 12
verification is recorded in
[docs/manual-test-matrix.md](docs/manual-test-matrix.md). The real fixtures do
not contain an actual Melodyne/ARA edit, a multi-take comp result or active
Live 13 step-sequencer data; those paths are covered by injected-feature tests.

See [docs/format-analysis.md](docs/format-analysis.md),
[docs/compatibility-matrix.md](docs/compatibility-matrix.md) and
[docs/milestone-4-plan.md](docs/milestone-4-plan.md) for details.

## Manual verification

The converted `01-empty` project opened, saved and reopened in Ableton Live 12
without errors; a re-save comparison shows zero non-volatile differences. For
`02-midi`, Live 12 opened the file, all notes and playback worked, and saving
and reopening succeeded. Its automation lanes have not been checked visually.

The audio, device, plugin, automation and arrangement projects (`03`..`07`)
passed the XML checks and the optional LiveMCP A/B comparison. Audible
playback, warp markers, arrangement automation, plugin preset fidelity and a
save/reopen cycle are still manual. The complete checklist is in
[docs/manual-test-matrix.md](docs/manual-test-matrix.md). Until those checks
are recorded, no compatibility claim is made for those projects.

## macOS alpha app

A local alpha app wraps the same Python engine for real-world use:

```bash
scripts/build_app.sh
open dist/LiveBridge.app
```

It accepts dropped `.als` files and folders (no matching Live 12 reference
required), runs strict-mode dry runs and batch conversions, writes
compatibility reports to `~/Library/Application Support/LiveBridge/Alpha/`,
and opens converted projects directly in Live 12. Originals are never
overwritten. The app is not signed, not notarized and explicitly marked
**Alpha**. See [docs/macos-alpha.md](docs/macos-alpha.md) and the production
workflow in [docs/real-world-testing.md](docs/real-world-testing.md).

## Tests

```bash
uv run pytest -q
```

Tests that need the real fixtures skip automatically when `fixtures/` is not
present, because private fixtures are excluded from Git.

The app contract (CLI JSON reports, unique output names, untouched sources) is
covered by `tests/test_app_contract.py`. Building and smoke-testing the bundle
is opt-in:

```bash
LIVEBRIDGE_APP_TESTS=1 uv run pytest -o addopts="" tests/test_macos_app.py -q
```

An optional second validation layer opens every reference and converted
project in Ableton Live 12 through the installed LiveMCP remote script:

```bash
LIVEBRIDGE_MCP_TESTS=1 uv run pytest -o addopts="" tests/integration -q
```

The conversion engine has no MCP dependency. The integration tests use
temporary project copies and write their reports to the git-ignored
`reports/livemcp/` directory. See
[docs/mcp-integration.md](docs/mcp-integration.md) for capabilities and
limitations.

## Repository layout

```text
src/livebridge/
  als_reader.py        secure gzip/XML reader
  als_writer.py        deterministic, atomic writer
  inspector.py         read-only project summary
  comparator.py        structural, path-based comparison
  content.py           semantic preservation check
  volatility.py        open/save volatile attribute audit
  analyzer.py          feature and risk analysis
  diagnostics.py       read-only dry-run incompatibility report
  residuals.py         residual classification for plugin/float mismatches
  converter.py         orchestration and safety policy
  validator.py         post-conversion invariants
  reporting.py         JSON/Markdown reports
  cli.py               argparse CLI
  rules/               evidence-backed conversion rules
apps/LiveBridgeMac/    SwiftUI/AppKit alpha shell (no engine logic)
scripts/build_app.sh   builds dist/LiveBridge.app around the .venv engine
tests/                 unit, app-contract and optional integration tests
docs/                  architecture, alpha app, real-world testing, matrix
```

## Fixture policy

Real Ableton fixtures, audio, generated output and reports are excluded from
Git by default. Do not commit private projects. Do not create synthetic ALS
files as substitutes for real Ableton fixtures when deriving conversion rules.

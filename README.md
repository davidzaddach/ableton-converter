# LiveBridge

LiveBridge is a local-first command line tool that converts Ableton Live 13
Beta projects (`.als`) into files targeting Ableton Live 12. It preserves
unknown XML elements, ordering, identifiers and references by default, and it
refuses to make silent data-loss decisions.

> **Status: partially verified.** The converted empty and MIDI projects were
> opened, saved and reopened manually in Ableton Live 12. MIDI notes, the
> instrument and playback worked; automation is present in the file but was
> not checked visually. LiveBridge cannot prove Ableton compatibility. Only a
> manual open/save/compare cycle in the target Live version can do that.
> Audio, warp markers, external plugins and arrangement features are not yet
> covered by fixtures.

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

Dry-run a conversion:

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

This matching uses device/owner paths and parameter positions. A template from
a project with a different track/device layout will restore fewer nodes and
produce a warning; it will not invent values.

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

The implemented rules are based only on these real fixtures:

- `fixtures/live12/01-empty.als` and `fixtures/live13/01-empty.als`
- `fixtures/live12/02-midi.als` and `fixtures/live13/02-midi.als`

Live 12 fixtures were written by Ableton Live 12.4.16
(`MinorVersion=12.0_12402`, `SchemaChangeCount=5`); Live 13 fixtures by
Ableton Live 13.0b28 (`MinorVersion=13.0_13014`, `SchemaChangeCount=1`).

With the corresponding target template, both fixture conversions currently
produce **zero non-volatile structural differences** against the target file.
Semantic verification also confirms identical tempo, tracks, scenes, MIDI
clips/notes, velocities, automation, arrangement, sample references and warp
state. That is a data-preservation result, not a compatibility proof.

No audio fixture is currently available, so audio clips, warp markers and real
sample references remain **unverified**. The same applies to arrangement
clips, take lanes and locators, which the current MIDI fixture does not
contain. Third-party plugins, Max for Live devices, ARA data and active
step-sequencer data also remain unverified.

See [docs/format-analysis.md](docs/format-analysis.md) and
[docs/compatibility-matrix.md](docs/compatibility-matrix.md) for details.

## Manual verification

The converted empty project was verified manually in Ableton Live 12: it
opened, saved and reopened without errors. A structural comparison of the
Live 12 re-save against the converted file shows zero non-volatile differences.

The MIDI project still requires the same manual cycle:

1. Open `fixtures/live13/02-midi_Live12.als` in Ableton Live 12.
2. Confirm it loads without repair/upgrade prompts.
3. Check the clip, four notes (C4/E4/G4/C5), velocities, tempo 120, 4/4,
   devices and automation.
4. Save a copy under a new name and compare it with the original project.
5. Record the result. Until then the MIDI conversion is unverified.

## Tests

```bash
uv run pytest -q
```

Tests that need the real fixtures skip automatically when `fixtures/` is not
present, because private fixtures are excluded from Git.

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
  converter.py         orchestration and safety policy
  validator.py         post-conversion invariants
  reporting.py         JSON/Markdown reports
  cli.py               argparse CLI
  rules/               evidence-backed conversion rules
tests/                 unit and fixture integration tests
docs/                  architecture, format analysis, compatibility matrix
```

## Fixture policy

Real Ableton fixtures, audio, generated output and reports are excluded from
Git by default. Do not commit private projects. Do not create synthetic ALS
files as substitutes for real Ableton fixtures when deriving conversion rules.

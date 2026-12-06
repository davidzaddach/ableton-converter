# Milestone 4 plan — production readiness and real-world compatibility

Date: `2026-12-06`

Status: implemented and automated-tested; manual Live 12 verification of
`03`..`07` remains open.

Milestone 4 prepares LiveBridge for arbitrary real Live 13 projects that have
no corresponding Live 12 save. It keeps the evidence policy of the earlier
milestones: no rule is inferred from assumptions, opaque plugin data is never
rewritten without proof, and automated checks are not presented as Ableton
compatibility.

## Goals

1. Classify every remaining non-volatile residual from `05-plugins` and
   `06-automation`.
2. Make template use independent of a matching project-specific Live 12 file.
3. Add strict-mode and content-preservation tests for the high-risk features.
4. Provide a read-only dry run with a detailed incompatibility report.
5. Document a manual Live 12 verification matrix for all fixtures.
6. Keep every existing test and add regression coverage.

## Residual classification

The new `livebridge.residuals` module classifies non-volatile comparison
entries into:

| Class | Meaning | `05-plugins` | `06-automation` |
| --- | --- | ---: | ---: |
| `harmless_serialization` | Decoded payloads are semantically equal | 1 (`Blob`) | 0 |
| `rounding` | Float delta below `1e-4`, impact unverified | 2 (`Manual`) | 0 |
| `real_parameter_change` | Functional parameter difference, preserved | 2 (`SamplesToAutoWarp`) | 0 |
| `plugin_state_change` | Opaque plugin payload differs, preserved | 0 | 1 (`Buffer`) |
| `unknown` | No evidence-backed rule matches | 0 | 0 |

Details:

- `Blob`: the two decoded JSON payloads differ only in `1` vs `1.0`.
- `Manual`: `0.299987793` vs `0.3000000119` and `0.6999816895` vs
  `0.6999999881`, deltas `1.22e-5` and `1.83e-5`. They are labelled rounding
  with medium confidence and are not rewritten.
- `SamplesToAutoWarp`: `0` vs `1` for two clips. This changes warp behaviour,
  so the source value is preserved and reported as a real change.
- `Buffer`: decoded AU preset plist differs in 3 of 68 opaque data bytes. The
  source payload is preserved.

Residual classification is available in the conversion JSON report and in the
dry-run report.

## Template independence

- `LB024` no longer pairs clips by track index and clip index alone. It
  requires the whole project layout to correspond: track count, track type,
  track name, clip count and a content signature (name, position, loop,
  note count and sample paths).
- If a generic Live 12 template does not correspond, `LB024` copies nothing.
  The rule assessment says so explicitly.
- `LB016` keys parameter metadata by the owner identity (device type,
  `DeviceId`, `UserName`, plugin name and plugin UID) in addition to the
  structural path. Ranges from a different plugin are not copied.
- A generic Live 12 template remains usable for target metadata and for
  device/metadata ranges that are genuinely identical, but no per-clip or
  per-project data is taken from it.

## Dry run

New command:

```bash
uv run python -m livebridge dry-run <project>.als \
  --target-template <generic-live12>.als
```

- Runs the analyzer and, if strict mode is possible, a full in-memory
  conversion with validation and content verification.
- Never writes an `.als` file and never modifies the source or its samples.
- Writes `<project>.livebridge-report.json` and `.md` next to the source by
  default (`--report` changes the base path, `--no-report` prints only).
- Lists blocking incompatibilities, warnings, rule assessments, validation,
  content counts and residual classifications.
- Returns exit code `0` when ready, `2` when blocked, `3` on validation
  failure.

Strict mode now blocks on every analyzer error, not only on rule assessments.
This closes the gap between `analyze` and `convert` for feature-level errors.

## Risk-area regression tests

`tests/test_milestone4.py` adds tests for:

- non-empty `AraArchives` and per-clip ARA data (including a Melodyne-like
  plugin name/archive);
- rack macros 17–32 and non-default macro mapping curves;
- unhandled `ChainSelector` `Timeable` children;
- take lanes and comping content;
- sidechain routing inside device state;
- VST3 and AU plugin state preservation;
- external and relative sample references;
- automation breakpoints and warp markers;
- residual classification and template independence;
- dry-run report creation, blocked reports and source immutability.

## Verification

```bash
uv run pytest -q
```

Result: **108 passed**. This includes the previous 77 tests and 31 new
Milestone 4 tests.

Automated result for each fixture pair remains: conversion succeeds, semantic
content verification passes, and the only non-volatile residuals are the
classified payload/float entries in `05` and `06`.

## Remaining limitations

- Manual Live 12 verification of `03`..`07` is still open; see
  [manual-test-matrix.md](manual-test-matrix.md).
- The real fixtures contain no actual Melodyne/ARA edit, no multi-take comp
  result and no active Live 13 step sequencer. Those paths are tested by
  injecting feature states into real fixture trees, not by a production
  project.
- Opaque plugin payloads (`Blob`, `Buffer`, float precision) remain
  unverifiable without the original plugins.
- `SamplesToAutoWarp` has no proven safe mapping and is always preserved.
- `Pattern`/`PatternLength` behaviour after a Live 12 re-save is unexplained.

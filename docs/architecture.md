# Architecture

## Goals

LiveBridge converts Ableton Live 13 Beta `.als` projects to files targeting
Live 12 while preserving as much project data as possible. It is local-first,
standard-library-only at runtime, and deliberately conservative: every
transformation must be justified by real fixture evidence.

The conversion engine is independent of the CLI so it can be embedded in a
future GUI or service.

## Data flow

```text
.als (gzip)
  -> als_reader.read_als
       - gzip magic and stream checks
       - decompression limits (size and ratio)
       - DOCTYPE/ENTITY rejection
       - XML parse with comments/PIs preserved
       - element count/depth limits
       - version parsing
  -> inspector.inspect_document          (read-only facts)
  -> analyzer.analyze_document           (feature/risk assessment)
  -> converter.convert_document
       - deep-copy the XML tree
       - build RuleContext
       - assess/apply rules in order
       - validate invariants
       - verify semantic content (tempo, clips, notes, automation, ...)
       - verify source hash unchanged
       - serialize + compress deterministically
       - write atomically (never the source, no overwrite by default)
  -> reporting                            (JSON + Markdown)
```

The comparator is a separate read-only path:

```text
left .als  -> build_records -> path-indexed elements
right .als -> build_records -> path-indexed elements
           -> added/removed/renamed/value/attribute/nesting changes
           -> volatile vs. potential schema changes
```

A dry run is read-only:

```text
source .als -> analyze_document -> optional in-memory convert_document
            -> validation + content verification
            -> residual classification
            -> JSON/Markdown report next to the source
            -> never writes an .als file
```

## Modules

| Module | Responsibility |
| --- | --- |
| `als_reader.py` | Secure gzip/XML ingestion, limits, provenance hashes. |
| `als_writer.py` | Deterministic XML/gzip serialization and atomic writes. |
| `inspector.py` | Read-only project summary: tracks, clips, devices, references, ids. |
| `comparator.py` | Structural path comparison with volatile/schema separation. |
| `content.py` | Semantic preservation check for tempo, clips, notes, automation, arrangement, samples, warp state, device state and routing. |
| `volatility.py` | Audits which attribute changes a pure Live 12 open/save rewrites. |
| `analyzer.py` | Conversion risk analysis and rule assessments. |
| `diagnostics.py` | Read-only dry-run incompatibility report next to the source. |
| `residuals.py` | Classifies non-volatile residuals as serialization, rounding, real parameter or plugin state change. |
| `converter.py` | Orchestration, safety policy, target profile resolution. |
| `validator.py` | Post-conversion invariants and reference checks. |
| `reporting.py` | JSON/Markdown conversion reports. |
| `cli.py` | Argument parsing and command dispatch. |
| `rules/base.py` | Rule primitives, risk/category model, target profile. |
| `rules/registry.py` | Supported direction lookup. |
| `rules/live13_to_live12.py` | Evidence-backed Live 13 -> Live 12 rules. |

## Rule model

Each rule is an independent object with:

- a stable id (`LB001` ...),
- a description and explicit evidence,
- a risk (`SAFE`, `WARNING`, `LOSSY`, `UNSUPPORTED`),
- a category,
- supported modes,
- `assess(context)` without mutation,
- `apply(context)` with a structured outcome,
- optional validation hooks.

`RuleContext` carries the working tree, target profile, mode and an optional
Live 12 target template. Rules never write files.

### Why paths and not global string replacement

Ableton ids, `Value` nodes and view-state fields are heavily reused. Replacing
strings globally would corrupt unrelated content. Rules therefore operate on
element identities, parent relationships and structural paths.

### Strictness

`strict` aborts when any rule assessment reports `blocking` (for example a
non-default `MacroMappingMode` or active step-sequencer data). `best-effort`
proceeds and preserves the unsupported data while reporting it. `lossy`
removes it and requires an explicit `--allow-lossy` opt-in at the CLI.

## Content verification

A structural match is necessary but not sufficient: a rule could remove or
alter musical data while still producing the expected element counts. The
`content` module extracts a semantic snapshot before and after conversion:

- tempo and time-signature state,
- track order, names, ids and group assignment,
- scenes and scene tempo flags,
- session clips keyed by track and scene,
- arrangement clips and take lanes,
- MIDI notes with key, time, duration, velocity, off-velocity and note id,
- clip loop/start/end state and clip-local time signatures,
- automation envelopes and their events,
- sample references and warp state.

Values that conversion may legitimately change (`TakeId`, `MidiClipType`,
default `MacroMappingMode`, step-sequencer data, view state, generated ids) are
excluded. Any difference in the snapshot adds a failing
`content_preservation` validation check and blocks writing. The `verify`
command exposes the same check for any source/converted pair.

## Determinism and safety

- XML is indented with tabs and serialized in document order.
- gzip uses `mtime=0` and no filename header.
- Writes go to a temporary file in the destination directory, then
  `os.replace`.
- The destination is rejected if it equals the source.
- Existing destinations are rejected unless `--overwrite` is explicit.
- The source compressed hash is checked before and after conversion.
- Validation runs before writing; a failed validation writes nothing.

## Target profile and template

The default target profile is the exact build observed in the Live 12
fixtures (`12.0_12402`, schema 5, revision `e332...`). A `--target-template`
can override root metadata, `ViewStateFxSlotCount`,
`OverwriteProtectionNumber` and application-resource paths.

Live 13 removed per-parameter `MidiControllerRange` and
`MidiCCOnOffThresholds` nodes that Live 12 expects. `LB016` copies those nodes
from a structurally matching Live 12 template. Matching uses the owner path
(track/device/mixer) and the parameter position. If no matching template is
available, the nodes are not invented; the analysis reports a warning.

## Why an independent implementation?

Three existing projects were reviewed:

- `montronedsp/alsconverter` (Python, Live 12 -> 11): good rule-engine
  architecture, but a different direction and synthetic fixtures.
- `kevinkirsten/ableton-als` (TypeScript, Live 12 -> 10): excellent surgical
  edit and validation work, but a different language and target.
- `drj-io/abletron` (Node): root-header replacement only; explicitly
  unreliable.

LiveBridge reuses the *ideas* (explicit rules, structural validation,
conservative modes) but not the code, because the target direction, language
and fixture evidence differ.

## Limitations

- `01-empty` and `02-midi` were opened and re-saved manually; `03`..`07` were
  opened automatically through LiveMCP, but their audible playback, warp
  markers, automation, plugin presets and save/reopen cycle remain manual.
- Parameter metadata restoration requires a matching Live 12 template.
- Plugin/Max for Live internals are opaque and preserved, not transformed.
- Audio and sample references are preserved.
- The comparator is heuristic: absence of a reported difference is not proof
  of compatibility.
- The LiveMCP integration tests live outside the engine and are opt-in; the
  conversion runtime has no MCP dependency.

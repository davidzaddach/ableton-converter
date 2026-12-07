# Real-world project testing

Date: `2026-12-07`
Status: alpha preparation. No real production project has been converted and
verified yet.

This guide prepares the conversion of real production projects without
weakening any safety rule. It is the checklist for the first alpha runs.

## Before you start

1. **Back up the project folder** (project `.als` plus `Samples/`, `Backup/`,
   plugin folders). LiveBridge never modifies the source, but Ableton itself
   can create backups or update files when you open a set.
2. Close Ableton Live while converting. The app only converts files; it does
   not coordinate with a running Live instance.
3. Confirm the source is a **Live 13 Beta** project. The CLI reports the
   detected family and refuses unknown directions.
4. Confirm the source folder still contains its samples. A dry run reports
   missing samples; missing audio is not repaired by the converter.

## Recommended workflow per project

1. **Dry run first** (single project or batch). Review:
   - verdict (`STRICT READY` or blocked) and every blocking issue;
   - feature counts (tracks, clips, plugins, automation, warp markers);
   - missing sample count;
   - warnings about template metadata and opaque plugin payloads.
2. Decide on the mode:
   - **strict** is the default and must be used for production projects;
   - `best-effort` only for projects where the report documents the loss;
   - `lossy` only on a throwaway copy and only after reviewing the report.
3. **Convert** and read the report:
   - validation and content preservation must both pass;
   - output is `<name>_Live12.als` next to the source, never the source;
   - existing files are never overwritten (a numeric suffix is added).
4. **Open the converted file in Live 12** and check the manual items below.
5. **Save a copy under a new name**, close and reopen it. This is the only way
   to prove Live 12 can round-trip the converted set.
6. Record the result in `docs/manual-test-matrix.md` (or a project report
   under `docs/projects/`). A structural match alone is not a compatibility
   claim.

## Manual checks that cannot be automated yet

- audible playback of every session and arrangement clip;
- MIDI notes, velocities and automation envelopes;
- warp markers and warp modes;
- native device and plugin preset state, including Max for Live;
- ARA / Melodyne archives (preserved, not converted);
- routing, sends, group fan-out and sidechain;
- save/reopen in Live 12 and a WAV export/null test.

The optional LiveMCP A/B run covers structure and device parameters only. See
`docs/mcp-integration.md` and `docs/macos-alpha.md`.

## Special cases

### ARA / Melodyne

ARA archives are left untouched. Live 12 may not open or may re-render them.
Treat any ARA project as unverified until it has been opened and auditioned
manually.

### Plugins and Max for Live

The XML contains opaque `Buffer`/`Blob` payloads and plugin float precision.
LiveMCP exposes parameter values but not the complete preset. If a plugin is
missing in Live 12, the set opens with a missing-device state; record it
explicitly instead of calling the conversion successful.

### Projects with many tracks or large arrangement

Use batch mode for the dry run and convert projects one by one if a project is
large. Report generation is deterministic but can take a few seconds per
project.

### Missing template

Without a matching Live 12 template, some target-only parameter metadata
cannot be restored. The conversion stays strict-safe for the current evidence,
but the report always lists the missing template. For production projects,
select a Live 12 set with a comparable device layout as template and note the
choice in the project report.

## What to capture per real project

- source file and SHA-256, Live 13 build, target Live 12 version;
- conversion mode, template path and report paths;
- dry-run verdict and every blocking/warning entry;
- plugin and sample inventory;
- manual checks with date and result;
- remaining blockers and the exact reason.

Use `docs/compatibility-report-template.md` for the write-up.

## Stop conditions

Stop and do not convert when:

- the report lists blocking issues in strict mode;
- samples are missing and cannot be restored;
- the project depends on ARA edits that Live 12 cannot host;
- the source folder contains the only copy of the project;
- the conversion report shows validation or content-preservation failures.

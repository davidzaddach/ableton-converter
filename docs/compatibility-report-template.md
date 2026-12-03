# Compatibility report — `<project>`

Date: `<YYYY-MM-DD>`

Status: `<automated only | manually verified | partially verified>`

This report records evidence for one real project pair. A structural or
semantic match is not a compatibility proof. Manual Ableton verification is
listed separately.

## Fixtures

| File | Product | MinorVersion | SchemaChangeCount | SHA-256 (compressed) |
| --- | --- | --- | --- | --- |
| `fixtures/live13/<project>.als` | `<Live build>` | `<minor>` | `<count>` | `<hash>` |
| `fixtures/live12/<project>.als` | `<Live build>` | `<minor>` | `<count>` | `<hash>` |

Referenced audio files: `<paths or "none">`

## Features present

- `<tracks, clips, devices, plugins, automation, routing, ...>`

## Conversion

Command:

```bash
uv run livebridge convert fixtures/live13/<project>.als \
  --target-template fixtures/live12/<project>.als \
  --report reports/<project>-conversion
```

Output:

- `fixtures/live13/<project>_Live12.als`
- SHA-256: `<hash>`
- Size: `<bytes>`
- Source hash unchanged: `<yes/no>`

## Applied rules

| Rule | Changes | Purpose | Risk |
| --- | ---: | --- | --- |
| `<LBxxx>` | `<n>` | `<purpose>` | `<SAFE/WARNING/LOSSY>` |

New rules in this project: `<none or list with evidence>`

## Structural verification

Comparison of converted file against the Live 12 target:

| Metric | Result |
| --- | ---: |
| Added elements | `<n>` |
| Removed elements | `<n>` |
| Nesting changes | `<n>` |
| Non-volatile schema changes | `<n>` |
| Volatile attribute changes | `<n>` |

Unclassified attribute changes: `<none or list with assessment>`

## Semantic verification

Command:

```bash
uv run livebridge verify fixtures/live13/<project>.als \
  fixtures/live13/<project>_Live12.als
```

Result: `<PASS/FAIL>`

| Metric | Source | Converted |
| --- | ---: | ---: |
| Tracks | `<n>` | `<n>` |
| Scenes | `<n>` | `<n>` |
| MIDI clips / notes | `<n>` / `<n>` | `<n>` / `<n>` |
| Audio clips | `<n>` | `<n>` |
| Warp markers | `<n>` | `<n>` |
| Arrangement clips | `<n>` | `<n>` |
| Locators | `<n>` | `<n>` |
| Automation envelopes | `<n>` | `<n>` |
| Devices / plugin devices | `<n>` / `<n>` | `<n>` / `<n>` |
| Routing entries | `<n>` | `<n>` |
| Sample references | `<n>` | `<n>` |
| Tempo / time signature | `<value>` | `<value>` |

## Manual Live 12 verification

| Check | Result |
| --- | --- |
| Opens without error or repair prompt | `<PASS/FAIL/NOT CHECKED>` |
| Tracks and clips present | `<...>` |
| Audio playback | `<...>` |
| Warp markers and warp mode | `<...>` |
| Device parameters | `<...>` |
| Plugin loads and state | `<...>` |
| Automation | `<...>` |
| Routing | `<...>` |
| Save and reopen | `<...>` |

Notes: `<warnings, dialogs, missing plugins, sample relinking>`

## Live 12 re-save comparison

Saved copy: `<path>`, SHA-256 `<hash>`

| Metric | Result |
| --- | ---: |
| Added / removed elements | `<n>` / `<n>` |
| Nesting changes | `<n>` |
| Attribute changes | `<n>` |
| Classified volatile | `<n>` |
| Unclassified | `<n>` |
| Semantic content vs source | `<PASS/FAIL>` |

## Open issues

- `<issue and impact>`

## Missing evidence

- `<fixtures or checks still required>`

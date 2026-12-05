# Volatile attribute audit

Date: 2026-12-03

This document reviews the heuristic separation between generated/UI values and
attributes that may still carry function. It is based on real Live 12 re-saves,
not on assumptions.

## Method

Two files were compared:

1. the LiveBridge conversion output, and
2. the same project opened and saved by Ableton Live 12.4.16 without
   deliberate content edits.

A pure open/save cycle shows which values Live 12 rewrites on its own. That is
evidence that a value is not required to persist byte-for-byte, but it is **not
proof** that the value has no function. LiveBridge therefore still preserves
every attribute unless a documented rule changes it. The classification only
affects comparison and reporting.

Command:

```bash
uv run livebridge audit-volatile <converted.als> <resaved.als>
```

The audit groups every attribute change by tag and attribute and lists the
unclassified ones first.

## Empty project

Comparison:

- `fixtures/live13/01-empty_Live12.als`
- `fixtures/live13/01-empty_Live12neu Project/01-empty_Live12neu.als`

| Metric | Value |
| --- | ---: |
| Elements left / right | 3106 / 3106 |
| Attribute changes | 85 |
| Classified volatile | 85 |
| Unclassified | 0 |

Groups:

| Tag | Attribute | Changes | Assessment |
| --- | --- | ---: | --- |
| `NamedRemoteableKeyMidi` | `Id` | 83 | Generated remoteable ids |
| `ClientSize` | `X`, `Y` | 2 | Window geometry |

No unclassified change remains for the empty project.

## MIDI project

Comparison:

- `fixtures/live13/02-midi_Live12.als`
- `fixtures/live13/02-midi_Live12neu Project/02-midi_Live12neu.als`

| Metric | Value |
| --- | ---: |
| Elements left / right | 3918 / 3918 |
| Attribute changes | 115 |
| Classified volatile | 111 |
| Unclassified | 4 |

### Classified volatile changes

| Tag | Attribute | Changes | Assessment |
| --- | --- | ---: | --- |
| `NamedRemoteableKeyMidi` | `Id` | 83 | Generated remoteable ids |
| `RemoteableBool` | `Id` | 12 | Generated remoteable ids |
| `SelectedDevice` | `Value` | 2 | Editor selection |
| `AutomationMode` | `Value` | 1 | Editor mode |
| `ClientSize` | `X`, `Y` | 2 | Window geometry |
| `CurrentTime` | `Value` | 1 | Playhead position |
| `CurrentZoom` | `Value` | 1 | View zoom |
| `IsContentSelectedInDocument` | `Value` | 1 | Editor selection |
| `NoteEditorFoldOutScroll` | `Value` | 1 | Note editor scroll |
| `NoteEditorFoldOutZoom` | `Value` | 1 | Note editor zoom |
| `SavedPlayingSlot` | `Value` | 1 | Saved play position |
| `SessionScrollPos` | `X` | 1 | Session view scroll |
| `ViewState*ClipDetailOpen` | `Value` | 2 | View state |
| `ViewState*DeviceDetailOpen` | `Value` | 2 | View state |

These values changed without user edits and are display/navigation state or
generated ids. They are still preserved in the converted file.

### Unclassified changes

| Tag | Change | Possible meaning | Assessment |
| --- | --- | --- | --- |
| `TakeId` | `-1 → 0` | Take-lane identifier on a project clip | Not a version constant. Across the `01`..`07` pairs it stays `0` in some clips and becomes `-1` in others; Live 12 accepts both. Rule `LB014` was removed; `LB024` restores the value from a matching template clip and preserves the source value without a template. |
| `PatternLength` | `8 → 7` | Rhythm note-generator pattern length | Live 12 clamps or normalizes the value. This may be a real representational limit, not mere view state. |
| `Pattern` | `14 → 7.82352924` | Rhythm note-generator pattern | Rewritten together with `PatternLength`; likely the same generator state. Potential data loss for generative settings. |
| `Selection` | `false → true` | Groove pool selection | UI selection; low functional risk. |

The `Pattern` / `PatternLength` pair is the important finding. Live 12 changes
these values on save, so a Live 13 project that relies on the original
generative pattern may sound different after conversion. This cannot be
resolved without a dedicated fixture and a listening test. It must not be
classified as volatile until that is understood.

`TakeId` is also not proven irrelevant, but the larger fixture set disproved
the earlier universal `0 → -1` mapping: identical Live 13 clips keep `0` in
some projects and use `-1` in others, and Live 12 accepts both. `LB024` now
restores the value only from a matching template clip.

## Consequences for the converter

- No attribute was removed or rewritten because of this audit.
- `OverwriteProtectionNumber` remains mapped by `LB002`, not discarded.
- `NextPointeeId` is preserved and never lowered.
- The four unclassified MIDI changes stay unclassified. Reclassifying them
  would hide a possible functional difference.
- `Pattern` / `PatternLength` should become a documented `WARNING` (or a
  `LOSSY` candidate) once a real generative-pattern fixture is available.

## Reproduction

```bash
uv run pytest -q
uv run livebridge audit-volatile \
  fixtures/live13/02-midi_Live12.als \
  "fixtures/live13/02-midi_Live12neu Project/02-midi_Live12neu.als"
uv run livebridge audit-volatile \
  fixtures/live13/01-empty_Live12.als \
  "fixtures/live13/01-empty_Live12neu Project/01-empty_Live12neu.als"
```

The audit is informational and never modifies a document.

# Verification log

Automated results are recorded here separately from manual Ableton
verification. A structural match is not a compatibility proof.

## 2026-12-03 — automated conversion of `01-empty`

Commands:

```bash
uv sync
uv run pytest -q
uv run livebridge convert fixtures/live13/01-empty.als \
  --target-template fixtures/live12/01-empty.als \
  --report reports/01-empty-conversion
uv run livebridge compare fixtures/live12/01-empty.als \
  fixtures/live13/01-empty_Live12.als --json
```

Results:

- Test suite: 40 passed.
- Source SHA-256 (compressed, unchanged):
  `b86d0c76ec88678b6a9eb9a8977b56d904b66d2fc2100b5485e6a2679f11bfe6`
- Output SHA-256 (compressed):
  `e369b249f6c35ca0db45128ad6a3d77c15ff861a8cfa3a444e240d4f1609dce0`
- Output root: `Ableton Live 12.4.16`, `12.0_12402`, schema `5`.
- Structural comparison against `fixtures/live12/01-empty.als`:
  - added: 0
  - removed: 0
  - nesting changes: 0
  - non-volatile schema changes: 0
  - volatile attribute changes: 88
- Validation: all checks passed.

The output file is generated locally and is not committed.

## Pending — manual verification

The converted empty project has **not** been opened in Ableton Live 12 yet.
Required steps:

1. Open `fixtures/live13/01-empty_Live12.als` in Live 12.
2. Confirm there is no repair/upgrade prompt.
3. Check tracks, devices, tempo, scenes and automation.
4. Save a copy and compare it with the converted file.
5. Record the result here, including Live build and any warnings.

## 2026-12-03 — automated check of `02-midi`

The `02-midi` pair was converted to a temporary path outside the repository
with `fixtures/live12/02-midi.als` as template. Structural comparison against
the target fixture also reported zero added/removed/nesting/non-volatile
schema differences. Manual Live 12 verification is still pending.

# LiveBridge agent instructions

These instructions extend the global agent instructions for this repository.

## Mission

Build a local-first, evidence-based converter for Ableton Live 13 Beta `.als`
projects targeting Live 12. Preserve project data by default and never claim
compatibility without manual verification in the target Live version.

## Language

- Communicate with the user in German.
- Write source code, comments, documentation and identifiers in English.

## Non-negotiable safety rules

- Never modify or overwrite the original `.als` file.
- Never modify project directories, samples or Ableton installations.
- Never silently delete project data.
- Never execute code embedded in a project.
- Never upload project data or access external services without approval.
- Never bypass licensing or copy Ableton binaries/content.
- Strict mode is the default. `best-effort` and `lossy` require explicit
  selection; `lossy` also requires `--allow-lossy`.
- Preserve unknown XML elements, ordering, attributes, ids and references
  unless a documented rule explicitly changes them.

## Evidence policy

- Every conversion rule must cite concrete evidence from real fixtures.
- Do not invent transformations for assumed schema changes.
- Do not create synthetic ALS files as substitutes for real Ableton fixtures
  when deriving conversion rules.
- Mark uncertain rules `WARNING` or `LOSSY`, never `SAFE`.
- Keep rule ids stable (`LB001`, `LB002`, ...) and update the compatibility
  matrix when adding a rule.
- A structural match against a target fixture is not a compatibility proof.

## Testing

- Run `uv run pytest -q` after meaningful changes.
- Report the actual command and result.
- Add regression tests for every rule or safety invariant.
- Tests that need private fixtures must skip cleanly when fixtures are absent.
- Never claim a test passed unless it was executed.
- Manual Live 12 verification must be recorded separately from automated tests.

## Git

- Make small, logical commits.
- Do not push without explicit approval.
- Check `git status` before modifying files.
- Do not commit fixtures, audio, generated `.als` output or reports.

## Code style

- Python 3.12+, standard library preferred.
- Keep the conversion engine independent of CLI and future GUI code.
- Prefer small dataclasses and pure functions over hidden global state.
- Keep output deterministic (stable ordering, gzip `mtime=0`, atomic writes).

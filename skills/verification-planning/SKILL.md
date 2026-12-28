---
name: verification-planning
description: Define evidence paths for each lane before work starts: what proves the work is done when it finishes.
---

# verification-planning

Define evidence paths before starting work: before any lane begins, answer
"what will prove this is done when it finishes".

## Flow

1. **List acceptance artifacts**: give each lane one to three checkable artifacts,
   e.g. `tests/test_x.py::test_y passes`, `tsc -b exits 0`,
   `screenshot <path> matches each acceptance item`.
2. **Artifacts must be re-readable**: artifacts are files, command outputs, or
   screenshots — things the orchestrator can re-read with its own eyes.
   A sub-agent's prose summary is not an artifact (summary≠evidence).
3. **Write them into the brief**: copy the artifact checklist verbatim into the
   dispatch brief's "Acceptance" section and pin the output evidence format.
4. **Check them off at reconcile**: re-read each item during reconcile;
   one missing item means not done.

## Forbidden

- Bare assertions like "it works" or "no issues" as acceptance.
- Backfilling evidence paths after the fact: if they weren't defined before
  dispatch, stop and define them before dispatching.

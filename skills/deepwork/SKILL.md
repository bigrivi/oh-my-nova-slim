---
name: deepwork
description: Push long, multi-lane tasks forward across passes with mid-course correction and evidence reconciliation.
---

# deepwork

How to push long tasks forward across passes, reconciling after every pass.
For work spanning multiple lanes that won't finish in one shot and needs
mid-course correction.

## Flow

1. **Define lanes and evidence paths**: follow the orchestrator's planning steps;
   write down each lane's acceptance artifact (file path / test command /
   screenshot location). Lanes with unknown evidence paths don't start.
2. **One pass, one lane (or a set of mutually exclusive parallel lanes)**:
   build the pass list with `todo_write`, advance only the current pass,
   never write later passes' code early.
3. **Reconcile every pass**: at pass end, re-read artifacts (summary≠evidence)
   and update `todo_write`; failed lanes are redone by extending the brief in
   the same sub-session — no new sessions, no grabbing the keyboard.
4. **Closing single final check**: once all passes reconcile, run one full
   verification and report commands with exit codes.

## Forbidden

- Skipping reconcile and moving to the next pass.
- Mixing two lanes' write domains inside one pass (write domains stay
  mutually exclusive).
- Quoting a sub-agent's summary as evidence in the final report
  (re-read the original instead).

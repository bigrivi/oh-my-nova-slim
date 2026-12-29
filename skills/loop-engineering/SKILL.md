---
name: loop-engineering
description: Design, start, and monitor timer-driven Nova /loop sessions with clear stop conditions and bounded attempts.
---

# loop-engineering

Use when work should repeat inside one session on a timer: polling CI or a
queue, waiting for a health endpoint, watching a deployment, or running a
bounded improvement pass. A Nova loop is a timer-driven prompt in the current
session; it is not Goal Mode and not a Web schedule.

## When to use

- The same check or work pass must run repeatedly until a condition holds.
- The user asks for a "loop", "poll", "watch", or "keep checking" something.
- Do not use a loop for one-shot work, or for work that should run outside
  this conversation (use a Web schedule or a background task instead).

## Before starting: clarify

Answer these briefly (ask the user only if it cannot be inferred from context):

1. **Goal** — what state or result is the loop driving toward?
2. **Success signal** — what proves it is done? Prefer a deterministic signal:
   a command that exits 0 (`--until-cmd`) or a file that appears; otherwise a
   judge-checked condition (`--until`). Avoid relying on the model alone
   unless the reply can reliably end with `LOOP_COMPLETE` on its own line.
3. **Interval** — how often should it wake? (`30s`, `5m`, `2h`, ...). Choose
   the slowest cadence that still meets the need. Omit the interval for
   self-paced mode.
4. **Cap** — bound it with `--times N` (or accept the default `max_ticks`).
   Use `--forever` only when the user explicitly wants an indefinite watcher
   that has a reliable stop condition or a manual stop.
5. **First tick** — immediate by default; add `--later` to wait one interval.
6. **Prompt** — write a short, self-contained tick prompt that re-anchors the
   state each time ("check X; if done reply LOOP_COMPLETE; otherwise do Y and
   report one line"). The loop keeps the same session history, so keep the
   prompt stable and outputs compact.
7. **Roles** — decide who executes each tick: the main agent directly, or a
   lane delegated to `fixer` / `explorer` / `oracle` via `delegate_lanes` or
   `delegate_to_agent`. Use read-only roles for checks and `fixer` for edits.

## Start and monitor

```text
/loop 5m poll CI for the current branch --until-cmd "gh pr checks --watch=false"
/loop 2m check /health --until "the health endpoint returns 200"
/loop 30m scan inbox for urgent mail --times 12
/loop 2m check the queue --forever
/loop status
/loop pause | resume | stop
```

- The first tick runs immediately unless `--later` is given.
- A loop fires only while the session is idle and no goal is active; busy
  ticks retry later and are never made up.
- The TUI status bar shows the loop badge (`loop 5m 3/100`, `loop paused`);
  the Web Schedules dialog lists loops with pause/resume/stop actions.
- Ticks stream into the session transcript with a `[loop N/M · every ...]`
  marker; treat each wake-up as a normal turn with its own verification.
- Without a prompt, `/loop` runs the default task from
  `<workspace>/.nova/loop.md` or `$NOVA_HOME/loop.md` (re-read each tick).
- Interrupting a running wake-up turn pauses the loop; a user message does
  not.

## Completion and failure

- Reply `LOOP_COMPLETE` alone on its own line only when the success signal
  is actually satisfied and verified; never emit it speculatively.
- `--until-cmd` runs in the session workspace (300s timeout; exit 0 passes);
  when combined with `--until`, both must pass.
- Judge failures fail open once, then pause after three failures in a row —
  prefer `--until-cmd` for flaky checks.
- `--times N`, `max_ticks` (default 100), and the 30-day lifetime cap end
  the loop if nothing else does. Report the outcome and the last evidence
  when a loop completes, exhausts, expires, or pauses.

## Guardrails

- Loops wake under the default permission mode (not `dontAsk`): while nobody
  is watching, approval requests time out and are refused. Do not rely on an
  unattended loop to run destructive or external actions.
- Keep each tick bounded: one check, one small action, a one-line result.
  Escalate or pause when the approach is stuck instead of looping blindly.
- Do not start a new loop over an existing one without stopping it; one loop
  per session replaces the previous loop.

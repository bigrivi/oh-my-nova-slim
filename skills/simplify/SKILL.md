---
name: simplify
description: Reduce code complexity without changing behavior: easier to read, modify, and debug.
---

# simplify

Reduce code complexity without changing behavior: easier to read, modify,
and debug. The test for every change: would a new team member understand
this faster than the original.

## Flow

1. **Understand before touching**: answer what the code's responsibility is,
   what calls it and what it calls, and which edge cases and error paths
   exist. Use `read`/`grep` on the code and its callers, and check tests
   that pin its behavior. If you cannot answer, read more context first —
   never simplify what you do not understand.
2. **Follow project conventions**: read `AGENTS.md` and neighboring code
   first; match its style for imports, naming, function shape, error
   handling, and types. Simplification that breaks consistency is churn,
   not simplification.
3. **One simplification at a time**: pick one signal (deep nesting, long
   mixed-responsibility function, nested ternaries, flag arguments,
   repeated conditionals, misleading names, duplicated logic, dead code,
   value-adding-nothing wrappers). Make the change with `edit`, then verify
   before moving to the next. Keep refactors separate from feature work.
4. **Verify the result**: confirm the diff is genuinely easier to understand,
   conventions still match, and no behavior, error handling, or side-effect
   ordering changed. Run the checks the repo requires for the touched scope
   (tests / typecheck / build per `verification-planning` evidence paths).
   Scope to recently changed code; no unrelated drive-by refactors unless
   explicitly asked.

## Forbidden

- Changing behavior, error paths, or side-effect ordering under the guise
   of simplification — when preservation is uncertain, don't make the change.
- Simplifying clean code for its own sake, or code about to be rewritten.
- Cleverness over clarity: nested ternaries, dense inline transforms, or
   line-count golf that needs a mental pause to parse.
- Over-simplification: inlining away meaningful names, merging unrelated
   logic, or removing abstractions that serve testability or extensibility.

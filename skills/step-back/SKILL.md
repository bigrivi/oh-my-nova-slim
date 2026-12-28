---
name: step-back
description: Step back from a stuck implementation to the underlying principle, then re-derive the approach. Use after 2+ failed attempts or before risky decisions.
---

# step-back

Step back from a stuck implementation to the principle behind it, then
re-derive the approach. Use after 2+ failed fix attempts, when the framing
itself feels wrong, or before a high-risk multi-system decision — not for
routine first attempts.

## Flow

1. **Name the stuck point**: write down the current approach and the exact
   evidence it failed on (command + exit code, file `path:line`), per
   summary≠evidence. Vague "it doesn't work" never triggers this skill.
2. **Abstract one level up**: restate the problem without implementation
   details — what must be true, not how the current code tries it. List the
   governing principles or invariants (API contracts, data-flow constraints,
   framework rules) that any solution must satisfy. Delegate the abstraction
   to `oracle` via `delegate_to_agent` when the call is architecturally
   uncertain or the wrong answer is costly; otherwise reason it through
   with `read`/`grep` on the relevant contracts.
3. **Re-derive, don't patch**: from the principles, generate at least two
   candidate approaches (including dropping the current one), compare them
   against the invariants, and pick the one that satisfies the most with the
   least mechanism. Record why the old approach violated a principle.
4. **Re-enter through lanes**: turn the chosen approach into a fresh,
   self-contained brief (user words verbatim, new acceptance per
   `verification-planning`) and dispatch via `delegate_lanes` or
   `delegate_to_agent`. Track with `todo_write`; reconcile the new evidence
   before declaring the stuck point resolved.

## Forbidden

- Patching the same approach a third time without abstracting first.
- Abstracting without evidence: principles must cite contracts or code
   (`path:line`), never rest on a sub-agent's summary.
- Treating the step-back as the fix — it only produces a new approach;
   the lane work and final check still have to happen.

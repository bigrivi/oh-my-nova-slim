---
name: worktrees
description: Manage Git worktrees as isolated coding lanes for complex, risky, or parallel work; orchestrator-only workflow.
---

# worktrees

Manage Git worktrees as isolated coding lanes for complex, risky, or parallel
work. This is an **orchestrator-only** workflow: specialists such as `fixer`
and `designer` can be assigned tasks inside a lane, but the orchestrator owns
lane planning, branch/path selection, file ownership, delegation, diff
validation, integration, and cleanup.

## Layout and state

All worktrees live under the workspace, never as siblings of the repo:

```text
.nova/worktrees/<slug>/
```

Track lanes in `.nova/worktrees.json` (local metadata; do not commit unless the
user wants it as a project convention):

```json
{
  "version": "1.0.0",
  "lanes": [
    {
      "slug": "feature-auth-v2",
      "branch": "nova/feature-auth-v2",
      "path": ".nova/worktrees/feature-auth-v2",
      "base": "main",
      "purpose": "refactor authentication to OAuth2",
      "status": "active",
      "areas": ["src/auth", "src/config"]
    }
  ]
}
```

## Safety

Before any Git mutation, check: inside a Git repo, current branch, dirty state,
`git worktree list` for path/branch conflicts, and that the branch name does not
already exist locally or remotely. Ensure `.nova/worktrees/` and
`.nova/worktrees.json` are in `.gitignore` (add the missing lines, never
duplicate or rewrite unrelated rules):

```gitignore
# BEGIN nova-slim worktrees
.nova/worktrees/
.nova/worktrees.json
# END nova-slim worktrees
```

**Ask the user for explicit confirmation before** `git worktree add` / `remove`,
creating or deleting branches, merging, rebasing, cherry-picking, pruning, or
any destructive command (`reset --hard`, `clean`, force push, deleting a dirty
worktree).

## Flow

1. **Plan**: pick a short `<slug>` and branch (`nova/<slug>` unless the project
   has its own convention); confirm scope and lanes with the user.
2. **Create** (after confirmation): `git worktree add -b nova/<slug>
   .nova/worktrees/<slug> <base>` and record the lane in
   `.nova/worktrees.json`.
3. **Dispatch**: partition writable sets per lane; `delegate_lanes` each lane
   with `write_scope` pointing at its worktree path (for example
   `[".nova/worktrees/feature-auth-v2/src/auth"]`) so no two lanes overlap.
4. **Validate**: in the lane worktree run the agreed focused checks and read the
   diff; a failing lane is resumed on the same sub-session (`session_id`), not a
   fresh one.
5. **Integrate** (after confirmation): cherry-pick or merge the lane branch into
   the base, then run the final check once.
6. **Cleanup** (after confirmation): `git worktree remove .nova/worktrees/<slug>`
   (and `git branch -d nova/<slug>` if the user agrees); mark the lane removed in
   `.nova/worktrees.json`.

Never remove a dirty worktree, delete uncommitted changes, or drop a branch
without explicit confirmation for that exact operation.

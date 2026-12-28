---
name: codemap
description: Build a hierarchical map of an unfamiliar repository before planning work. Expensive; only use when asked for codebase documentation or initial repository mapping.
---

# codemap

Build a hierarchical map of an unfamiliar repository before planning work.
Use when asked for codebase documentation, or when starting work in a repo
nobody on the roster has mapped yet. Expensive — never run unprompted on
a repo the orchestrator already understands.

## Flow

1. **Reuse existing maps first**: check for a root `codemap.md` and
   per-folder `codemap.md` files (discoverable via `glob`). If they exist
   and `shell` (`git status` / `git log`) shows the mapped folders are
   untouched, skip to step 4 — never re-map from scratch.
2. **Scope the map**: with `glob`/`read`, list the directory structure.
   Map core code and config only (`src/**`, manifests, entry points).
   Exclude tests, docs, translations, and build output
   (`tests/**`, `*.test.*`, `docs/**`, `node_modules/**`, `dist/**`,
   `build/**`); respect `.gitignore`.
3. **One lane per folder**: dispatch one `explorer` lane per top-level
   folder via `delegate_lanes` (mutually exclusive `write_scope` per lane,
   or `delegate_to_agent` for a single folder). Each brief is self-contained:
   folder path, what to document (responsibility, design patterns, data and
   control flow, integration points), and the output path of that folder's
   `codemap.md`. Read-only lanes write nothing but their map file.
4. **Write the root atlas last**: once folder maps reconcile, write the root
   `codemap.md` yourself (or via one `fixer` lane): project purpose,
   entry points, and a directory table linking each folder's responsibility
   summary to its `codemap.md` path.
5. **Register once**: if the repo root `AGENTS.md` has no `Repository Map`
   section pointing at the root `codemap.md`, append one; if the section
   already exists, leave it alone (idempotent, no duplication).

## Forbidden

- Mapping tests, docs, or build output as if they were core code.
- Running full re-maps when existing maps are fresh — update only folders
   `git status`/`git log` shows as changed.
- Quoting a lane summary as the map: re-read each folder's `codemap.md`
   at reconcile (summary≠evidence).
- If Nova provides worktree or multiplexer isolation for map lanes, use it;
   otherwise fall back to read-only parallel lanes in the current workspace.
